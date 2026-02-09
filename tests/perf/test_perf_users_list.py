import os
import asyncio
import statistics
import pytest
from playwright.async_api import async_playwright
from playwright._impl._errors import Error as PlaywrightError

BASE_URL = os.getenv("BASE_URL", "https://gorest.co.in/public/v2").rstrip("/") + "/"


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    values_sorted = sorted(values)
    idx = int(p * (len(values_sorted) - 1))
    return values_sorted[idx]


@pytest.mark.performance
@pytest.mark.asyncio
async def test_perf_list_users_concurrent():
    vus = int(os.getenv("VUS", "20"))
    iterations = int(os.getenv("ITERATIONS", "5"))
    timeout_ms = int(os.getenv("TIMEOUT_MS", "10000"))
    max_in_flight = int(os.getenv("MAX_IN_FLIGHT", "10"))
    retries = int(os.getenv("RETRIES", "2"))

    # Thresholds
    max_error_rate = float(os.getenv("MAX_ERROR_RATE", "0.02"))
    p95_ms_budget = float(os.getenv("P95_MS", "1500"))

    sem = asyncio.Semaphore(max_in_flight)

    async with async_playwright() as p:
        ctx = await p.request.new_context(base_url=BASE_URL, timeout=timeout_ms)

        # --- Preflight: detect if this environment is blocked by GoREST ---
        pre = await ctx.get("users?page=1&per_page=1")
        await pre.body()

        if pre.status in (403, 429):
            await ctx.dispose()
            pytest.skip(
                f"Perf test skipped: GoREST returned {pre.status} from this environment "
                f"(common in CI/shared runner IPs). Run perf locally or use a dedicated load tool/service."
            )

        if pre.status != 200:
            # Not blocked, but unexpected response. Fail early with details.
            text = await pre.text()
            await ctx.dispose()
            raise AssertionError(f"Preflight failed: status={pre.status}, body={text[:500]}")

        # --- Actual perf run ---
        latencies_ms: list[float] = []
        errors: list[str] = []
        status_counts: dict[int, int] = {}

        async def one_request() -> None:
            async with sem:
                for attempt in range(retries + 1):
                    t0 = asyncio.get_running_loop().time()
                    try:
                        resp = await ctx.get("users?page=1&per_page=10")
                        t1 = asyncio.get_running_loop().time()
                        latencies_ms.append((t1 - t0) * 1000)

                        status_counts[resp.status] = status_counts.get(resp.status, 0) + 1
                        await resp.body()

                        if resp.status != 200:
                            errors.append(f"HTTP {resp.status}")
                        return

                    except PlaywrightError as e:
                        msg = str(e)
                        is_transient = any(
                            s in msg for s in ("ECONNRESET", "ETIMEDOUT", "Timeout", "socket hang up")
                        )
                        if attempt < retries and is_transient:
                            await asyncio.sleep(0.05 * (attempt + 1))
                            continue
                        errors.append(msg)
                        return

        async def one_user() -> None:
            for _ in range(iterations):
                await one_request()

        await asyncio.gather(*[one_user() for _ in range(vus)])
        await ctx.dispose()

    total_requests = vus * iterations
    ok_200 = status_counts.get(200, 0)
    error_count = len(errors)
    error_rate = error_count / total_requests if total_requests else 0.0

    p50 = statistics.median(latencies_ms) if latencies_ms else 0.0
    p95 = percentile(latencies_ms, 0.95)
    p99 = percentile(latencies_ms, 0.99)
    max_lat = max(latencies_ms) if latencies_ms else 0.0

    print("\n=== PERF SUMMARY ===")
    print(f"BASE_URL={BASE_URL}")
    print(f"VUS={vus} ITERATIONS={iterations} TOTAL={total_requests} MAX_IN_FLIGHT={max_in_flight} RETRIES={retries}")
    print(f"Statuses: {dict(sorted(status_counts.items()))}")
    print(f"OK(200)={ok_200}/{total_requests} ErrorCount={error_count} ErrorRate={error_rate:.2%}")
    print(f"Latency ms: p50={p50:.1f} p95={p95:.1f} p99={p99:.1f} max={max_lat:.1f}")

    if errors:
        print("\nSample errors (up to 5):")
        for e in errors[:5]:
            print(f"- {e}")

    assert error_rate <= max_error_rate, f"Error rate too high: {error_rate:.2%} (max {max_error_rate:.2%})"
    assert p95 <= p95_ms_budget, f"p95 too slow: {p95:.1f}ms (budget {p95_ms_budget:.1f}ms)"
