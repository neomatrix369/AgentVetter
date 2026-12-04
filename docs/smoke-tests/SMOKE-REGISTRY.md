# Smoke Test Registry

Run these before any live-cluster teardown and after any change to the
dashboard HTML, bash scripts, or CLI output format. Each entry maps to a
real test file — not a manual checklist.

---

## Coverage Honesty — Dashboard Banner

| ID | Surface | File | Run command | Added |
|----|---------|------|-------------|-------|
| SM-01 | Dashboard HTML (banner DOM) | `prototypes/dc-dashboard/test/agentvetter-coverage-banner-smoke.test.js` | `npm test --prefix prototypes/dc-dashboard` | 2026-12-04 |
| SM-02 | CLI → config round-trip (bash → config.js) | `sandbox/tests/test_coverage_banner_smoke.py` | `uv run python -m pytest sandbox/tests/test_coverage_banner_smoke.py -v` | 2026-12-04 |

### What SM-01 checks (GWT-60.3 / GWT-60.4)
- `COVERAGE_MODE=mvl` → `#partial-coverage-banner` element is inserted into the DOM
- `COVERAGE_MODE=full` → no banner element created at all
- Banner has `role=status`, `aria-live=polite`, correct copy mentioning Tier 2 secrets
- Banner is `position:fixed; top:0; z-index:9999` (stays visible at top of viewport)

### What SM-02 checks (GWT-60.3 / GWT-60.4)
- 0 Tier 2 env vars → `COVERAGE_MODE=mvl`
- 1 Tier 2 env var only → still `COVERAGE_MODE=mvl`
- ≥2 Tier 2 env vars (any combination of SNYK_TOKEN, AI_DEFENSE_API_KEY, TESSL_API_KEY) → `COVERAGE_MODE=full`
- Config JS round-trip: written `COVERAGE_MODE` value is readable back from the file
- Banner condition (`COVERAGE_MODE !== 'full'`) evaluates correctly for both states

### Gap: live-cluster browser check
These tests run with a mock DOM / mocked env vars. Before tearing down a live
cluster, also manually navigate to the deployed dashboard URL and confirm:
- Full-coverage-complete deploy: **no banner** visible
- MVL-only deploy (remove one Tier 2 secret): **orange banner** visible at top

This is not yet automated. Tracked as a future smoke (needs Playwright + live URL).

---

## How to add a new smoke entry

1. Write the test in the appropriate suite (`prototypes/dc-dashboard/test/` for JS, `sandbox/tests/` for Python).
2. Run it locally to confirm it passes.
3. Add a row here with an SM-NN id, surface, file path, run command, and date.
4. Commit both files together.
