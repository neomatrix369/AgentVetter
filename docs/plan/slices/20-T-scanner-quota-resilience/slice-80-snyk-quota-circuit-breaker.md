# Slice 80 — Snyk Agent-Scan Quota Circuit Breaker

> Scenario: Brownfield | MoSCoW: **Must** | Status: 🔨 IN PROGRESS
> Wave: **20-T — Scanner quota resilience**
> Depends on: 11 (delta slice; Snyk v0.6 envelope parsing) · 79 ✅ (redaction on scanner rows)
> Sources: live 429 on 2026-12-22 (`analysis-machine`, "Daily usage limit reached for the public version of Agent-Scan") · token probe 2026-12-22 (see Context)

## Session bootstrap
- **Load first**: CLAUDE.md → docs/plan/invariants.md → this stub → `sandbox/scanners.py` `run_snyk` (≈L727) + `_snyk_error_is_auth` (≈L166)

## Context
- **Stage objective**: When Snyk says the public Agent-Scan daily quota is used up, stop calling it for the rest of that quota day and say so honestly.
- **Why it matters**: Today a quota 429 is reported as `unreachable` (looks like an outage), and every following scan still spends a sandbox run and a Snyk call that is certain to fail.
- **Evidence (token probe 2026-12-22)**: free-tier org (`/v1/org/{id}/entitlements` all `false`); Agent-Scan gateway limits are 6/s · 60/min · 600/h per `principal_id`; the **daily** Agent-Scan cap is enforced in Snyk's application layer and is **not** exposed by any API or header. Client-side throttling cannot raise it.
- **Hypothesis (verify in slice)**: the quota day resets at 00:00 UTC. If the first post-reset call still 429s, the breaker re-trips — failure mode is one wasted call, not a missed scan.

- **Known bound**: concurrent scans started before the first quota row lands may each spend one extra call; waste is at most one call per in-flight scan.

## Non-goals
- Client-side throttling / token bucket (gateway limits are ~100× above our volume)
- Retry with backoff on quota 429 (retries against a daily cap only burn calls)
- Rotating multiple tokens to bypass the cap (likely breaches Snyk terms)
- Snyk SCA (`snyk test`, package targets) — different product and quota
- Result reuse by content hash → slice 81

## Design (settled)
- **No new table, no schema change.** The breaker state is derived from existing `scan_run_scanners` rows: a `Snyk` row with **`status='unreachable'` + `detail` prefixed `snyk_quota_exhausted:`** completed at or after today's 00:00 UTC. Status enum is unchanged, so `db/schema.sql` is untouched.
- **Detector** (pure): `_snyk_error_is_quota(err) -> bool` beside `_snyk_error_is_auth`; true when `exception` contains `429` **and** `message` contains `Daily usage limit`.
- **Trip**: in `run_snyk`, if every collected error is quota → row detail `snyk_quota_exhausted: <vendor message>`.
- **Short-circuit** (Agent-Scan targets only — skill/MCP; package/SCA targets ignore the flag): `run_snyk` gains an injected `quota_exhausted: bool = False` param; when true it returns the same quota row **without** running the CLI. `scan_app._scan_item_inner` computes it with one Supabase query on `scan_run_scanners` (same table/client as the Tessl prior-row lookups, but a cross-run filter: `completed_at >= today 00:00 UTC`, not `scan_run_id`-scoped). The query is global, not per item: the quota belongs to the Snyk principal, so any item's quota row trips the breaker and passes it via `run_all_scanners`.
- **Dashboard**: the existing `detail` text surfaces the reason; no UI change in this slice.

## Output contract
- **Baseline**: quota 429 → `unreachable` with raw vendor text; next scan calls Snyk again.
- Quota 429 → row detail starts `snyk_quota_exhausted:`; auth 401 behaviour unchanged.
- With a quota row since 00:00 UTC present, the next Snyk run issues **zero** subprocess calls.
- Next UTC day → Snyk runs normally.
- Other scanners in the same scan are unaffected.

## Slice Workflow Bundle
- Slice name: `slice-80-snyk-quota-circuit-breaker`
- Files: `sandbox/scanners.py`, `sandbox/scan_app.py`, `sandbox/tests/test_scanners_mcp_cli.py` (or sibling Snyk test file), `docs/research/adapters/scanner-output-adapters.md` §2
- Exit criteria: GWT-80.1–80.5 green; `./scripts/quality-gates.sh` green
- Commit pattern: `feat(slice-80): stop calling Snyk Agent-Scan after daily quota 429`

## Branch
`slice/80-snyk-quota-circuit-breaker`

## Spec (GWT)

### GWT-80.1 — Quota 429 is named, not an outage
**Given** `snyk-agent-scan` returns a path error with exception `429 … Too Many Requests` and message `Daily usage limit reached…`
**When** `run_snyk` maps the envelope
**Then** the Snyk row detail starts with `snyk_quota_exhausted:`
**And** an auth 401 envelope still maps to `skipped_missing_credential`

### GWT-80.2 — Tripped breaker makes no Snyk call
**Given** `quota_exhausted=True`
**When** `run_snyk` runs for a skill or MCP target
**Then** no subprocess is started
**And** the returned row detail starts with `snyk_quota_exhausted:`

### GWT-80.3 — Breaker state comes from today's rows only
**Given** a Snyk row with a `snyk_quota_exhausted:` detail completed yesterday (UTC) and none today
**When** `scan_app` computes `quota_exhausted`
**Then** it is `False`

### GWT-80.4 — Other scanners keep running
**Given** `quota_exhausted=True`
**When** `run_all_scanners` runs for a skill
**Then** Cisco and Tessl rows are produced as before

### GWT-80.5 — Package (SCA) targets are not tripped
**Given** `quota_exhausted=True`
**When** `run_snyk` runs for a package target (`snyk test`)
**Then** the Snyk SCA CLI still runs and the row is not `snyk_quota_exhausted:`

## Before / After checks
| # | Before | After |
|---|--------|-------|
| 1 | Quota 429 shows as generic `unreachable` | Detail starts `snyk_quota_exhausted:` |
| 2 | Each scan after a 429 calls Snyk again | Zero Snyk calls until next 00:00 UTC |
| 3 | `db/schema.sql` | Unchanged |
