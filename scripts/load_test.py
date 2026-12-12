"""A small load test: N clients call one endpoint for a while; prints requests per second and latency.

    python -m scripts.load_test http://localhost:8000/api/v1/landing --clients 20 --seconds 10
    python -m scripts.load_test https://staging.example/api/v1/auth/login --method POST \\
        --json '{"email": "load@example.com", "password": "..."}' --clients 10

PERF-001: use it on staging to check the agreed targets before launch (one endpoint at a time, from a machine
near the servers). It only reads unless you point it at a POST; don't run it against production.
"""

import argparse
import asyncio
import json
import statistics
import time

import httpx


async def worker(client: httpx.AsyncClient, args, until: float, latencies: list[float], codes: dict) -> None:
    body = json.loads(args.json) if args.json else None
    while time.perf_counter() < until:
        started = time.perf_counter()
        try:
            res = await client.request(args.method, args.url, json=body)
            codes[res.status_code] = codes.get(res.status_code, 0) + 1
        except httpx.HTTPError as exc:
            codes[type(exc).__name__] = codes.get(type(exc).__name__, 0) + 1
        latencies.append((time.perf_counter() - started) * 1000)


async def run(args) -> dict:
    latencies: list[float] = []
    codes: dict = {}
    limits = httpx.Limits(max_connections=args.clients, max_keepalive_connections=args.clients)
    async with httpx.AsyncClient(timeout=30, limits=limits) as client:
        started = time.perf_counter()
        until = started + args.seconds
        await asyncio.gather(*(worker(client, args, until, latencies, codes) for _ in range(args.clients)))
        elapsed = time.perf_counter() - started
    latencies.sort()
    pick = lambda q: latencies[min(len(latencies) - 1, int(q * len(latencies)))] if latencies else 0  # noqa: E731
    return {
        "requests": len(latencies),
        "per_second": round(len(latencies) / elapsed, 1),
        "p50_ms": round(statistics.median(latencies), 1) if latencies else 0,
        "p95_ms": round(pick(0.95), 1),
        "p99_ms": round(pick(0.99), 1),
        "status": codes,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.load_test", description=__doc__.split("\n")[0])
    parser.add_argument("url")
    parser.add_argument("--method", default="GET")
    parser.add_argument("--json", help="request body for POST")
    parser.add_argument("--clients", type=int, default=20)
    parser.add_argument("--seconds", type=float, default=10)
    print(json.dumps(asyncio.run(run(parser.parse_args(argv)))))


if __name__ == "__main__":
    main()
