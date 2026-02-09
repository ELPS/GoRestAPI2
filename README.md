<!-- README.md -->
# GoREST API Tests (Playwright Python + Pytest)

## Setup
1. Create a virtualenv and install deps:
   - `pip install -r requirements.txt`
2. Install Playwright browsers:
   - `playwright install`
3. Set environment variables:
   - `export GOREST_TOKEN="YOUR_TOKEN"`
   - Optional: `export BASE_URL="https://gorest.co.in/public/v2"`
4. Run:
   - `pytest`

## Suites
- Smoke: `pytest -m smoke`
- Auth: `pytest -m auth`
- Negative: `pytest -m negative`
- E2E: `pytest -m e2e`

## Notes
GoREST is a shared sandbox. Some create/update/delete operations may return `404` later due to sandbox resets or visibility rules. Tests are written to validate API behavior and error shapes while staying runnable end-to-end.

## Performance
Performance tests are lightweight concurrency checks implemented with **Playwright async API + pytest**.

They are intended to:
- Validate basic API responsiveness under load
- Detect latency regressions (p95)
- Enforce simple performance thresholds in CI

Run performance tests:
- `pytest -m performance`

Recommended command with parameters:
- `VUS=30 ITERATIONS=10 MAX_IN_FLIGHT=8 RETRIES=2 MAX_ERROR_RATE=0.05 P95_MS=3000 pytest -m performance`

### Performance Parameters
Performance tests are configured via environment variables:

- `VUS` – number of virtual users (default: `20`)
- `ITERATIONS` – requests per virtual user (default: `5`)
- `MAX_IN_FLIGHT` – max concurrent in-flight requests (default: `10`)
- `RETRIES` – retries for transient network errors (default: `2`)
- `TIMEOUT_MS` – request timeout in ms (default: `10000`)
- `MAX_ERROR_RATE` – allowed error rate (default: `0.02`)
- `P95_MS` – maximum allowed p95 latency in ms (default: `1500`)
- `PERF_OUT_DIR` – output directory for performance reports (default: `reports/`)

### Reports
- HTML report:
  - `pytest -m performance --html=reports/perf_report.html --self-contained-html`
- Metrics JSON:
  - Saved automatically to `reports/perf_users_list_metrics.json`

### Notes
Performance tests hit the public GoREST sandbox. High latency or occasional connection resets are expected at higher concurrency. Failures may indicate API throttling rather than functional defects. These tests are designed for regression detection, not full-scale load testing.

