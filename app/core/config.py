"""App settings, read from environment variables or the .env file.

Owner: Person 1 (shared — ask before changing).
"""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

# The development JWT secret is public (it is in this file and .env.example), so production refuses it.
DEV_JWT_SECRET = "dev-only-secret-change-me-in-.env-0123456789"
MIN_JWT_SECRET_LENGTH = 32
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Egyptora API"
    # DEV-004: dev (a laptop), test (pytest), staging (the rehearsal site on AWS), prod (the real site).
    # staging and prod are "deployed": the same production checks in check_settings (run by get_settings at
    # startup) refuse development values, logs are JSON, API docs are hidden, emails are never printed. What
    # differs between them is only their values (their own database, secrets, addresses): deploy/env/*.env.example.
    environment: Literal["dev", "test", "staging", "prod"] = "dev"
    # OBS-001: app logs go to stdout; "auto" means JSON lines in prod, readable text elsewhere
    log_level: str = "INFO"
    log_format: Literal["auto", "json", "text"] = "auto"

    database_url: str = "postgresql+psycopg://egyptora:egyptora@localhost:5433/egyptora"
    # The user AI-written SQL runs as: can only read hotel_best_price and offers (scripts/create_readonly_role.py).
    # Required in production; elsewhere AI SQL falls back to DATABASE_URL (still read-only transactions).
    readonly_database_url: str | None = None

    jwt_secret: str = DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14

    # Fixed sample answers for development and tests where no real rule exists: today only monument recognition
    # (every photo is the same monument). Refused in production. Trip planning, review sentiment, chat, hotel
    # search and place Q&A don't depend on it: they use their rule-based versions whenever no model answers.
    ai_mock: bool = True
    # Mounts the /api/v1/ai/* test routes so AI owners can try their piece in Swagger. Off unless set, admin-only
    # when on (sign in as admin with Swagger's Authorize button), and refused in production (SEC-003).
    expose_ai_routes: bool = False
    # Language model for chat, hotel search and place Q&A, through any OpenAI-compatible API (OpenRouter by default).
    # Used when use_llm is true and a key is set; on any model error the rule-based version answers instead.
    use_llm: bool = False
    llm_api_key: str | None = None
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "nvidia/nemotron-3.5-super-vl:free"
    # AI-002: a slow or failing model must not hold requests for long. One quick retry for errors that usually
    # pass (429, 502-504, connection refused); after llm_breaker_failures failures in a row the model is skipped
    # for llm_breaker_seconds and every caller answers with its rule-based version at once.
    llm_timeout_seconds: float = 12.0
    llm_retries: int = 1
    llm_breaker_failures: int = 3
    llm_breaker_seconds: float = 30.0
    # PERF-002: at most this many model calls at once per worker process. A request that can't get a slot within
    # llm_queue_seconds answers with the rules, so slow model calls can't take every worker thread.
    llm_max_concurrent: int = 8
    llm_queue_seconds: float = 1.0
    # AI-001: calls that may reach the model per day, whole site (0 = no cap). Past it the rules answer until
    # midnight Cairo time. Size it to the provider's plan (a free tier allows far fewer).
    llm_daily_limit: int = 1000
    # OBS-003: estimated model cost on the admin's usage page. JSON: {"model id": [input, output]} in US dollars
    # per million tokens, from the provider's price list. Models not listed show no cost (free tiers).
    llm_prices: dict[str, tuple[float, float]] = {}
    # DB-006: connections per worker process = db_pool_size + db_max_overflow (+ 2 for the hotel search's
    # read-only user). Keep workers x instances x that under the database's max_connections (README).
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_pool_timeout_seconds: float = 10.0  # waiting longer for a free connection fails the request
    db_statement_timeout_ms: int = 15000  # any API query running longer is cancelled (0 = no limit)
    # PERF-001: GET /landing, /cities and /interests are kept this long per worker (0 = off); see app/core/cache.py
    public_cache_seconds: int = 60
    # OBS-002: error tracking. Off unless SENTRY_DSN is set (sentry.io project → Settings → Client Keys).
    sentry_dsn: str | None = None
    sentry_release: str | None = None  # e.g. the git commit, so errors show which release they came from
    sentry_traces_sample_rate: float = 0.1  # share of requests traced (shows which request an error came from)
    # REL-005: the job worker (python -m scripts.worker) and what its periodic clean-ups keep
    worker_poll_seconds: float = 2
    job_retention_days: int = 14  # finished jobs are deleted after this; failed ones stay until handled
    nl_query_retention_days: int = 90  # OBS-004 / PRIV-004: stored hotel-search questions
    # PRIV-004 (owner decision 2026-12-13; the privacy policy states them): app/core/retention.py
    retention_chat_days: int = 365
    retention_scan_days: int = 365  # scans the traveler allowed for training are kept
    retention_booking_days: int = 5 * 365  # after the stay ends; payments with them
    retention_audit_days: int = 2 * 365  # the database refuses to delete audit rows younger than 2 years
    retention_unconfirmed_account_days: int = 30
    retention_session_days: int = 30  # after a sign-in session expired
    # Reasoning models (like Nemotron) think before answering; for these short JSON tasks that only adds
    # latency and can use up the token budget, so it is off unless turned on.
    llm_reasoning: bool = False
    scan_confidence_threshold: float = 0.6
    # Monument recognition sends the photo to a vision model (empty = llm_model, which reads images).
    llm_vision_model: str | None = None
    # Embeddings for retrieval (RAG) over places' verified info. Without them, retrieval matches words.
    embedding_model: str = "nvidia/nemotron-3.5-embed-8b:free"
    use_embeddings: bool = True

    @property
    def llm_ready(self) -> bool:
        return self.use_llm and bool(self.llm_api_key)

    # Where travelers land after paying, and where the payment provider sends its callbacks.
    frontend_url: str = "http://localhost:5173"
    public_api_url: str = "http://localhost:8000"

    # Payments. "fake" walks through the whole flow without real money (a test card page in the app).
    # "paymob" takes real payments and needs all four PAYMOB_ keys: the app refuses to start without them,
    # it never falls back to fake on its own.
    payment_provider: Literal["fake", "paymob"] = "fake"
    # A public demo: production settings everywhere, but payments are fake (and the data is sample data).
    # In production, PAYMENT_PROVIDER=fake is refused unless DEMO_MODE=true. Going live = DEMO_MODE=false +
    # PAYMENT_PROVIDER=paymob + the PAYMOB_ keys, on a new database.
    demo_mode: bool = False
    paymob_base_url: str = "https://accept.paymob.com"
    paymob_secret_key: str | None = None
    paymob_public_key: str | None = None
    paymob_integration_id: int | None = None  # the card integration id from the Paymob dashboard
    paymob_hmac_secret: str | None = None

    # Email. Without smtp_host, emails are written to the log instead of being sent.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    mail_from: str = "Egyptora <no-reply@egyptora.dev>"

    # Uploaded files (AWS-003): "local" keeps them in upload_dir on this server, "s3" in a private S3 bucket
    # (S3_BUCKET), reached through the task's IAM role. Use s3 whenever more than one API task runs.
    storage_backend: Literal["local", "s3"] = "local"
    upload_dir: str = "uploads"
    s3_bucket: str = ""
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # Rate limits and daily quotas (app/core/rate_limit.py). Off only for tests and local runs; production refuses
    # RATE_LIMITS_ENABLED=false.
    rate_limits_enabled: bool = True

    @property
    def deployed(self) -> bool:
        """staging or prod: a real server, with the production checks and behavior (DEV-004)."""
        return self.environment in ("staging", "prod")


