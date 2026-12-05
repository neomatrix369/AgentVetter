# Monk operations reference

> **JTBD:** Help me find the command or procedure I need right now.
>
> This is a Reference doc — look up specific tasks. For background, see
> [explanation/monk-deployment-choices.md](../explanation/monk-deployment-choices.md).
> For first-deploy steps, see [user-guide/monk-deploy.md](../user-guide/monk-deploy.md).

**Evidence state:** ADR-0001 **Accepted** · Slice 59 deploy proof **VERIFIED** (operator, 2026-12-03)

---

## Q0. Observability

### Check workload status

```bash
monk status agentvetter/prod-v1
```

Or per runnable:

```bash
monk status agentvetter/bootstrap-v1
monk status agentvetter/dashboard-v1
```

### Read logs

```bash
# Dashboard logs
monk logs agentvetter/dashboard-v1 | tail -30

# Bootstrap logs (useful after a failed redeploy)
monk logs agentvetter/bootstrap-v1 | tail -20
```

### HTTPS smoke test

```bash
DASHBOARD_URL=https://<monk-url> \
SUPABASE_URL=https://<project>.supabase.co \
SUPABASE_ANON_KEY=<anon-key> \
scripts/monk-mvl-verify.sh
```

The script checks: HTTPS reachable · PostgREST 200 · 6 security headers.

### CORS + positive/negative check

From the browser DevTools console (opened on the dashboard URL):

```javascript
// Positive check — Supabase PostgREST 200
fetch('/rest/v1/items?select=id&limit=1', {
  headers: { apikey: '<SUPABASE_ANON_KEY>', Authorization: 'Bearer <SUPABASE_ANON_KEY>' }
}).then(r => console.log(r.status));  // expect: 200

// Negative check — unauthenticated request should return 401
fetch('/rest/v1/items?select=id&limit=1').then(r => console.log(r.status));  // expect: 401
```

---

## Q1. Service lifecycle

### Pause a single workload

```bash
monk stop agentvetter/dashboard-v1
```

Via Monk MCP agent:

```
monk_workload_stop  workload=templates/local/agentvetter/dashboard-v1
```

### Restart a workload

```bash
monk do agentvetter/dashboard-v1 deploy
```

### Stop everything

```bash
monk stop agentvetter/prod-v1
```

### Restart everything

```bash
monk do agentvetter/prod-v1 deploy
```

### Service dependency order

Bring up in this order if starting from scratch after teardown:
1. Bootstrap (creates Supabase project + schema + deploys Modal)
2. Dashboard (nginx + HTTPS)

Bootstrap only needs to run once; on subsequent deploys it is idempotent.

---

## Q2. Bring down everything — what persists

```bash
# Step 1 — stop and purge all workloads (requires Monk dashboard approval)
monk delete agentvetter/prod-v1

# Step 2 — delete the cluster VM (requires Monk dashboard approval)
monk cluster rm agentvetter-mvl
```

Via Monk MCP agent:

```
monk_workload_purge  workload=templates/local/agentvetter/prod-v1
monk_cluster_delete  clusterId=agentvetter-mvl  unlink=true
```

Both steps require operator approval in the Monk local dashboard ([http://127.0.0.1:7419/](http://127.0.0.1:7419/)).

**What persists after teardown:**

| Data | Persists? | Notes |
|---|---|---|
| Supabase project (schema + scan data) | **Yes** | Delete manually in Supabase dashboard if not needed |
| Modal scan app + secrets | **Yes** | Remove via `modal app stop agentvetter-scan` and Modal dashboard |
| Hetzner VM | **No** — deleted by `cluster rm` | |
| `.env` / `.env.monk` on your machine | **Yes** | Never auto-deleted |

---

## Q3. Update the dashboard after a code change

### Option A (Cloudflare Pages)

```bash
git push origin main
```

Cloudflare automatically rebuilds and redeploys `prototypes/dc-dashboard`.

### Option B (Hetzner via Monk)

```bash
monk do agentvetter/prod-v1 deploy
```

Or via Monk MCP agent:

```
/monk deploy the latest changes
```

The dashboard container (`nginx:1.27-alpine`) will restart with the new build.
Bootstrap is idempotent — it checks for an existing Supabase project and skips
re-creation if `ACTIVE_HEALTHY` is already true.

---

## Q4. Kit version upgrade path

When a new Kit version lands (e.g. `v1.1.0`):

1. Check for schema changes — read the new slice stub and `db/schema.sql` diff
2. Apply any schema migration:

   ```bash
   # In the Supabase SQL Editor, apply the migration script from db/migrations/
   ```

3. Pin to the new version in `latest.yaml`:

   ```yaml
   # latest.yaml — update the inherits line
   inherits: common/agentvetter:v1.1.0
   ```

4. Validate:

   ```bash
   monk validate MANIFEST
   ```

5. Redeploy:

   ```bash
   monk do agentvetter/prod-v1 deploy
   ```

6. Run the HTTPS smoke test to confirm the new version is live.

---

## Q5. Orphan cleanup

### Orphaned Supabase project

If a deploy was abandoned after bootstrap started but before it completed, a Supabase project
may exist with no matching Monk workload.

Delete it in the Supabase dashboard: Organization → Projects → find the orphaned project → Delete.

### Orphaned Modal app / secrets

```bash
modal app stop agentvetter-scan
```

Remove secrets in the Modal dashboard under Secrets.

### Orphaned Hetzner VM

If `monk cluster rm` failed or was skipped, check the Hetzner Cloud Console for a lingering VM.
Delete it there to stop billing.

---

## Q6. Monk trial expiry

The Monk 5-day free trial gives full features. After day 5 on the free tier:

- **1 cluster / 3 runnables** remain usable (AgentVetter Kit uses 2 runnables — fits free tier)
- If you exceed the free tier limits, Monk will pause the extra runnables

**To delete before day 5 (avoid any charge):**

```bash
monk delete agentvetter/prod-v1
monk cluster rm agentvetter-mvl
```

Confirm both steps in the Monk local dashboard ([http://127.0.0.1:7419/](http://127.0.0.1:7419/)).
Then delete the account at [monkd.io](https://monkd.io) → Settings → Account → Delete.

**To upgrade to paid:**
Visit [monkd.io](https://monkd.io) → Billing. The Kit continues running without interruption.

---

## Cross-references

- Background and option comparison: [explanation/monk-deployment-choices.md](../explanation/monk-deployment-choices.md)
- First-deploy steps: [user-guide/monk-deploy.md](../user-guide/monk-deploy.md)
- Full first-deploy runbook (VERIFIED): [monk-mvl-runbook.md](../monk-mvl-runbook.md)
- Decision record: [ADR-0001](../adr/0001-monk-deployment-and-packaging.md)
- Capability status: [STATUS.md § Wave O](../STATUS.md)
