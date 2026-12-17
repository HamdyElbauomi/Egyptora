"""One small client for the language model, through any OpenAI-compatible API (OpenRouter by default).

Every AI piece that uses it asks for a JSON object and validates what comes back. Anything unexpected
(network error, timeout, rate limit, text that isn't the JSON asked for) raises LLMError, and the caller
falls back to its rule-based version, so a model outage never breaks the app.

AI-002: calls time out after LLM_TIMEOUT_SECONDS (12 s); errors that usually pass on a second try (429, 502-504,
connection refused) are retried once after a short pause; a timeout is not retried (it would double the wait).
A circuit breaker counts provider failures in a row: after LLM_BREAKER_FAILURES it opens for
LLM_BREAKER_SECONDS, and every call raises LLMError at once without touching the network, so during an outage
requests fall back to the rules immediately. After the pause one trial call decides: success closes it.
A reply that isn't the JSON asked for is the model's fault, not the provider's, and doesn't count.
"""

import json
import logging
import re
import threading
import time

import httpx

from app.ai import usage
from app.core.config import settings
from app.core.logs import request_state

log = logging.getLogger("egyptora.llm")


class LLMError(Exception):
    pass


RETRY_STATUSES = {429, 502, 503, 504}


class CircuitBreaker:
    """In-process breaker for the model provider (one per worker process; shared by chat, search, Q&A, scans)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.failures = 0
        self.open_until = 0.0
        self.trial_running = False

    def before_call(self) -> None:
        with self._lock:
            now = time.monotonic()
            if now < self.open_until:
                raise LLMError("the model is paused after repeated failures")
            if self.failures >= settings.llm_breaker_failures:
                if self.trial_running:  # someone is already testing whether it's back
                    raise LLMError("the model is paused after repeated failures")
                self.trial_running = True

    def succeeded(self) -> None:
        with self._lock:
            if self.failures >= settings.llm_breaker_failures:
                log.warning("LLM back: closing the circuit breaker")
            self.failures, self.open_until, self.trial_running = 0, 0.0, False

    def failed(self) -> None:
        with self._lock:
            self.failures += 1
            self.trial_running = False
            if self.failures >= settings.llm_breaker_failures:
                self.open_until = time.monotonic() + settings.llm_breaker_seconds
                log.warning(
                    "LLM failed %s times in a row: skipping it for %s s", self.failures, settings.llm_breaker_seconds
                )

    def give_back_trial(self) -> None:
        """A trial call that never reached the provider (no free slot) gives the trial back."""
        with self._lock:
            self.trial_running = False

    def reset(self) -> None:
        self.succeeded()


breaker = CircuitBreaker()

# PERF-002: model calls wait on the network for seconds while holding a worker thread. Only llm_max_concurrent of
# them run at once (per process); the rest answer with the rules instead of filling the thread pool.
_slots: threading.BoundedSemaphore | None = None
_slots_size = 0
_slots_lock = threading.Lock()


def _model_slots() -> threading.BoundedSemaphore:
    global _slots, _slots_size
    with _slots_lock:
        if _slots is None or _slots_size != settings.llm_max_concurrent:  # settings can change in tests
            _slots, _slots_size = (
                threading.BoundedSemaphore(max(settings.llm_max_concurrent, 1)),
                settings.llm_max_concurrent,
            )
        return _slots


def ai_turned_off() -> bool:
    """True inside a request from a signed-in user who turned the AI off in Account & privacy (PRIV-003)."""
    state = request_state.get()
    return bool(state and state.get("ai_off"))


def _post(feature: str, path: str, body: dict, what: str) -> httpx.Response:
    """POST to the provider with the daily limit, the breaker, the concurrency cap and the retry, and count it
    in ai_usage (AI-001). Returns a 200 response or raises LLMError."""
    model = str(body.get("model") or "")
    if ai_turned_off():  # PRIV-003: nothing of this user's goes to the provider; the feature uses its rules
        raise LLMError("the traveler turned the AI off")
    if usage.over_daily_limit():
        usage.record(feature, model, "skipped")
        log.warning("model daily limit (%s calls) reached: answering with the rules", settings.llm_daily_limit)
        raise LLMError("today's model limit is used up")
    try:
        breaker.before_call()
    except LLMError:
        usage.record(feature, model, "skipped")
        raise
    slots = _model_slots()
    if not slots.acquire(timeout=settings.llm_queue_seconds):
        breaker.give_back_trial()
        usage.record(feature, model, "skipped")
        log.warning("model busy: %s calls already waiting, answering with the rules", settings.llm_max_concurrent)
        raise LLMError("the model is busy")
    started = time.perf_counter()
    try:
        response = _post_now(path, body, what)
    except LLMError:
        usage.record(feature, model, "failed")
        raise
    finally:
        slots.release()
    tokens = _usage_of(response)
    usage.record(feature, model, "ok", *tokens, ms=round((time.perf_counter() - started) * 1000))
    return response


def _usage_of(response: httpx.Response) -> tuple[int, int]:
    """(prompt, completion) tokens from an OpenAI-style "usage" block; zeros when the provider sends none."""
    try:
        data = response.json().get("usage") or {}
        return int(data.get("prompt_tokens") or 0), int(data.get("completion_tokens") or 0)
    except (ValueError, AttributeError, TypeError):
        return 0, 0


def _post_now(path: str, body: dict, what: str) -> httpx.Response:
    url = f"{settings.llm_base_url.rstrip('/')}{path}"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "X-Title": "Egyptora",  # OpenRouter shows this on its dashboard; other providers ignore it
    }
    attempts = 1 + max(settings.llm_retries, 0)
    for attempt in range(1, attempts + 1):
        try:
            response = httpx.post(url, headers=headers, json=body, timeout=settings.llm_timeout_seconds)
        except httpx.TimeoutException as exc:
            breaker.failed()
            raise LLMError(f"the {what} took longer than {settings.llm_timeout_seconds:g} s") from exc
        except httpx.HTTPError as exc:
            if attempt < attempts and isinstance(exc, httpx.ConnectError):
                _pause(attempt, None)
                continue
            breaker.failed()
            raise LLMError(f"could not reach the {what}: {exc.__class__.__name__}") from exc
        if response.status_code == 200:
            breaker.succeeded()
            return response
        if response.status_code in RETRY_STATUSES and attempt < attempts:
            _pause(attempt, response.headers.get("retry-after"))
            continue
        if response.status_code in RETRY_STATUSES or response.status_code >= 500:
            breaker.failed()  # the provider is struggling
        else:
            breaker.succeeded()  # a 4xx like 400 is our request's fault: the provider itself is up
        log.warning("%s %s answered %s", what, body.get("model"), response.status_code)
        raise LLMError(f"the {what} API answered {response.status_code}")
    raise LLMError(f"the {what} API did not answer")  # not reached


def _pause(attempt: int, retry_after: str | None) -> None:
    """A short wait before the retry: Retry-After when the provider gives one (at most 2 s), else 0.5 s."""
    try:
        wait = float(retry_after) if retry_after else 0.5 * attempt
    except ValueError:
        wait = 0.5 * attempt
    time.sleep(min(max(wait, 0.0), 2.0))


def parse_json_object(text: str) -> dict:
    """The model's reply as a dict. Accepts a bare object, a ```json fenced block, or an object inside prose."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    elif not text.startswith("{"):
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("the model did not return a JSON object")
        text = text[start : end + 1]
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMError(f"the model returned invalid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise LLMError("the model returned JSON that is not an object")
    return value


def complete_json(
    system: str,
    user: str | list[dict],
    *,
    feature: str = "other",
    max_tokens: int = 900,
    model: str | None = None,
) -> dict:
    """Sends one system + user message and returns the JSON object the model answered with.
    `user` is text, or a list of OpenAI-style content parts (text and image_url) for a vision model."""
    model = model or settings.llm_model
    if not settings.llm_api_key:
        raise LLMError("no LLM_API_KEY configured")
    started = time.perf_counter()
    response = _post(
        feature,
        "/chat/completions",
        {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            # The switch for thinking models: "reasoning" on OpenRouter, chat_template_kwargs on NVIDIA's API.
            # Thinking off keeps answers fast and inside max_tokens (a thinking model can spend them all on
            # thoughts and return no answer); providers ignore the field they don't use.
            "reasoning": {"enabled": settings.llm_reasoning},
            "chat_template_kwargs": {"enable_thinking": settings.llm_reasoning},
        },
        "model",
    )
    elapsed = round((time.perf_counter() - started) * 1000)
    try:
        choice = response.json()["choices"][0]
        content = choice["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise LLMError("unexpected response from the model API") from exc
    if choice.get("finish_reason") == "length":
        raise LLMError("the model ran out of tokens before finishing")
    log.info("LLM %s answered in %s ms", model, elapsed)
    return parse_json_object(content)


def embed(texts: list[str], *, feature: str = "embeddings") -> list[list[float]]:
    """One embedding vector per text, in order, from settings.embedding_model (OpenAI-compatible /embeddings)."""
    if not settings.llm_api_key:
        raise LLMError("no LLM_API_KEY configured")
    if not texts:
        return []
    response = _post(feature, "/embeddings", {"model": settings.embedding_model, "input": texts}, "embedding model")
    try:
        rows = sorted(response.json()["data"], key=lambda r: r["index"])
        vectors = [[float(x) for x in r["embedding"]] for r in rows]
    except (ValueError, KeyError, TypeError) as exc:
        raise LLMError("unexpected response from the embedding API") from exc
    if len(vectors) != len(texts):
        raise LLMError("the embedding API returned the wrong number of vectors")
    return vectors