def _is_local(url: str) -> bool:
    return (urlsplit(url).hostname or "") in LOCAL_HOSTS


class UnsafeSettingsError(RuntimeError):
    """Raised at startup when settings contradict each other, or a deployed environment (staging, prod) has a
    development value."""


def check_settings(s: Settings) -> None:
    """Why: the defaults above are for a laptop. In production a forgotten variable must stop the app,
    not run it with a public JWT secret, fake payments, fake AI or open test routes. Payment settings are
    checked everywhere: a half-configured Paymob must fail loudly, not quietly take fake payments.
    Lists every problem at once. A plain error, not a pydantic one: pydantic would print the input values,
    secrets included."""
    problems = payment_problems(s)
    if s.storage_backend == "s3" and not s.s3_bucket:
        problems.append("STORAGE_BACKEND=s3 needs S3_BUCKET, the bucket's name")
    if s.deployed:
        problems += production_problems(s)
    if problems:
        raise UnsafeSettingsError(f"ENVIRONMENT={s.environment} refuses these settings:\n- " + "\n- ".join(problems))


PAYMOB_KEYS = ("paymob_secret_key", "paymob_public_key", "paymob_integration_id", "paymob_hmac_secret")


def payment_problems(s: Settings) -> list[str]:
    problems = []
    if s.payment_provider == "paymob":
        missing = [key.upper() for key in PAYMOB_KEYS if not getattr(s, key)]
        if missing:
            problems.append(f"PAYMENT_PROVIDER=paymob needs every Paymob key; missing: {', '.join(missing)}")
        if s.demo_mode:
            problems.append("DEMO_MODE=true takes no real money: use PAYMENT_PROVIDER=fake, or DEMO_MODE=false")
    elif s.deployed and not s.demo_mode:
        problems.append(
            "PAYMENT_PROVIDER=fake takes no real money: use PAYMENT_PROVIDER=paymob with its keys, "
            "or DEMO_MODE=true for a demo site"
        )
    return problems


