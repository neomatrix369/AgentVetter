# Monk MVL Deploy Runbook

**Status**: VERIFIED (operator, 2026-12-03) — exercised on first real deploy (slice 59). ADR-0001 Accepted; gate evidence in `gate-evidence/slice-59.json`.

**Legend**:
- 🤖 **Automatic** — Monk / the agent handles it, no operator action needed
- 👤 **Manual** — operator must act
- 🔴 **Gate** — blocks all progress until cleared

---

## Phase 0 — Pre-deploy: accounts & credentials

| Step | Who | Mode |
|------|-----|------|
| 1. Create a **Monk account** at monkd.io | Operator | 👤 Manual |
| 2. Create a **Supabase account & org**; note the Org ID; generate a Personal Access Token (Account → Access Tokens) with at minimum **database read + write** and **migrations read + write** scopes (the bootstrap applies DDL via the Management API; a read-only or migrations-scoped token returns HTTP 403). When in doubt, enable all scopes. | Operator | 👤 Manual |
| 3. Create a **Modal account**; generate an API token (Settings → API Tokens) giving `modal-token-id` and `modal-token-secret` | Operator | 👤 Manual |
| 4. Add **cloud provider credentials** (e.g. Hetzner API key) in Monk dashboard → Cloud Accounts | Operator + Monk | 👤 Manual |

