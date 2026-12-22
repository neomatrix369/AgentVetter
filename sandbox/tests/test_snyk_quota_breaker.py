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
    ### Given / When / Then
    assert scanners._snyk_error_is_quota(dict(_QUOTA_ERROR)) is True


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

    ### When / Then
    assert scanners._snyk_error_is_quota(err) is False


def test_given_non_dict_error_when_checked_then_not_quota() -> None:
    """
    Scenario: Non-dict errors are never quota.
    Slice: slice-80 — _snyk_error_is_quota type guard

    Given a string error mentioning 429 and Daily usage limit,
    When _snyk_error_is_quota is called,
    Then it returns False.
    """
    ### Given / When / Then
    assert scanners._snyk_error_is_quota("429 Daily usage limit reached") is False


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
    ### Given / When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_run") as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp/skill", "skill", quota_exhausted=True)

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
    ### Given / When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_run") as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp/mcp", "mcp_server", quota_exhausted=True)

    ### Then
    run_mock.assert_not_called()
    assert rows[0]["status"] == "unreachable"
    assert rows[0]["detail"].startswith("snyk_quota_exhausted:")


# ---------------------------------------------------------------------------
# GWT-80.3 — Breaker state comes from today's rows only
# ---------------------------------------------------------------------------


def _quota_chain(data):
    """Mock supabase chain for the scan_run_scanners quota query."""
    chain = MagicMock()
    chain.execute.return_value = MagicMock(data=data)
    sb = MagicMock()
    table = sb.table.return_value
    table.select.return_value = chain
    chain.eq.return_value = chain
    chain.like.return_value = chain
    chain.gte.return_value = chain
    chain.limit.return_value = chain
    return sb, chain


def test_given_quota_row_today_when_checked_then_true() -> None:
    """
    Scenario: A quota row completed today trips the breaker.
    Slice: slice-80 — GWT-80.3 breaker set

    Given scan_run_scanners returns one Snyk quota row for today,
    When _snyk_quota_exhausted_today runs,
    Then it returns True and the query gte-filters completed_at at
    today's 00:00 UTC.
    """
    ### Given
    sb, chain = _quota_chain(data=[{"id": "row-1"}])
    now = datetime(2026, 12, 22, 15, 30, tzinfo=UTC)

    ### When
    tripped = scan_app._snyk_quota_exhausted_today(sb, now=now)

    ### Then
    assert tripped is True
    sb.table.assert_called_with("scan_run_scanners")
    chain.like.assert_called_once_with("detail", "snyk_quota_exhausted:%")
    chain.gte.assert_called_once_with("completed_at", "2026-12-22T00:00:00+00:00")


def test_given_no_quota_row_today_when_checked_then_false() -> None:
    """
    Scenario: No quota row since 00:00 UTC leaves the breaker open.
    Slice: slice-80 — GWT-80.3 breaker clear (yesterday's row excluded)

    Given scan_run_scanners returns no rows for today's window
    (yesterday's quota row is filtered out by the gte bound),
    When _snyk_quota_exhausted_today runs,
    Then it returns False.
    """
    ### Given
    sb, _chain = _quota_chain(data=[])

    ### When / Then
    assert scan_app._snyk_quota_exhausted_today(sb) is False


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

    ### When / Then
    assert scan_app._snyk_quota_exhausted_today(sb) is False


# ---------------------------------------------------------------------------
# GWT-80.4 — Other scanners keep running
# ---------------------------------------------------------------------------


def test_given_quota_exhausted_when_run_all_scanners_skill_then_others_run() -> None:
    """
    Scenario: Tripped breaker stops only Snyk; Cisco and Tessl still run.
    Slice: slice-80 — GWT-80.4 other scanners unaffected

    Given snyk_quota_exhausted=True and a skill item,
    When run_all_scanners runs,
    Then Cisco Skill Scanner and Tessl rows are produced, and run_snyk
    receives quota_exhausted=True.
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
        patch.object(scanners, "run_snyk", return_value=([], [])) as snyk,
        patch.object(scanners, "run_depshield", return_value=([], [])),
        patch.object(scanners, "run_cargo_audit", return_value=([], [])),
        patch.object(scanners, "run_ossprey", return_value=([], [])),
    ):
        result = scanners.run_all_scanners("/w", "skill", "target", snyk_quota_exhausted=True)

    ### Then
    cisco.assert_called_once()
    tessl.assert_called_once()
    snyk.assert_called_once()
    assert snyk.call_args.kwargs.get("quota_exhausted") is True
    sources = {row["scanner_source"] for row in result["scanner_rows"]}
    assert {"Cisco: static", "Tessl: Review (Quality)"} <= sources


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
    ### Given / When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(
            scanners, "_snyk_detect_sca_ecosystems", return_value=(["requirements.txt"], [])
        ),
        patch.object(scanners, "_which", side_effect=lambda b: b == "snyk"),
        patch.object(scanners, "_run", return_value=(0, "{}", "")) as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp/pkg", "package", quota_exhausted=True)

    ### Then
    run_mock.assert_called_once()
    assert not rows[0].get("detail", "").startswith("snyk_quota_exhausted:")
