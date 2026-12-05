# Monk deployment choices

> **JTBD:** Help me understand the options and choose.
>
> This is an Explanation doc. For step-by-step deploy instructions, see
> [user-guide/monk-deploy.md](../user-guide/monk-deploy.md).

**Evidence state:** ADR-0001 **Accepted** · Slice 59 deploy proof **VERIFIED** (operator, 2026-12-03)
→ [ADR-0001](../adr/0001-monk-deployment-and-packaging.md) · [STATUS.md](../STATUS.md)

---

## The two cloud deploy options

AgentVetter has two cloud deploy paths alongside the default workstation Live path.

| | **Option A — Cloudflare Pages** | **Option B — Hetzner via Monk** |
|---|---|---|
| **What runs in the cloud** | Dashboard HTML/JS files only | Full stack: bootstrap container + dashboard + HTTPS ingress |
| **Infrastructure** | Cloudflare CDN (no server) | Hetzner VPS managed by Monk orchestrator |
| **Cost** | Free tier (100K requests/day) | ~€0.04/hr (cpx22) + Monk free tier (1 cluster / 3 runnables) |
| **Supabase + Modal** | Still required (same as workstation) | Provisioned by Monk Kit bootstrap |
| **Automation** | Manual git-push to Pages | Monk handles VM, secrets, schema, Modal deploy |
| **Monk required?** | No | Yes |
| **Best for** | Teams already using Cloudflare; minimal infra | One-command full-stack deploy; Monk agent workflows |

The workstation Live path (clone → fill `.env` → `agentvetter setup`) remains the documented default and is unchanged.

---

## What is a Monk Kit?

A Monk Kit is a bundle of files in this repo — a MANIFEST, templates, and secrets declarations — that tells
the Monk orchestrator exactly what to provision. When you run a Monk deploy, Monk reads the Kit, provisions a
cluster VM (Hetzner in the reference config), injects your secrets, and starts the described workloads.

For AgentVetter, the Kit lives in this repo:

```
MANIFEST          # entry-point: declares the agentvetter package and its runnables
v1.0.0.yaml       # pinned version template (bootstrap + dashboard workloads)
latest.yaml       # floating alias that inherits v1.0.0.yaml
common.yaml       # shared variables (image, port, paths)
bootstrap/        # one-shot container: creates Supabase project, applies schema, deploys Modal
```

The Kit file `test -f MANIFEST` check is the proof that slice 58 ✅ landed.

---

## What is a runnable?

Monk's term for a managed workload — roughly equivalent to a service in Docker Compose.
AgentVetter's Kit defines two runnables:

| Runnable | What it runs |
|---|---|
| `bootstrap-v1` | One-shot: Supabase project create → schema apply → Modal deploy → probe |
| `dashboard-v1` | Persistent: nginx:1.27-alpine serving the dashboard over HTTPS |

---

## What does BYOC mean?

Bring Your Own Cloud. You supply the Hetzner API key; Monk provisions and manages the VM on your behalf.
The AgentVetter dashboard and bootstrap container run on a VM you own — not on Monk's infrastructure.

---

## Monk pricing

- **5-day free trial** — full features, no credit card required at sign-up
- **Free tier** — 1 cluster / 3 runnables after trial (AgentVetter Kit uses both runnables)
- **Paid** — from ~$29/month for unlimited clusters

> Delete the cluster before day 5 of the trial if you are not upgrading. See
> [monk-operations.md Q6](../reference/monk-operations.md#q6-monk-trial-expiry).

---

## Which option should I choose?

```
Need the full-stack automated path with Monk agent commands?
  → Option B (Hetzner via Monk)

Already have Cloudflare and want the simplest possible hosting for the dashboard?
  → Option A (Cloudflare Pages)

Not sure / first time?
  → Option B — the slice 59 VERIFIED path gives the most complete reference.
```

Once you've chosen, follow [user-guide/monk-deploy.md](../user-guide/monk-deploy.md).

---

## What Monk does for AgentVetter (Option B summary)

The Monk Kit deploy replaces the manual workstation steps with a single orchestrated flow:

1. Monk provisions a Hetzner VM and installs the Monk daemon
2. Monk injects Tier 1 secrets (Supabase PAT, Org ID, Modal token) from the local dashboard
3. The `bootstrap-v1` container: creates the Supabase project → waits for `ACTIVE_HEALTHY` →
   applies `db/schema.sql` via the Management API → probes PostgREST → deploys the Modal scan app
4. Monk starts `dashboard-v1` (nginx) with a generated config, assigns an HTTPS URL under `*.runs.onmonk.io`

All of this is automatic after the operator approves the deploy plan in the Monk local dashboard.
Tier 2/3 scanner keys are injected as placeholders; absent keys mean those scanner engines are skipped
at scan time, not at deploy time.

**Security rule:** Tier 1 secret values never enter agent chat or git. Enter them only in the
Monk local dashboard at [http://127.0.0.1:7419/](http://127.0.0.1:7419/).
See [Monk Local Dashboard docs](https://docs.monk.io/getting-started/local-dashboard).

---

## Monk Kit readiness checklist (for contributors)

Before claiming Option B is deployable from your branch:

| Check | File | What to verify |
|---|---|---|
| Kit entry point | `MANIFEST` | `REPO=agentvetter`, `ENTRY=agentvetter/prod` present |
| Pinned template | `v1.0.0.yaml` | `bootstrap-v1` and `dashboard-v1` runnables defined |
| Floating alias | `latest.yaml` | `inherits: common/agentvetter:v1.0.0` |
| Bootstrap image | `bootstrap/Dockerfile` | Installs `modal`, `supabase`, `psycopg2` |
| Secrets list | `MANIFEST` | All 4 Tier 1 secrets declared |

---

## Cross-references

- Decision record: [ADR-0001](../adr/0001-monk-deployment-and-packaging.md)
- Step-by-step deploy: [user-guide/monk-deploy.md](../user-guide/monk-deploy.md)
- Ongoing operations: [reference/monk-operations.md](../reference/monk-operations.md)
- Full runbook (VERIFIED deploy, slice 59): [monk-mvl-runbook.md](../monk-mvl-runbook.md)
- Capability status: [STATUS.md § Wave O](../STATUS.md)
- Plan wave: [TRAIL.md Wave 15-O](../plan/TRAIL.md)
