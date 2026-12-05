# Deploy AgentVetter on the cloud

> **JTBD:** Help me execute the deploy I've chosen.
>
> This is a How-to guide. For background on the two cloud options and how to
> choose, see [explanation/monk-deployment-choices.md](../explanation/monk-deployment-choices.md).
> For ongoing operations after deploy, see [reference/monk-operations.md](../reference/monk-operations.md).

**Evidence state:** ADR-0001 **Accepted** · Slice 59 deploy proof **VERIFIED** (operator, 2026-12-03)
· Cloudflare Pages (Option A) is **DECIDED** — not independently VERIFIED.
→ [ADR-0001](../adr/0001-monk-deployment-and-packaging.md) · [STATUS.md](../STATUS.md)

---

## P2. Prerequisites checklist

Both options require Supabase and Modal.

### Common (both options)

- [ ] **Supabase account** — [supabase.com](https://supabase.com) · [setup guide](supabase-setup.md)
- [ ] **Modal account** — [modal.com](https://modal.com) · [setup guide](modal-setup.md)
- [ ] **Cloudflare account** — [cloudflare.com](https://www.cloudflare.com) · a Pages project configured:
  - Framework: **None**
  - Build output: `prototypes/dc-dashboard`
  - Env vars set in Pages Settings (see Option A steps below)

### Option B only (Hetzner via Monk)

- [ ] **Hetzner account** — [hetzner.com](https://www.hetzner.com) · generate an API token (Projects → API Tokens)
- [ ] **Monk installed** — [Monk install docs](https://docs.monk.io/getting-started/first-deployment)
- [ ] **Monk account** — register at [monkd.io](https://monkd.io) · 5-day free trial, no credit card at sign-up
- [ ] **Monk authenticated** — `monk login`
- [ ] **Pricing note** — Monk free tier: 1 cluster / 3 runnables. AgentVetter uses 2 runnables.
  Delete the cluster before day 5 of the trial if not upgrading.

---

## P3. Local-workflow verification gate

Before deploying, confirm your local path works:

```bash
# Dashboard loads in file:// mode
node scripts/serve-dashboard.mjs
# Open http://127.0.0.1:8765/ and select Mock (demo data)

# Redact import works
uv run python -c "from sandbox.redact import redact_secrets; print('ok')"

# CLI smoke check
agentvetter scan --dry-discover ./fixtures/skills/safe-csv-cleaner
```

If any of these fail, resolve locally before deploying to the cloud.

---

## Choose your path

Read the instructions for **one** path only — skip the other entirely.

- **[Option A — Cloudflare Pages](#option-a--cloudflare-pages-deploy-steps)**
- **[Option B — Hetzner via Monk](#option-b--hetzner-via-monk-deploy-steps)**

---

## Option A — Cloudflare Pages deploy steps

> **By the end of this path you'll have:** a live Cloudflare Pages dashboard
> serving Supabase data, with security headers configured.

### A1. Connect the repo to Cloudflare Pages

1. In the Cloudflare dashboard → Pages → Create a project → Connect to Git
2. Select your fork of `neomatrix369/AgentVetter`
3. Build settings:
   - **Framework preset:** None
   - **Build command:** *(leave blank)*
   - **Build output directory:** `prototypes/dc-dashboard`

### A2. Set environment variables in Pages Settings

Go to your Pages project → Settings → Environment variables → Production.
Add these (see [env-vars.md](env-vars.md) for how to get each value):

| Variable | Where to get it |
|---|---|
| `SUPABASE_URL` | Supabase project → API → Project URL |
| `SUPABASE_ANON_KEY` | Supabase project → API → `anon` `public` key |

> These variables are baked into the static config file at build time.
> Never commit their values to git.

### A3. Deploy

```bash
# Trigger a deploy from the Cloudflare Pages dashboard, or push to main:
git push origin main
```

Cloudflare builds and publishes `prototypes/dc-dashboard` to your Pages URL.

### A4. Add security headers

Create `prototypes/dc-dashboard/_headers` (if it does not exist) with:

```
/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
```

Commit and push to trigger a redeploy.

### A5. Verify

```bash
# List recent deployments
wrangler pages deployments list --project-name <your-project-name>
```

Open the Pages URL, select **Live (Supabase)** in the dashboard, and confirm data loads.

---

## Option B — Hetzner via Monk deploy steps

> **By the end of this path you'll have:** a live Hetzner HTTPS dashboard
> serving Supabase data, with security headers configured and scanner engines
> reachable via their keys.

### B1. Install Monk and authenticate

```bash
# Install Monk (macOS / Linux)
curl -s https://get.monk.io | bash

# Authenticate
monk login
```

Follow [Monk First Deployment](https://docs.monk.io/getting-started/first-deployment) if needed.

### B2. Add Hetzner as a cloud provider

```bash
monk cluster provider ensure --cloud hetzner --name hetzner-main
```

Monk will prompt for your Hetzner API token. Enter it when asked.

### B3. Validate the Kit

From the repo root:

```bash
monk validate MANIFEST
```

Expected output: `Validation OK`. If not, check that `MANIFEST`, `v1.0.0.yaml`, `latest.yaml`,
`common.yaml`, and `bootstrap/Dockerfile` all exist.

### B4. Enter Tier 1 secrets in the Monk local dashboard

**Security rule:** These values never enter agent chat or git. Enter them only
in the Monk local dashboard at [http://127.0.0.1:7419/](http://127.0.0.1:7419/).
See [Monk Local Dashboard docs](https://docs.monk.io/getting-started/local-dashboard).

| Secret | How to get it |
|---|---|
| `supabase-api-token` | Supabase Account → Access Tokens — **must have database R+W AND migrations R+W scopes** |
| `supabase-organization-id` | Supabase dashboard → org URL or Settings → Organization ID |
| `modal-token-id` | Modal Settings → API Tokens |
| `modal-token-secret` | Modal Settings → API Tokens (same token) |

### B5. Select region and deploy

```bash
# Create the cluster (Hetzner nbg1 / cpx22 — ~€0.04/hr)
monk cluster create --cloud hetzner --region nbg1 --type cpx22 --name agentvetter-mvl
```

The agent will show a cost estimate. Review and approve in the Monk local dashboard (http://127.0.0.1:7419/).

Then deploy:

```bash
monk do agentvetter/prod-v1 deploy
```

Monk provisions the VM, injects secrets, and starts the bootstrap container.

### B6. Check bootstrap status

```bash
monk status agentvetter/bootstrap-v1
```

Wait until status is `succeeded`. Bootstrap runs the full Tier-1 stack:
Supabase project → `ACTIVE_HEALTHY` → schema apply → PostgREST probe → Modal deploy.

If bootstrap shows `failed` or `crash-loop`, read B7 below.

### B7. Bootstrap failure recovery

```bash
# Read the last 20 lines of bootstrap logs
monk logs agentvetter/bootstrap-v1 | tail -20
```

Common causes:

| Symptom | Fix |
|---|---|
| `HTTP 403` on schema apply | Supabase token missing **migrations R+W** scope — regenerate with both scopes |
| `Modal deploy exits non-zero` | Check `modal-token-id` / `modal-token-secret` values in dashboard |
| PostgREST probe timeout | Supabase free-tier project may be paused — wait up to 5 min for `ACTIVE_HEALTHY` |

Manual fallback (schema only):

```bash
# Apply schema by hand via Supabase SQL editor
# Copy contents of db/schema.sql and run in the Supabase Console → SQL Editor
```

Re-deploy after fixing:

```bash
monk do agentvetter/prod-v1 deploy
```

All bootstrap steps are idempotent — safe to retry.

---

## A. What Monk does for AgentVetter (Option B recap)

**VERIFIED** (operator, 2026-12-03 — slice 59): Monk handles the following automatically
after you approve the deploy plan:

1. Provisions Hetzner VM + installs Monk daemon
2. Injects Tier 1 secrets from the local dashboard
3. Runs `bootstrap-v1`: Supabase project create → schema apply → PostgREST probe → Modal deploy
4. Starts `dashboard-v1`: nginx with HTTPS URL under `*.runs.onmonk.io`

Tier 2/3 scanner keys are injected as placeholders; absent keys skip those scanners at scan time,
not at deploy time.

Monk plugin commands you can use after deploy:

| Command | Effect |
|---|---|
| `/monk show me what's running` | Lists active workloads and their status |
| `/monk deploy the latest changes` | Redeploys with the latest Kit version |
| `/monk stop bootstrap` | Stops the bootstrap container (not needed after first deploy) |

---

## B. Monk-readiness checklist

What each Kit file does — for contributors verifying a branch deploy:

| File | Purpose |
|---|---|
| `MANIFEST` | Entry-point: declares `agentvetter` package, entry `agentvetter/prod`, secrets list |
| `common.yaml` | Shared vars: image name, port, paths |
| `v1.0.0.yaml` | Pinned template: `bootstrap-v1` + `dashboard-v1` runnable definitions |
| `latest.yaml` | Floating alias: `inherits: common/agentvetter:v1.0.0` |
| `bootstrap/Dockerfile` | One-shot container image: installs modal, supabase CLI, psycopg2 |

---

## G. Secrets quick reference table

Where to get all keys needed for a full-coverage deploy:

| Secret | Option | Where to get it |
|---|---|---|
| `SUPABASE_URL` | A + B | Supabase project → API → Project URL |
| `SUPABASE_ANON_KEY` | A + B | Supabase project → API → `anon public` key |
| `supabase-api-token` | B (Monk) | Supabase Account → Access Tokens (database+migrations R+W) |
| `supabase-organization-id` | B (Monk) | Supabase Settings → Organization ID |
| `modal-token-id` | B (Monk) | Modal Settings → API Tokens |
| `modal-token-secret` | B (Monk) | Modal Settings → API Tokens |
| `SNYK_TOKEN` | Optional (Tier 2) | [app.snyk.io](https://app.snyk.io) → Account Settings → API Token |
| `TESSL_TOKEN` / `TESSL_WORKSPACE` | Optional (Tier 2) | [tessl.io](https://tessl.io) dashboard |
| `AI_DEFENSE_API_KEY` | Optional (Tier 2) | Cisco AI Defense account |
| `HETZNER_API_TOKEN` | B (cluster) | Hetzner Cloud Console → API Tokens |

Tier 2 scanner keys are optional — absent keys cause those engines to skip, not fail the deploy.
Tier 3 keys (SIE, Alibaba Model Studio, Ossprey) are pass-through; absence never affects deploy.
See [env-vars.md](env-vars.md) for the complete list and procurement steps.

---

## After deploy succeeds

- Run the verification script to confirm HTTPS + PostgREST:
  ```bash
  DASHBOARD_URL=https://<your-url> \
  SUPABASE_URL=https://<project>.supabase.co \
  SUPABASE_ANON_KEY=<anon-key> \
  scripts/monk-mvl-verify.sh
  ```
- For ongoing operations (pause, restart, upgrade, teardown): →
  [reference/monk-operations.md](../reference/monk-operations.md)
- Full runbook (VERIFIED deploy steps, slice 59): →
  [monk-mvl-runbook.md](../monk-mvl-runbook.md)
