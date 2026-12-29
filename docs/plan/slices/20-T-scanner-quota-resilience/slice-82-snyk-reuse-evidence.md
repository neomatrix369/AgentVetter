# Slice 82 — Require complete findings for Snyk reuse

Wave 20-T · Must · Depends on slice 81 · [Issue #243](https://github.com/neomatrix369/AgentVetter/issues/243)

Branch `fix/243-snyk-reuse-evidence` · Locally verified · CI pending

## Acceptance criteria

Only reuse a completed Snyk Agent-Scan result after successfully reading all its
findings. Keep the seven-day window, content identity, quota checks and package
scan behaviour from slice 81. Follow [ADR-0009](../../../adr/0009-fail-closed-incomplete-evidence.md)
when evidence is unavailable.

## Observed behaviour

| Prior findings read | Before | After |
|---|---|---|
| Complete, with findings | Reuse and copy findings | Reuse and copy findings |
| Complete, zero findings | Reuse without a Snyk call | Reuse without a Snyk call |
| Read error or incomplete response | Can reuse missing evidence | Discard the prior and run normal Snyk checks |
| Read error with quota exhausted | Can report completed reuse | Report quota unavailability |

## Verification

Run from the repository root with Python 3.12 and the development dependencies
installed. The focused tests use mocked Supabase responses and scanner processes.
The first run uses the same tests against the original code in a temporary
directory. It leaves the working tree untouched.

```bash
baseline=$(mktemp -d)
git archive a65492b sandbox pyproject.toml | tar -x -C "$baseline"
test_file=sandbox/tests/test_snyk_content_hash_reuse.py
cp "$test_file" "$baseline/$test_file"
cases='requires_complete_evidence or prior_threaded_and_findings_relinked'
(cd "$baseline" && python -m pytest "$test_file" -v -k "$cases" -o addopts=)
python -m pytest "$test_file" -v -k "$cases" -o addopts=
python -m pytest sandbox/tests/ -q --tb=short --cov=sandbox --cov-report=term-missing --cov-fail-under=95 -o addopts=
```

## Local results

| Cases | Original `a65492b` | Patched |
|---|---|---|
| Verified empty result and prior finding copied to the new scan | 2 passed | 2 passed |
| Read error, read error with exhausted quota, missing data, missing count, capped response | 5 failed | 5 passed |

All 51 Snyk reuse and quota tests passed. The Ubuntu sandbox run passed 556
tests with 95.78% coverage. The three optional browser checks skipped there
passed separately in Chromium against the local dashboard.

On Windows, six Bash checks failed because the sandbox denied access to WSL
and two DepShield tests expected POSIX path separators. All eight failures
also reproduced on the original code and passed on Ubuntu.
