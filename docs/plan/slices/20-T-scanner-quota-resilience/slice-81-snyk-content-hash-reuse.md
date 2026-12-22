# Slice 81 — Snyk Content-Hash Result Reuse

> Scenario: Brownfield | MoSCoW: **Should** | Status: 📋 PLANNED
> Wave: **20-T — Scanner quota resilience**
> Depends on: 80 📋 (quota circuit breaker — reused rows must never come from `unreachable`/quota rows)
> Sources: live 429 on 2026-12-22 (`analysis-machine`, "Daily usage limit reached for the public version of Agent-Scan") · token probe 2026-12-22 (see slice 80 Context)

## Session bootstrap
- **Load first**: CLAUDE.md → docs/plan/invariants.md → this stub → slice 80 stub → `sandbox/scanners.py` `run_snyk` (≈L727) → `db/schema.sql` `scan_run_scanners` (≈L53)

## Context
- **Stage objective**: When the scanned content has not changed since a recent completed Snyk scan, reuse that result instead of spending a Snyk Agent-Scan call against the undisclosed daily quota.
- **Why it matters**: The daily cap is small enough that repeated scans of unchanged skills/MCPs exhaust it (hit on 2026-12-22). The circuit breaker (slice 80) stops the bleeding after the first 429; content-hash reuse prevents wasting calls *before* the cap is reached.
- **Honesty rule**: a reused result must say so. The row detail is prefixed `reused_from:<scan_run_id>` so the dashboard and operators can tell a fresh scan from a reused one.

## Non-goals
- Result reuse for Cisco or Tessl scanners (different call patterns; Snyk is the quota-constrained one)
- Snyk SCA (`snyk test`, package targets) — different product and quota
- Client-side throttling / retry / token rotation (rejected in slice 80 design)
- Backfilling `content_hash` on historical rows — old rows simply have `NULL` and are never reuse candidates

## Design (settled)
- **Hash helper** (pure): `workdir_content_hash(workdir) -> str` in `sandbox/scanners.py`. sha256 over the sorted `(relative path, file bytes)` pairs of the acquired workdir (`/tmp/scan-target`), skipping the `.git/` directory (clone metadata must not change the hash). Same content → same hash regardless of file ordering.
- **One schema change**: nullable column `content_hash text` on `scan_run_scanners` in `db/schema.sql`, via the existing idempotent pattern `alter table scan_run_scanners add column if not exists content_hash text;`. `run_snyk` stamps the hash on every new Snyk row it writes.
- **Reuse injection**: `run_snyk` gains an injected `prior_result` param — a `status='completed'` Snyk row with the same `content_hash` and `item_type`, completed within the last 7 days. `scan_app._scan_item_inner` looks it up with one Supabase query (same table/client as the slice-80 lookup; cross-run, time-windowed, global across items — reuse across items is intended because findings are re-stamped with the new `item_id`), plus one query for the prior run's Snyk findings (`scanner_source='Snyk'`) and passes it via `run_all_scanners`.
- **Reuse path**: when `prior_result` is present, `run_snyk` returns a row with `status='completed'` and `checks_run` copied from `prior_result` (so rollup and run status do not regress), whose detail starts `reused_from:<scan_run_id>` and makes **zero** Snyk calls. The prior run's Snyk findings are re-linked by copying them onto the new run.
- **Why a second hash**: `items.content_hash` identifies the item; `scan_run_scanners.content_hash` is the hash of the bytes actually scanned (workdir) and can differ from it.
- **Known bound**: identical-content scans racing before the first hash row lands may each call Snyk once.
- **No reuse chains**: a row whose detail starts `reused_from:` is never itself a `prior_result`, so the 7-day window always counts from the last *real* Snyk scan.
- **Never reused**: `unreachable` rows, `snyk_quota_exhausted:` rows (slice 80), missing-credential rows, rows older than 7 days, rows with `NULL` or mismatched `content_hash`.
- **Dashboard**: the existing `detail` text surfaces `reused_from:…`; no UI change in this slice.

## Output contract
- **Baseline**: every scan calls Snyk even when the target content is byte-identical to a scan from minutes ago.
- Identical content within 7 days → row detail starts `reused_from:<scan_run_id>`; zero subprocess calls; prior findings re-linked.
- Any file change → different hash → Snyk runs normally.
- `unreachable`/quota/missing-credential priors are never reuse candidates.
- Other scanners in the same scan are unaffected.

## Slice Workflow Bundle
- Slice name: `slice-81-snyk-content-hash-reuse`
- Files: `sandbox/scanners.py`, `sandbox/scan_app.py`, `db/schema.sql`, `sandbox/tests/test_scanners_mcp_cli.py` (or sibling Snyk test file), `docs/research/adapters/scanner-output-adapters.md` §2
- Exit criteria: GWT-81.1–81.5 green; `./scripts/quality-gates.sh` green
- Commit pattern: `feat(slice-81): reuse Snyk Agent-Scan result when content hash is unchanged`

## Branch
`slice/81-snyk-content-hash-reuse`

## Spec (GWT)

### GWT-81.1 — Same content within 7 days makes no Snyk call
**Given** a `status='completed'` Snyk row with the same `content_hash` and `item_type`, completed 3 days ago
**When** `run_snyk` runs with that row injected as `prior_result`
**Then** no subprocess is started
**And** the returned row has `status='completed'` and the prior row's `checks_run`
**And** the returned row detail starts with `reused_from:<scan_run_id>`
**And** the new run carries the prior run's Snyk findings

### GWT-81.2 — Changed content produces a different hash and runs Snyk
**Given** a completed Snyk row whose `content_hash` was computed before one file in the workdir changed
**When** `run_snyk` runs
**Then** `workdir_content_hash` returns a different value
**And** no matching `prior_result` is found, so the Snyk subprocess runs normally

### GWT-81.3 — Unreachable and quota priors are never reused
**Given** a Snyk row with `status='unreachable'` (or detail `snyk_quota_exhausted:`) and a matching `content_hash`
**When** `scan_app` computes `prior_result`
**Then** it is `None` and Snyk runs normally

### GWT-81.4 — Other scanners keep running
**Given** a valid `prior_result` causing Snyk reuse
**When** `run_all_scanners` runs for a skill
**Then** Cisco and Tessl rows are produced as before

### GWT-81.5 — Reused rows are not reuse candidates
**Given** a `status='completed'` Snyk row with matching `content_hash` whose detail starts `reused_from:`
**When** `scan_app` computes `prior_result`
**Then** that row is skipped in favour of the original real scan, or `None` if it is older than 7 days

## Before / After checks
| # | Before | After |
|---|--------|-------|
| 1 | Identical re-scan spends a Snyk call | Detail starts `reused_from:`; zero Snyk calls |
| 2 | No way to tell a reused result from a fresh one | `reused_from:<scan_run_id>` prefix + re-linked findings |
| 3 | `db/schema.sql` | `scan_run_scanners` gains nullable `content_hash text` (idempotent `add column if not exists`) |
