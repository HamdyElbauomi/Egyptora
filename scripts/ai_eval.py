"""AI evaluation on a running deployment: hotel search, trip chat, place questions and monument recognition.

    python -m scripts.ai_eval https://<site> --password <seed password> \\
        --admin-email admin@egyptora.app --admin-password <admin password>

Runs the fixed cases in scripts/ai_eval_set.json against the real model behind the site, the way a traveler would
(through the public API, with the sample accounts of DEMO_MODE), scores every answer automatically and prints one
JSON line per case, then a summary. Recognition photos are downloaded from Wikimedia Commons while it runs and are
not kept. Requests are paced to stay under the site's per-user limits and the model provider's 40 requests/minute.

Ground truth: hotel search answers come from the seed data (the expected hotels per question were computed with SQL
on a freshly seeded database); place answers must contain a fact from the place's verified notes; chat answers must
propose a change (on the right days, with the right sign of cost) only when one was asked for.
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import httpx

SET = json.loads((Path(__file__).parent / "ai_eval_set.json").read_text(encoding="utf-8"))
ARABIC = re.compile(r"[\u0600-\u06FF]")
UA = "EgyptoraEval/1.0 (graduation project; egyptora1@gmail.com)"
SKIP_TITLE = re.compile(
    r"\bmap\b|\bplan\b|drawing|coin|stamp|painting|engraving|lithograph|diagram|poster|postcard|logo|"
    r"illustration|sketch|banknote|svg",
    re.I,
)
results: list[dict] = []


def log(feature: str, **case) -> None:
    case = {"feature": feature, **case}
    results.append(case)
    print(json.dumps(case, ensure_ascii=False), flush=True)


class Site:
    def __init__(self, url: str) -> None:
        self.api = url.rstrip("/") + "/api/v1"
        self.http = httpx.Client(timeout=60)

    def login(self, email: str, password: str) -> dict:
        res = self.http.post(f"{self.api}/auth/login", json={"email": email, "password": password})
        res.raise_for_status()
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    def call(self, method: str, path: str, auth: dict, pace: float, **kw) -> tuple[int, dict | list | None, int]:
        started = time.perf_counter()
        res = self.http.request(method, f"{self.api}{path}", headers=auth, **kw)
        ms = round((time.perf_counter() - started) * 1000)
        time.sleep(pace)
        try:
            body = res.json()
        except ValueError:
            body = None
        return res.status_code, body, ms


# ---------------------------------------------------------------- hotel search
def eval_search(site: Site, auth: dict) -> None:
    for case in SET["search"]:
        code, body, ms = site.call("POST", "/hotels/search", auth, 3.5, json={"question": case["question"]})
        if code not in (200, 201):
            log("search", question=case["question"], ok=False, http=code, ms=ms)
            continue
        got = [r["name"] for r in body["results"]]
        want = set(case["expected"])
        exact = set(got) == want
        ordered = True
        if case["order"] == "cheapest_first" and got:
            ordered = body["results"][0]["min_price"] == min(r["min_price"] for r in body["results"])
        if case["order"] == "most_stars_first" and got:
            ordered = body["results"][0]["stars"] == max(r["stars"] for r in body["results"])
        hit = len(set(got) & want)
        log(
            "search",
            question=case["question"],
            ok=exact and ordered,
            exact=exact,
            ordered=ordered,
            precision=round(hit / len(got), 2) if got else (1.0 if not want else 0.0),
            recall=round(hit / len(want), 2) if want else (1.0 if not got else 0.0),
            fallback=body["fallback"],
            understood=body["understood"],
            got=got,
            expected=sorted(want),
            ms=ms,
        )


# ---------------------------------------------------------------- trip chat
def eval_chat(site: Site, auth: dict) -> None:
    code, trip, _ = site.call(
        "POST",
        "/trips/generate",
        auth,
        2,
        json={
            "interest_ids": [1, 6, 7],
            "budget_level": "mid",
            "days": 5,
            "city_ids": [1, 2, 3],
            "travelers": 1,
            "suggest": False,
        },
    )
    if code not in (200, 201):
        log("chat", message="(generate trip)", ok=False, http=code)
        return
    days = trip["itinerary"]
    in_trip = {i["place_id"] for d in days for i in d["items"]}
    by_city: dict[int, list[int]] = {}
    for d in days:
        by_city.setdefault(d["city_id"], []).append(d["day_number"])
    busy = max(days, key=lambda d: len(d["items"]))
    first = next(d for d in days if d["items"])
    extra, extra_day = None, None
    for city in (2, 3, 1):
        _, places, _ = site.call("GET", f"/cities/{city}/places", auth, 0.5)
        extra = next((p for p in places if p["id"] not in in_trip), None)
        if extra and city in by_city:
            extra_day = by_city[city][-1]
            break
    possible = {}
    for key, city, test in (("cheaper_luxor", 2, "cheaper"), ("better_aswan", 3, "better")):
        day = next((d for d in days if d["city_id"] == city and d["hotel"]), None)
        _, hotels, _ = site.call("GET", "/hotels", auth, 0.5, params={"city_id": city, "limit": 50})
        rows = hotels["data"] if isinstance(hotels, dict) else hotels
        if day is None:
            possible[key] = False
        elif test == "cheaper":
            possible[key] = any(h["min_price"] < day["hotel"]["price_per_night"] for h in rows)
        else:
            possible[key] = any((h["stars"] or 0) > (day["hotel"]["stars"] or 0) for h in rows)
    ask = first["items"][0]
    values = {
        "add_place": extra["name"] if extra else "Luxor Temple",
        "add_day": extra_day or 1,
        "remove_place": first["items"][-1]["place_name"],
        "ask_place": ask["place_name"],
        "busy_day": busy["day_number"],
    }
    expected_days = {
        "luxor_days": set(by_city.get(2, [])),
        "aswan_days": set(by_city.get(3, [])),
        "add_day": {values["add_day"]},
        "remove_day": {first["day_number"]},
        "busy_day": {busy["day_number"]},
    }
    print(
        json.dumps(
            {
                "trip": trip["id"],
                "days": {d["day_number"]: [d["city_name"], len(d["items"])] for d in days},
                "values": values,
                "possible": possible,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    for case in SET["chat"]:
        message = case["message"].format(**values)
        code, body, ms = site.call("POST", f"/trips/{trip['id']}/messages", auth, 4, json={"content": message})
        if code not in (200, 201):
            log("chat", message=message, ok=False, http=code, ms=ms)
            continue
        reply = body["reply"]
        change = reply.get("change")
        wanted = case["change"] and possible.get(case.get("needs"), True)
        right_kind = bool(change) == wanted
        right_days = True
        if change and case["day"]:
            right_days = bool(set(change["day_numbers"]) & expected_days[case["day"]])
        right_cost = True
        if change and case["cost"] == "le0":
            right_cost = change["cost_delta"] <= 0
        if change and case["cost"] == "ge0":
            right_cost = change["cost_delta"] >= 0
        language = bool(ARABIC.search(reply["content"])) == bool(ARABIC.search(message))
        log(
            "chat",
            message=message,
            ok=right_kind and right_days and right_cost,
            change_expected=wanted,
            right_kind=right_kind,
            right_days=right_days,
            right_cost=right_cost,
            language_match=language,
            reply=reply["content"][:400],
            change=change and {k: change[k] for k in ("summary", "cost_delta", "day_numbers")},
            ms=ms,
        )


# ---------------------------------------------------------------- place questions
def eval_qa(site: Site, auth: dict) -> None:
    for case in SET["qa"]:
        code, body, ms = site.call(
            "POST", f"/places/{case['place_id']}/ask", auth, 3.5, json={"question": case["question"]}
        )
        if code not in (200, 201):
            log("qa", question=case["question"], ok=False, http=code, ms=ms)
            continue
        answer = body["answer"]
        has_fact = any(a.lower() in answer.lower() for a in case["any_of"]) if case["any_of"] else True
        if case["grounded"]:
            ok = body["grounded"] and has_fact
        else:
            ok = not body["grounded"]
        language = bool(ARABIC.search(answer)) == bool(ARABIC.search(case["question"]))
        log(
            "qa",
            place=case["place_id"],
            question=case["question"],
            ok=ok,
            grounded=body["grounded"],
            grounded_expected=case["grounded"],
            has_fact=has_fact,
            language_match=language,
            answer=answer[:400],
            ms=ms,
        )


# ---------------------------------------------------------------- monument recognition
def commons_photos(http: httpx.Client, query: str, count: int) -> list[tuple[str, str]]:
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": 6,
        "gsrlimit": 50,
        "gsrsearch": f"{query} filemime:image/jpeg",
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": 1024,
    }
    pages: list = []
    for attempt in range(4):  # Wikimedia throttles bursts: wait and try again
        res = http.get("https://commons.wikimedia.org/w/api.php", headers={"User-Agent": UA}, params=params)
        if res.status_code == 200 and "query" in res.text:
            pages = sorted(res.json()["query"].get("pages", {}).values(), key=lambda p: p.get("index", 0))
            break
        time.sleep(5 * (attempt + 1))
    photos = []
    for page in pages:
        title, info = page["title"], (page.get("imageinfo") or [{}])[0]
        if SKIP_TITLE.search(title) or "thumburl" not in info:
            continue
        photos.append((title, info["thumburl"]))
        if len(photos) == count:
            break
    print(json.dumps({"commons": query, "found": len(photos)}), flush=True)
    time.sleep(2)
    return photos


def eval_scan(site: Site, auth: dict, which: str = "all") -> None:
    spec = SET["scan"]
    cases = []
    if which in ("all", "known"):
        cases += [(label, q, spec["per_monument"]) for label, q in spec["monuments"].items()]
    if which in ("all", "others"):
        cases += [("unknown", q, spec["per_unknown"]) for q in spec["unknown"]]
        cases += [("negative", q, spec["per_negative"]) for q in spec["negatives"]]
    for expected, query, count in cases:
        for title, url in commons_photos(site.http, query, count):
            try:
                img = site.http.get(url, headers={"User-Agent": UA}, follow_redirects=True)
                if img.status_code == 429:
                    time.sleep(10)
                    img = site.http.get(url, headers={"User-Agent": UA}, follow_redirects=True)
                img.raise_for_status()
            except httpx.HTTPError as exc:
                log("scan", expected=expected, photo=title, ok=False, error=type(exc).__name__)
                continue
            files = {"photo": ("photo.jpg", img.content, "image/jpeg")}
            code, body, ms = site.call("POST", "/scans", auth, 7, files=files, data={"allow_training": "false"})
            if code not in (200, 201):
                log("scan", expected=expected, photo=title, ok=False, http=code, ms=ms)
                continue
            label = (body.get("place") or {}).get("recognition_label")
            if expected in ("unknown", "negative"):
                ok = body["status"] == "not_sure"
            else:
                ok = label == expected
            log(
                "scan",
                expected=expected,
                photo=title,
                ok=ok,
                status=body["status"],
                label=label,
                confidence=body["confidence"],
                ms=ms,
            )


def usage(site: Site, admin: dict) -> dict:
    _, body, _ = site.call("GET", "/admin/ai/usage", admin, 0)
    last = max((row["day"] for row in body["days"]), default=None)
    today = {
        row["feature"]: {k: row[k] for k in ("calls", "failures", "skipped", "avg_ms")}
        for row in body["days"]
        if row["day"] == last
    }
    return {"calls_today": body["calls_today"], "model": body["chat_model"], "features": today}


def summary() -> dict:
    out = {}
    for feature in ("search", "chat", "qa", "scan"):
        rows = [r for r in results if r["feature"] == feature]
        if not rows:
            continue
        times = sorted(r["ms"] for r in rows if "ms" in r)
        out[feature] = {
            "cases": len(rows),
            "correct": sum(r["ok"] for r in rows),
            "median_ms": times[len(times) // 2] if times else None,
            "p95_ms": times[min(len(times) - 1, int(0.95 * len(times)))] if times else None,
        }
    scans = [r for r in results if r["feature"] == "scan" and "status" in r]
    known = [r for r in scans if r["expected"] not in ("unknown", "negative")]
    if known:
        out["scan"]["known_correct"] = sum(r["ok"] for r in known)
        out["scan"]["known_cases"] = len(known)
        out["scan"]["known_not_sure"] = sum(r["status"] == "not_sure" for r in known)
        out["scan"]["known_wrong_label"] = sum(r["status"] == "recognized" and not r["ok"] for r in known)
        others = [r for r in scans if r["expected"] in ("unknown", "negative")]
        out["scan"]["other_cases"] = len(others)
        out["scan"]["other_false_accept"] = sum(r["status"] == "recognized" for r in others)
    search = [r for r in results if r["feature"] == "search" and "fallback" in r]
    if search:
        out["search"]["fallback"] = sum(r["fallback"] for r in search)
    for feature in ("chat", "qa"):
        rows = [r for r in results if r["feature"] == feature and "language_match" in r]
        if rows:
            out[feature]["language_match"] = sum(r["language_match"] for r in rows)
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.ai_eval", description=__doc__.split("\n")[0])
    parser.add_argument("url")
    parser.add_argument("--password", required=True, help="the sample accounts' password (SEED_PASSWORD)")
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-password", required=True)
    parser.add_argument("--only", choices=["search", "chat", "qa", "scan"], action="append")
    parser.add_argument("--scan-account", default="traveler1", help="sample traveler for scans (100 a day each)")
    parser.add_argument("--scan-set", choices=["all", "known", "others"], default="all")
    args = parser.parse_args(argv)
    site = Site(args.url)
    admin = site.login(args.admin_email, args.admin_password)
    before = usage(site, admin)
    print(json.dumps({"usage_before": before}), flush=True)
    steps = {
        "search": ("traveler2", eval_search),
        "chat": ("traveler2", eval_chat),
        "qa": ("traveler3", eval_qa),
        "scan": (args.scan_account, lambda site, auth: eval_scan(site, auth, args.scan_set)),
    }
    for name, (account, step) in steps.items():
        if args.only and name not in args.only:
            continue
        step(site, site.login(f"{account}@egyptora.dev", args.password))
    admin = site.login(args.admin_email, args.admin_password)
    after = usage(site, admin)
    report = {"summary": summary(), "usage_before": before, "usage_after": after}
    print("SUMMARY " + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    sys.exit(main())
