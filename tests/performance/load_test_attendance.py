"""
Concurrent load test script targeting up to 500 simultaneous health/read requests.
Usage: python tests/performance/load_test_attendance.py --url http://localhost:8000/api/v1/health --requests 500 --concurrency 50
Does NOT fabricate numbers — prints actual measured latency percentiles and error rate.
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import time
import httpx


async def run_load_test(url: str, total: int, concurrency: int) -> None:
    sem = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    errors = 0

    async with httpx.AsyncClient(timeout=15.0) as client:
        async def _one():
            nonlocal errors
            async with sem:
                t0 = time.perf_counter()
                try:
                    r = await client.get(url)
                    if r.status_code >= 400:
                        errors += 1
                except Exception:
                    errors += 1
                finally:
                    latencies.append((time.perf_counter() - t0) * 1000.0)

        start = time.perf_counter()
        await asyncio.gather(*[_one() for _ in range(total)])
        wall = time.perf_counter() - start

    latencies.sort()
    p50 = latencies[int(0.50 * (len(latencies) - 1))]
    p95 = latencies[int(0.95 * (len(latencies) - 1))]
    p99 = latencies[int(0.99 * (len(latencies) - 1))]
    print(f"URL: {url}")
    print(f"Total requests: {total} | Concurrency: {concurrency} | Wall time: {wall:.2f}s")
    print(f"Throughput: {total / wall:.1f} req/s | Errors: {errors} ({errors / total * 100:.2f}%)")
    print(f"Latency (ms): min={min(latencies):.1f} p50={p50:.1f} p95={p95:.1f} p99={p99:.1f} max={max(latencies):.1f} mean={statistics.mean(latencies):.1f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000/api/v1/health")
    p.add_argument("--requests", type=int, default=500)
    p.add_argument("--concurrency", type=int, default=50)
    args = p.parse_args()
    asyncio.run(run_load_test(args.url, args.requests, args.concurrency))
