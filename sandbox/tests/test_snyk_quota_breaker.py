"""
Snyk Agent-Scan daily-quota circuit breaker (slice 80).

Author: devin
Created: 2026-12-22
Scope: _snyk_error_is_quota detector, run_snyk quota trip + short-circuit,
       _snyk_quota_exhausted_today breaker-state query, run_all_scanners
       flag threading, package (SCA) exemption — GWT-80.1..80.5
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import scan_app
import scanners

_QUOTA_ERROR = {
    "message": "Daily usage limit reached for the public version of Agent-Scan",
    "exception": (
        "429, message='Too Many Requests', "
        "url='https://api.snyk.io/hidden/mcp-scan/cli/analysis-machine'"
    ),
    "is_failure": True,
    "category": "analysis_error",
}


# ---------------------------------------------------------------------------
# _snyk_error_is_quota (pure detector)
# ---------------------------------------------------------------------------


def test_given_429_daily_limit_error_when_checked_then_quota() -> None:
    """
    Scenario: A 429 + 'Daily usage limit' error is recognised as quota.
    Slice: slice-80 — _snyk_error_is_quota true case

    Given a Snyk error dict with exception containing 429 and message
    containing 'Daily usage limit',
    When _snyk_error_is_quota is called,
    Then it returns True.
    """
    ### Given
    err = dict(_QUOTA_ERROR)

    ### When
    is_quota = scanners._snyk_error_is_quota(err)

    ### Then
    assert is_quota is True


def test_given_429_without_daily_limit_message_when_checked_then_not_quota() -> None:
    """
    Scenario: A bare 429 without the daily-limit message is not quota.
    Slice: slice-80 — _snyk_error_is_quota false case

    Given a Snyk error dict whose exception says 429 but whose message
    is a generic rate-limit text,
    When _snyk_error_is_quota is called,
    Then it returns False.
    """
    ### Given
    err = {"message": "Too Many Requests", "exception": "429 rate limited"}

    ### When
    is_quota = scanners._snyk_error_is_quota(err)

    ### Then
    assert is_quota is False


def test_given_non_dict_error_when_checked_then_not_quota() -> None:
    """
    Scenario: Non-dict errors are never quota.
    Slice: slice-80 — _snyk_error_is_quota type guard

    Given a string error mentioning 429 and Daily usage limit,
    When _snyk_error_is_quota is called,
    Then it returns False.
    """
    ### Given
    err = "429 Daily usage limit reached"

    ### When
    is_quota = scanners._snyk_error_is_quota(err)

    ### Then
    assert is_quota is False


# ---------------------------------------------------------------------------
# GWT-80.1 — Quota 429 is named, not an outage
# ---------------------------------------------------------------------------


def test_given_quota_429_envelope_when_run_snyk_then_quota_detail() -> None:
    """
    Scenario: A quota 429 is recorded as snyk_quota_exhausted, not a generic outage.
    Slice: slice-80 — GWT-80.1 quota naming

    Given snyk-agent-scan returns a path error with exception 429 and message
    'Daily usage limit reached',
    When run_snyk maps the envelope,
    Then the Snyk row stays unreachable and detail starts 'snyk_quota_exhausted:'.
    """
    ### Given
    payload = {"/tmp/skill": {"error": dict(_QUOTA_ERROR), "issues": []}}

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_which", side_effect=lambda b: b == "uvx"),
        patch.object(scanners, "_run", return_value=(0, json.dumps(payload), "")),
    ):
        findings, rows = scanners.run_snyk("/tmp/skill", "skill")

    ### Then
    assert findings == []
    assert rows[0]["status"] == "unreachable"
    assert rows[0]["detail"].startswith("snyk_quota_exhausted:")


def test_given_auth_401_envelope_when_run_snyk_then_skipped_credential() -> None:
    """
    Scenario: Auth 401 still maps to skipped_missing_credential (unchanged).
    Slice: slice-80 — GWT-80.1 auth unchanged

    Given Snyk JSON with an Unauthorized 401 server error,
    When run_snyk maps the envelope,
    Then status is skipped_missing_credential and detail is not quota-prefixed.
    """
    ### Given
    payload = {
        "/tmp": {
            "error": None,
            "issues": [],
            "servers": [
                {
                    "name": "scan-target",
                    "error": {
                        "message": "Unauthorized. Please check your SNYK_TOKEN.",
                        "exception": "401, message='Unauthorized'",
                        "is_failure": True,
                    },
                }
            ],
        }
    }

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_which", side_effect=lambda b: b == "uvx"),
        patch.object(scanners, "_run", return_value=(1, json.dumps(payload), "")),
    ):
        findings, rows = scanners.run_snyk("/tmp", "skill")

    ### Then
    assert rows[0]["status"] == "skipped_missing_credential"
    assert not rows[0].get("detail", "").startswith("snyk_quota_exhausted:")


# ---------------------------------------------------------------------------
# GWT-80.2 — Tripped breaker makes no Snyk call
# ---------------------------------------------------------------------------


def test_given_quota_exhausted_when_run_snyk_skill_then_no_subprocess() -> None:
    """
    Scenario: Tripped breaker short-circuits a skill scan without a CLI call.
    Slice: slice-80 — GWT-80.2 skill short-circuit

    Given quota_exhausted=True,
    When run_snyk runs for a skill target,
    Then _run is never invoked and detail starts 'snyk_quota_exhausted:'.
    """
    ### Given
    quota_exhausted = True

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_run") as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp/skill", "skill", quota_exhausted=quota_exhausted)

    ### Then
    run_mock.assert_not_called()
    assert findings == []
    assert rows[0]["status"] == "unreachable"
    assert rows[0]["detail"].startswith("snyk_quota_exhausted:")


def test_given_quota_exhausted_when_run_snyk_mcp_then_no_subprocess() -> None:
    """
    Scenario: Tripped breaker short-circuits an MCP scan without a CLI call.
    Slice: slice-80 — GWT-80.2 mcp_server short-circuit

    Given quota_exhausted=True,
    When run_snyk runs for an mcp_server target,
    Then _run is never invoked and detail starts 'snyk_quota_exhausted:'.
    """
    ### Given
    quota_exhausted = True

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_run") as run_mock,
    ):
        findings, rows = scanners.run_snyk(
            "/tmp/mcp", "mcp_server", quota_exhausted=quota_exhausted
        )

    ### Then
    run_mock.assert_not_called()
    assert rows[0]["status"] == "unreachable"
    assert rows[0]["detail"].startswith("snyk_quota_exhausted:")


# ---------------------------------------------------------------------------
# GWT-80.3 — Breaker state comes from today's rows only
# ---------------------------------------------------------------------------


class _FakeScannerRowsQuery:
    """Emulates the supabase-py filter chain for the quota lookup.

    Holds candidate ``scan_run_scanners`` rows and applies eq/like/gte/limit
    so tests exercise the real predicates (today-00:00-UTC bound, detail
    prefix, source/status filters) instead of a canned response.
    """

    def __init__(self, rows):
        self._rows = list(rows)

    def eq(self, col, val):
        self._rows = [r for r in self._rows if r.get(col) == val]
        return self

    def like(self, col, pattern):
        prefix = pattern.rstrip("%")
        self._rows = [r for r in self._rows if str(r.get(col) or "").startswith(prefix)]
        return self

    def gte(self, col, bound):
        # ISO strings of the same UTC format compare correctly.
        self._rows = [r for r in self._rows if str(r.get(col) or "") >= bound]
        return self

    def limit(self, _n):
        return self

    def execute(self):
        return MagicMock(data=list(self._rows))


def _supabase_with_scanner_rows(rows):
    """Supabase mock whose every select() opens a fresh filtered query."""
    sb = MagicMock()
    sb.table.return_value.select.side_effect = lambda *_args, **_kwargs: _FakeScannerRowsQuery(rows)
    return sb


def _quota_row(completed_at):
    return {
        "id": "row-1",
        "scanner_source": "Snyk",
        "status": "unreachable",
        "detail": "snyk_quota_exhausted: Daily usage limit reached",
        "completed_at": completed_at,
    }


def test_given_quota_row_today_when_checked_then_true() -> None:
    """
    Scenario: A quota row completed today trips the breaker.
    Slice: slice-80 — GWT-80.3 breaker set

    Given a Snyk quota row completed at 00:00:01 UTC today,
    When _snyk_quota_exhausted_today runs with now=15:30 UTC the same day,
    Then it returns True.
    """
    ### Given
    sb = _supabase_with_scanner_rows([_quota_row("2026-12-22T00:00:01+00:00")])
    now = datetime(2026, 12, 22, 15, 30, tzinfo=UTC)

    ### When
    tripped = scan_app._snyk_quota_exhausted_today(sb, now=now)

    ### Then
    assert tripped is True


def test_given_quota_row_at_midnight_boundary_when_checked_then_true() -> None:
    """
    Scenario: The 00:00 UTC day bound is inclusive.
    Slice: slice-80 — GWT-80.3 boundary inclusive

    Given a Snyk quota row completed exactly at today 00:00:00 UTC,
    When _snyk_quota_exhausted_today runs,
    Then it returns True.
    """
    ### Given
    sb = _supabase_with_scanner_rows([_quota_row("2026-12-22T00:00:00+00:00")])
    now = datetime(2026, 12, 22, 15, 30, tzinfo=UTC)

    ### When
    tripped = scan_app._snyk_quota_exhausted_today(sb, now=now)

    ### Then
    assert tripped is True


def test_given_quota_row_yesterday_when_checked_then_false() -> None:
    """
    Scenario: Yesterday's quota row does not trip today's breaker.
    Slice: slice-80 — GWT-80.3 breaker clear (yesterday's row excluded)

    Given a Snyk quota row completed yesterday at 23:00 UTC,
    When _snyk_quota_exhausted_today runs with now=today,
    Then it returns False.
    """
    ### Given
    sb = _supabase_with_scanner_rows([_quota_row("2026-12-21T23:00:00+00:00")])
    now = datetime(2026, 12, 22, 8, 0, tzinfo=UTC)

    ### When
    tripped = scan_app._snyk_quota_exhausted_today(sb, now=now)

    ### Then
    assert tripped is False


def test_given_quota_row_two_days_old_when_checked_then_false() -> None:
    """
    Scenario: A two-day-old quota row is outside today's window.
    Slice: slice-80 — GWT-80.3 day-window bound

    Given a Snyk quota row completed on day D,
    When _snyk_quota_exhausted_today runs with now=D+2,
    Then it returns False.
    """
    ### Given
    sb = _supabase_with_scanner_rows([_quota_row("2026-12-20T10:00:00+00:00")])
    now = datetime(2026, 12, 22, 8, 0, tzinfo=UTC)

    ### When
    tripped = scan_app._snyk_quota_exhausted_today(sb, now=now)

    ### Then
    assert tripped is False


def test_given_no_quota_row_today_when_checked_then_false() -> None:
    """
    Scenario: No quota row since 00:00 UTC leaves the breaker open.
    Slice: slice-80 — GWT-80.3 breaker clear (empty result)

    Given scan_run_scanners returns no rows for today's window,
    When _snyk_quota_exhausted_today runs,
    Then it returns False.
    """
    ### Given
    sb = _supabase_with_scanner_rows([])

    ### When
    tripped = scan_app._snyk_quota_exhausted_today(sb)

    ### Then
    assert tripped is False


def test_given_supabase_error_when_checked_then_fails_open() -> None:
    """
    Scenario: Breaker check failure fails open (Snyk still runs).
    Slice: slice-80 — GWT-80.3 fail-open

    Given the quota query raises,
    When _snyk_quota_exhausted_today runs,
    Then it returns False and prints a warning.
    """
    ### Given
    sb = MagicMock()
    sb.table.side_effect = RuntimeError("db down")

    ### When
    tripped = scan_app._snyk_quota_exhausted_today(sb)

    ### Then
    assert tripped is False


def test_given_quota_row_previous_day_when_next_utc_day_then_snyk_runs() -> None:
    """
    Scenario: Next UTC day, Snyk runs normally again.
    Slice: slice-80 — GWT-80.3 reset

    Given a quota row timestamped on day D and now = D+1,
    When run_snyk runs with the computed quota_exhausted value,
    Then the CLI is invoked once and the row is not quota-prefixed.
    """
    ### Given
    sb = _supabase_with_scanner_rows([_quota_row("2026-12-21T14:00:00+00:00")])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)
    quota_exhausted = scan_app._snyk_quota_exhausted_today(sb, now=now)
    payload = {"/tmp": {"error": None, "issues": [], "servers": []}}

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_which", return_value=True),
        patch.object(scanners, "_run", return_value=(0, json.dumps(payload), "")) as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp", "skill", quota_exhausted=quota_exhausted)

    ### Then
    assert quota_exhausted is False
    run_mock.assert_called_once()
    assert not rows[0].get("detail", "").startswith("snyk_quota_exhausted:")


# ---------------------------------------------------------------------------
# Wiring: _scan_item_inner threads the breaker flag into run_all_scanners
# ---------------------------------------------------------------------------


def _scan_item_supabase(quota_rows):
    """Supabase mock for _scan_item_inner: quota query sees *quota_rows*.

    The Tessl prior-row lookups select columns other than "id" and get an
    empty chain; the quota lookup selects "id" and gets the filtered rows.
    """
    sb = MagicMock()
    table = sb.table.return_value

    def _select(cols, *_args, **_kwargs):
        if cols == "id":
            return _FakeScannerRowsQuery(quota_rows)
        chain = MagicMock()
        chain.execute.return_value = MagicMock(data=[])
        for method in ("eq", "like", "gte", "limit"):
            getattr(chain, method).return_value = chain
        return chain

    table.select.side_effect = _select
    return sb


def _run_scanners_ok(**_kwargs):
    return {
        "findings": [],
        "scanner_rows": [],
        "quality_score": None,
        "overall_status": "complete",
    }


def test_given_quota_row_today_when_scan_item_inner_then_breaker_passed() -> None:
    """
    Scenario: _scan_item_inner wires a tripped breaker into run_all_scanners.
    Slice: slice-80 — wiring (quota row present)

    Given a Snyk quota row completed today in scan_run_scanners,
    When _scan_item_inner runs,
    Then run_all_scanners is called with snyk_quota_exhausted=True.
    """
    ### Given
    today_ts = datetime.now(UTC).strftime("%Y-%m-%dT01:00:00+00:00")
    sb = _scan_item_supabase([_quota_row(today_ts)])

    ### When
    with (
        patch.object(scan_app, "_acquire_target"),
        patch.object(scan_app, "run_all_scanners", side_effect=_run_scanners_ok) as run_all,
    ):
        scan_app._scan_item_inner(sb, "t", "skill", "run-1", "item-1", None)

    ### Then
    assert run_all.call_args.kwargs["snyk_quota_exhausted"] is True


def test_given_no_quota_row_when_scan_item_inner_then_breaker_clear() -> None:
    """
    Scenario: _scan_item_inner wires an open breaker into run_all_scanners.
    Slice: slice-80 — wiring (no quota row)

    Given no Snyk quota row since today 00:00 UTC,
    When _scan_item_inner runs,
    Then run_all_scanners is called with snyk_quota_exhausted=False.
    """
    ### Given
    sb = _scan_item_supabase([])

    ### When
    with (
        patch.object(scan_app, "_acquire_target"),
        patch.object(scan_app, "run_all_scanners", side_effect=_run_scanners_ok) as run_all,
    ):
        scan_app._scan_item_inner(sb, "t", "skill", "run-1", "item-1", None)

    ### Then
    assert run_all.call_args.kwargs["snyk_quota_exhausted"] is False


# ---------------------------------------------------------------------------
# GWT-80.4 — Other scanners keep running
# ---------------------------------------------------------------------------


def test_given_quota_exhausted_when_run_all_scanners_skill_then_others_run() -> None:
    """
    Scenario: Tripped breaker stops only Snyk; Cisco and Tessl still run.
    Slice: slice-80 — GWT-80.4 other scanners unaffected

    Given snyk_quota_exhausted=True and a skill item,
    When run_all_scanners runs,
    Then Cisco Skill Scanner and Tessl rows are produced.
    """
    ### Given
    cisco_rows = [{"scanner_source": "Cisco: static", "status": "completed", "checks_run": 1}]
    tessl_rows = [
        {"scanner_source": "Tessl: Review (Quality)", "status": "completed", "checks_run": 1}
    ]

    ### When
    with (
        patch.object(scanners, "run_cisco_skill_scanner", return_value=([], cisco_rows)) as cisco,
        patch.object(scanners, "run_tessl", return_value=(77, tessl_rows)) as tessl,
        patch.object(scanners, "run_snyk", return_value=([], [])),
        patch.object(scanners, "run_depshield", return_value=([], [])),
        patch.object(scanners, "run_cargo_audit", return_value=([], [])),
        patch.object(scanners, "run_ossprey", return_value=([], [])),
    ):
        result = scanners.run_all_scanners("/w", "skill", "target", snyk_quota_exhausted=True)

    ### Then
    cisco.assert_called_once()
    tessl.assert_called_once()
    sources = {row["scanner_source"] for row in result["scanner_rows"]}
    assert {"Cisco: static", "Tessl: Review (Quality)"} <= sources


def test_given_quota_exhausted_when_run_all_scanners_then_snyk_gets_flag() -> None:
    """
    Scenario: run_all_scanners passes the breaker flag to the Snyk group.
    Slice: slice-80 — GWT-80.4 flag threading (collaboration)

    Given snyk_quota_exhausted=True and a skill item,
    When run_all_scanners runs,
    Then run_snyk is invoked with quota_exhausted=True.
    """
    ### Given
    quota_exhausted = True

    ### When
    with (
        patch.object(scanners, "run_cisco_skill_scanner", return_value=([], [])),
        patch.object(scanners, "run_tessl", return_value=(None, [])),
        patch.object(scanners, "run_snyk", return_value=([], [])) as snyk,
        patch.object(scanners, "run_depshield", return_value=([], [])),
        patch.object(scanners, "run_cargo_audit", return_value=([], [])),
        patch.object(scanners, "run_ossprey", return_value=([], [])),
    ):
        scanners.run_all_scanners("/w", "skill", "target", snyk_quota_exhausted=quota_exhausted)

    ### Then
    snyk.assert_called_once()
    assert snyk.call_args.kwargs.get("quota_exhausted") is True


# ---------------------------------------------------------------------------
# GWT-80.5 — Package (SCA) targets are not tripped
# ---------------------------------------------------------------------------


def test_given_quota_exhausted_when_run_snyk_package_then_sca_still_runs() -> None:
    """
    Scenario: Package targets ignore the breaker — `snyk test` still runs.
    Slice: slice-80 — GWT-80.5 package exemption

    Given quota_exhausted=True and a package target,
    When run_snyk runs,
    Then the Snyk SCA CLI is invoked and the row is not 'snyk_quota_exhausted:'.
    """
    ### Given
    quota_exhausted = True

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(
            scanners, "_snyk_detect_sca_ecosystems", return_value=(["requirements.txt"], [])
        ),
        patch.object(scanners, "_which", side_effect=lambda b: b == "snyk"),
        patch.object(scanners, "_run", return_value=(0, "{}", "")) as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp/pkg", "package", quota_exhausted=quota_exhausted)

    ### Then
    run_mock.assert_called_once()
    assert not rows[0].get("detail", "").startswith("snyk_quota_exhausted:")


# ---------------------------------------------------------------------------
# Mixed errors and credential precedence
# ---------------------------------------------------------------------------


def test_given_quota_and_auth_errors_when_run_snyk_then_generic_unreachable() -> None:
    """
    Scenario: Mixed quota + auth errors are not named as quota.
    Slice: slice-80 — mixed error envelope

    Given one path error is quota 429 and another is auth 401,
    When run_snyk maps the envelope,
    Then the row is generic unreachable with the joined vendor detail —
    the quota prefix is only used when every error is quota.
    """
    ### Given
    auth_error = {
        "message": "Unauthorized. Please check your SNYK_TOKEN.",
        "exception": "401, message='Unauthorized'",
        "is_failure": True,
    }
    payload = {
        "/a": {"error": dict(_QUOTA_ERROR), "issues": []},
        "/b": {"error": auth_error, "issues": []},
    }

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_which", side_effect=lambda b: b == "uvx"),
        patch.object(scanners, "_run", return_value=(0, json.dumps(payload), "")),
    ):
        findings, rows = scanners.run_snyk("/tmp", "skill")

    ### Then
    assert findings == []
    assert rows[0]["status"] == "unreachable"
    assert not rows[0]["detail"].startswith("snyk_quota_exhausted:")


def test_given_quota_error_and_findings_when_run_snyk_then_generic_unreachable() -> None:
    """
    Scenario: A quota error alongside real findings is not named as quota.
    Slice: slice-80 — quota error with findings

    Given a path result carrying both a quota 429 error and a real finding,
    When run_snyk maps the envelope,
    Then findings are returned and the row is generic unreachable —
    the quota prefix is suppressed when findings exist.
    """
    ### Given
    payload = {
        "/tmp": {
            "error": dict(_QUOTA_ERROR),
            "issues": [{"code": "E004", "message": "prompt inject"}],
        }
    }

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_which", side_effect=lambda b: b == "uvx"),
        patch.object(scanners, "_run", return_value=(0, json.dumps(payload), "")),
    ):
        findings, rows = scanners.run_snyk("/tmp", "skill")

    ### Then
    assert findings != []
    assert rows[0]["status"] == "unreachable"
    assert not rows[0]["detail"].startswith("snyk_quota_exhausted:")


def test_given_no_token_and_quota_exhausted_when_run_snyk_then_skipped() -> None:
    """
    Scenario: Missing credential takes precedence over the breaker.
    Slice: slice-80 — credential check first

    Given SNYK_TOKEN is unset and quota_exhausted=True,
    When run_snyk runs for a skill target,
    Then the row is skipped_missing_credential and _run is not called.
    """
    ### Given
    quota_exhausted = True

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": ""}, clear=False),
        patch.object(scanners, "_run") as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp", "skill", quota_exhausted=quota_exhausted)

    ### Then
    run_mock.assert_not_called()
    assert findings == []
    assert rows[0]["status"] == "skipped_missing_credential"
