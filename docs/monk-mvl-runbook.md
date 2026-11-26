# Monk MVL deploy runbook (slice 59 stub)

Status: **draft**. Not yet exercised on a real deploy. Do not mark the Monk path VERIFIED from this file alone.

## Before you start

- ADR-0001 must be **Accepted** before any VERIFIED claim (see `docs/adr/0001-monk-deployment-and-packaging.md`).
- One cloud provider with BYOC credentials. Pick it at deploy time; do not hardcode it here.
- Tier 1 secrets (Supabase + Modal) ready. Enter them only in the **local Monk dashboard**, never in agent chat or in git.

## Deploy

1. Sign in to Monk and enter the Tier 1 secrets in the local dashboard.
2. Start the deploy for the `agentvetter` Kit entry (`prod:agentvetter/prod`).
3. Approve each billable infrastructure step in the dashboard. Record the provider and region you chose.
4. Check bootstrap status in Monk. It must show `succeeded`. If it shows `failed`, read the last 20 log lines and fix before going on.
5. Copy the dashboard HTTPS URL Monk returns.

## Verify

```bash
DASHBOARD_URL=https://<monk-url> \
SUPABASE_URL=https://<project>.supabase.co \
SUPABASE_ANON_KEY=<anon-key> \
scripts/monk-mvl-verify.sh
```

The script covers HTTPS, the PostgREST probe, the negative CORS check (expects 403), and the security headers. It does **not** cover:

- Browser DevTools: the Supabase fetch returns 200 and data shows in the UI (manual, required).
- Tier 1 secrets staying out of chat (process attestation, recorded in gate evidence).

## Abort, retry, teardown

- **Schema apply or PostgREST probe fails:** do not mark MVL-complete. Fix the cause and redeploy. Do not hand-edit the database.
- **Modal setup fails:** the deploy fails. There is no warn-and-continue path for MVL.
- **Retry:** redeploy the same Kit entry. The steps are idempotent.
- **Teardown:** remove the Monk workloads and the Hetzner VM from the Monk dashboard.
- **Orphan Supabase project:** delete it by hand in the Supabase dashboard if the deploy was abandoned after the Supabase step.
