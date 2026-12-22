# GROWTH.md — Abstraction Views Delta

Tracks per-slice abstractions added, changed, or removed. Append a section for each slice when it reaches PASSED.

---

## Slice 61 — Monk Docs Coexistence + Operator Honesty (2026-12-04)

**Wave O (Monk Kit Live packaging)**

**Added abstractions:**
- `docs/explanation/monk-deployment-choices.md` — Explanation doc (DIVIO): Option A vs B decision guide; Monk Kit architecture (Kit/runnable/BYOC); pricing model (5-day trial → free → ~$29/mo).
- `docs/user-guide/monk-deploy.md` — How-to doc (DIVIO): step-by-step deploy for both Option A (Cloudflare Pages) and Option B (Hetzner via Monk); Tier 1 secrets quick reference; Monk local dashboard (127.0.0.1:7419) entry point.
- `docs/reference/monk-operations.md` — Reference doc (DIVIO): Q0–Q6 lookup catalogue (observability, lifecycle, teardown, update, upgrade, orphan cleanup, trial expiry).

**Modified abstractions:**
- `QUICKSTART.md` — Added "Deploy (Cloud)" row to top table; added `## Deploy (Cloud)` section with Option A/B comparison and evidence state.
- `docs/README.md` — Added 3 navigation rows (cloud deploy chooser, deploy how-to, Monk cluster ops) + 3 Setup-and-operation rows.
- `docs/STATUS.md` — Slice 61 IMPLEMENTED entry added under Wave O.

**Evidence-state labelling principle (enforced):**
- `VERIFIED` appears only adjacent to qualifying anchors (Slice 59 deploy proof / (operator,)).
- `DECIDED` used for Cloudflare Pages (Option A) — not independently VERIFIED.
- Workstation Live path remains primary; cloud deploy is additive.

## Slice 80 — Snyk quota circuit breaker (2026-12-22)

**Added abstractions:**
- `scanners._snyk_error_is_quota` — pure detector for the Agent-Scan daily-cap 429.
- `scan_app._snyk_quota_exhausted_today` — derives breaker state from today's `scan_run_scanners` rows (no new table).

**Modified abstractions:**
- `run_snyk(..., quota_exhausted)`, `_run_snyk_group`, `run_all_scanners(..., snyk_quota_exhausted)` — flag threaded to Snyk only; package/SCA targets exempt.
- `docs/research/adapters/scanner-output-adapters.md` §2 — documents the `snyk_quota_exhausted:` detail prefix.

## Slice 81 — Snyk content-hash result reuse (2026-12-22)

**Added abstractions:**
- `scanners.workdir_content_hash` — pure sha256 over sorted (relative path, file bytes), `.git/` excluded.
- `scanners.SNYK_REUSED_DETAIL_PREFIX` (`reused_from:`) — honesty marker + reuse-chain exclusion, mirroring `SNYK_QUOTA_DETAIL_PREFIX`.
- `scanners._snyk_reused_row` — builds the completed reuse row (prior `checks_run`, `reused_from:<scan_run_id>` detail).
- `scan_app._snyk_reusable_prior` / `_snyk_prior_findings` — one query each for the ≤7-day completed prior row and its Snyk findings (both fail open).

**Modified abstractions:**
- `run_snyk(..., prior_result)` — reuse path before prechecks (zero Snyk calls); fresh rows stamped `content_hash = <item_type>:<digest>`. Body extracted to `_run_snyk_scan` so `run_snyk` stays a thin dispatch.
- `_run_snyk_group`, `run_all_scanners(..., snyk_prior_result)` — prior threading to Snyk only.
- `scan_app._scan_item_inner` — prior lookup + findings re-link (new `scan_run_id`/`item_id`); package targets exempt.
- `db/schema.sql` — `scan_run_scanners.content_hash text` (idempotent `add column if not exists`).
- `docs/research/adapters/scanner-output-adapters.md` §2 — documents the `reused_from:` detail prefix and the stamped hash format.
