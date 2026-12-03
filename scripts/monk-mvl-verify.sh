#!/usr/bin/env bash
# MVL deploy probe for the Monk Kit (slice 59, GWT-59.4 + CORS checks).
#
# Probes a live Monk deployment over HTTP only. It never calls the monk CLI
# and never prints secret values. Run it by hand after a deploy; it is a
# manual VERIFIED probe, not a CI gate.
#
# Required env:
#   DASHBOARD_URL       HTTPS URL Monk returned for the dashboard runnable
#   SUPABASE_URL        https://<project>.supabase.co
#   SUPABASE_ANON_KEY   anon key (read-only probe; never the service key)
# Optional env:
#   ATTACKER_ORIGIN     origin expected to be rejected (default attacker.example.com)
#
# Exit 0 only when every probe passes.

set -euo pipefail

: "${DASHBOARD_URL:?set DASHBOARD_URL to the Monk HTTPS dashboard URL}"
: "${SUPABASE_URL:?set SUPABASE_URL}"
: "${SUPABASE_ANON_KEY:?set SUPABASE_ANON_KEY}"
ATTACKER_ORIGIN="${ATTACKER_ORIGIN:-https://attacker.example.com}"

failures=0

pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; failures=$((failures + 1)); }

# GWT-59.4: HTTPS reachable.
case "$DASHBOARD_URL" in
  https://*) pass "dashboard URL is https" ;;
  *) fail "dashboard URL is not https" ;;
esac

status_code() {
  # $1 = origin header value; prints HTTP status of the PostgREST items probe.
  curl -s -o /dev/null -w '%{http_code}' \
    -H "apikey: ${SUPABASE_ANON_KEY}" \
    -H "Origin: $1" \
    "${SUPABASE_URL}/rest/v1/items?select=id&limit=1"
}

# GWT-59.4: PostgREST readiness probe with the dashboard origin.
code="$(status_code "$DASHBOARD_URL")"
if [ "$code" = "200" ]; then
  pass "PostgREST items probe with dashboard origin -> 200"
else
  fail "PostgREST items probe with dashboard origin -> ${code}"
fi

# Negative CORS (slice 59 spec): an unknown origin must be rejected.
code="$(status_code "$ATTACKER_ORIGIN")"
if [ "$code" = "403" ]; then
  pass "negative CORS probe with attacker origin -> 403"
else
  fail "negative CORS probe with attacker origin -> ${code} (expected 403)"
fi

# Security headers on the dashboard (nginx.conf in the dashboard runnable).
headers="$(curl -s -D - -o /dev/null "$DASHBOARD_URL" || true)"
for name in Content-Security-Policy X-Frame-Options X-Content-Type-Options \
  Referrer-Policy Permissions-Policy Strict-Transport-Security; do
  if printf '%s\n' "$headers" | grep -qi "^${name}:"; then
    pass "header present: ${name}"
  else
    fail "header missing: ${name}"
  fi
done

if [ "$failures" -gt 0 ]; then
  printf '\n%d probe(s) failed. Not MVL-complete.\n' "$failures" >&2
  exit 1
fi
printf '\nAll automated probes passed. Browser DevTools check (GWT-59.4) still required.\n'