> **Security rule**: Tier 1 secret values never enter agent chat or git. Enter them only in the Monk local dashboard (http://127.0.0.1:7419/).

---

## Phase 1 — First-time setup: Monk workspace & secrets

| Step | Who | Mode |
|------|-----|------|
| 5. Sign in to Monk & bind workspace | Monk agent (MCP) | 🤖 Automatic |
| 6. Enter the four **Tier 1 secrets** in the Monk dashboard | Operator | 👤 Manual 🔴 Gate |
| 7. Inject Tier 2/3 placeholder secrets (23 scanner / LLM / AI-defense keys) | Monk agent (MCP) | 🤖 Automatic |

**Tier 1 secrets** (enter in Monk dashboard only):
- `supabase-api-token` — Supabase Personal Access Token (**must have database read+write AND migrations read+write scopes**; a read-only or migrations-only token returns HTTP 403 during schema apply)
- `supabase-organization-id` — Supabase Org ID
- `modal-token-id` — Modal API token ID
- `modal-token-secret` — Modal API token secret

> **Tier 2/3 secrets (step 7)**: if Tier 2/3 scanner keys are absent, those scanner engines are silently skipped at scan time — not at deploy time. The deploy succeeds with Tier 1 alone. After deploy, check STATUS.md to know which scanners are unconfigured.

---

## Phase 2 — Infrastructure provisioning

| Step | Who | Mode |
|------|-----|------|
| 8. Review **cluster cost estimate** shown by the agent | Operator | 👤 Manual |
| 9. Create cluster (VM, monkd, cluster domain) | Monk + cloud provider API | 🤖 Automatic |

> Current config: Hetzner **nbg1** (Nuremberg), **cpx22**, ~€0.04/hr, cluster domain `*.runs.onmonk.io`.

---

## Phase 3 — Deploy

| Step | Who | Mode |
|------|-----|------|
| 10. Review deploy plan & **approve** in Monk dashboard | Operator | 👤 Manual 🔴 Gate |
| 11. Create Supabase project (Management API) | Monk Kit → Supabase | 🤖 Automatic |
| 12. Restore & wait for `ACTIVE_HEALTHY` (free-tier projects auto-pause; up to 5 min) | Monk Kit bootstrap | 🤖 Automatic |
| 13. Apply DB schema (`db/schema.sql`) via Management API, with retry for read-only window | Monk Kit bootstrap | 🤖 Automatic |
| 14. PostgREST readiness probe (`/rest/v1/items?select=id&limit=1` → 200) | Monk Kit bootstrap | 🤖 Automatic |
| 15. Deploy Modal scanner app via baked `setup-modal.sh` (**hard failure** — bootstrap fails if Modal deploy exits non-zero; a deploy without Modal is not MVL-complete) | Monk Kit bootstrap → Modal CLI | 🤖 Automatic |
| 16. Start dashboard (nginx:1.27-alpine) and assign HTTPS URL | Monk | 🤖 Automatic |

> **If bootstrap shows crashloop or `failed`**: read the last 30 log lines from the Monk dashboard before retrying.
> Do not hand-edit the database; redeploy instead — all steps are idempotent.

---

## Phase 4 — Verification (MVL-complete gate)

| Step | Who | Mode |
|------|-----|------|
| 17. Run automated probe script | Operator | 👤 Manual |
| 18. Browser DevTools check | Operator | 👤 Manual 🔴 Gate |

### Probe script

```bash
DASHBOARD_URL=https://<monk-url> \
SUPABASE_URL=https://<project>.supabase.co \
SUPABASE_ANON_KEY=<anon-key> \
scripts/monk-mvl-verify.sh
```

Covers: HTTPS reachable · PostgREST 200 · 6 security headers.

### Browser DevTools (manual, required)

Open the dashboard URL. In the Network tab, confirm the Supabase fetch returns 200 and the UI displays data. This cannot be automated.

---

## Phase 5 — Governance & close

| Step | Who | Mode |
|------|-----|------|
| 19. **Accept ADR-0001** — change `docs/adr/0001-monk-deployment-and-packaging.md` status from Proposed → Accepted | O0 coordinator (human HITL) | 👤 Manual 🔴 Gate |
| 20. Fill `gate-evidence/slice-59.json` (provider, region, kit_git_sha, https_url_redacted, postgrest_probe, modal_deploy, schema_pin, adr_0001_status, verified_at, operator_runbook_path) | Operator + Agent | 👤 Manual |
| 21. Code review (nw-software-crafter-reviewer, nw-solution-architect-reviewer) & PR merge | Reviewers + Operator | 👤 Manual |

> **STATUS MVL VERIFIED** may only be claimed after steps 18 and 19 are both complete.

---

## Abort, retry & teardown

- **Schema apply or PostgREST probe fails**: do not mark MVL-complete. Fix the cause and redeploy. Do not hand-edit the database.
- **Modal setup fails**: the deploy fails. There is no warn-and-continue path for MVL.
- **Retry**: redeploy the same Kit entry (`agentvetter/prod`). All steps are idempotent.
- **Teardown**: two steps — purge workloads first, then delete the cluster VM:

  ```bash
  # Step 1 — stop and remove all workloads (requires dashboard approval)
  monk delete agentvetter/prod-v1

  # Step 2 — delete the cluster VM (requires dashboard approval)
  monk cluster rm agentvetter-mvl
  ```

  Via Monk MCP agent (Claude Code / AI hosts):
  ```
  monk_workload_purge  workload=templates/local/agentvetter/prod-v1
  monk_cluster_delete  clusterId=agentvetter-mvl  unlink=true
  ```

  Both steps require operator approval in the Monk local dashboard (`http://127.0.0.1:7419/`).

- **Orphan Supabase project**: delete it by hand in the Supabase dashboard if the deploy was abandoned after step 11.

---

## Quick reference: credential locations

| Secret | Where it lives | Who enters it |
|--------|---------------|---------------|
| `supabase-api-token` | Monk dashboard (Tier 1) | Operator — PAT must have **database R+W** and **migrations R+W** scopes |
| `supabase-organization-id` | Monk dashboard (Tier 1) | Operator |
| `modal-token-id` | Monk dashboard (Tier 1) | Operator |
| `modal-token-secret` | Monk dashboard (Tier 1) | Operator |
| Hetzner API key | Monk dashboard → Cloud Accounts | Operator |
| `DASHBOARD_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY` (for verify script) | `.env.monk` (gitignored) | Operator after deploy |
| All other Tier 2/3 scanner keys | Monk dashboard (injected as placeholders by agent) | Operator (when available) |

> See `.env.example` for the template to copy to `.env.monk`.