def production_problems(s: Settings) -> list[str]:
    """Each problem names the variable to fix. Secret values are never repeated in the message."""
    problems = [
        f"{name.upper()} is still a placeholder from deploy/env/*.env.example: set the real value"
        for name, value in s
        if isinstance(value, str) and value.startswith("<") and value.endswith(">")
    ]
    if s.jwt_secret == DEV_JWT_SECRET or len(s.jwt_secret) < MIN_JWT_SECRET_LENGTH:
        problems.append(
            f"JWT_SECRET must be a new random value of at least {MIN_JWT_SECRET_LENGTH} characters, not the "
            'development one (python -c "import secrets; print(secrets.token_urlsafe(48))")'
        )
    if s.ai_mock:
        problems.append("AI_MOCK must be false (it gives fixed sample answers: every scan is the same monument)")
    if s.expose_ai_routes:
        problems.append("EXPOSE_AI_ROUTES must be false (the /api/v1/ai/* routes are developer test routes)")
    try:
        db_password = make_url(s.database_url).password
    except ArgumentError:
        problems.append("DATABASE_URL is not a valid database URL")
    else:
        if db_password in (None, "", "egyptora"):
            problems.append("DATABASE_URL must not use the development database password")
    if not s.readonly_database_url:
        problems.append(
            "READONLY_DATABASE_URL must be set: a database user that can only read hotel_best_price and offers "
            "(python -m scripts.create_readonly_role), used for AI-written SQL"
        )
    else:
        try:
            readonly_user = make_url(s.readonly_database_url).username
            main_user = make_url(s.database_url).username
        except ArgumentError:
            problems.append("READONLY_DATABASE_URL is not a valid database URL")
        else:
            if readonly_user == main_user:
                problems.append("READONLY_DATABASE_URL must use its own read-only user, not the DATABASE_URL user")
    if not s.smtp_host:
        problems.append("SMTP_HOST must be set: sign-up confirmation and password reset links are sent by email")
    if not s.rate_limits_enabled:
        problems.append("RATE_LIMITS_ENABLED must be true (sign-in and AI limits)")
    bad_origins = [o for o in s.cors_origins if o == "*" or _is_local(o) or not o.startswith("https://")]
    if not s.cors_origins or bad_origins:
        problems.append("CORS_ORIGINS must list only the site's https:// addresses (no localhost, no *)")
    for name, url in (("FRONTEND_URL", s.frontend_url), ("PUBLIC_API_URL", s.public_api_url)):
        if _is_local(url) or not url.startswith("https://"):
            problems.append(f"{name} must be the public https:// address, not localhost")
    return problems


@lru_cache
def get_settings() -> Settings:
    loaded = Settings()
    check_settings(loaded)
    return loaded


settings = get_settings()
