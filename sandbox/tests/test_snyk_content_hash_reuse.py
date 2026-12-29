"""
Snyk Agent-Scan content-hash result reuse (slice 81).

Author: devin
Created: 2026-12-22
Scope: workdir_content_hash helper, run_snyk prior_result reuse path,
       scan_run_scanners.content_hash stamping, scan_app prior lookup +
       findings re-link, run_all_scanners threading — GWT-81.1..81.5
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
import scan_app
import scanners

# The stamped content_hash is "<item_type>:<sha256-of-workdir-bytes>" so the
# single-column lookup enforces both the hash and the item-type predicates.


def _write(workdir, rel, content):
    path = workdir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


# ---------------------------------------------------------------------------
# workdir_content_hash (pure helper)
# ---------------------------------------------------------------------------


def test_given_same_files_different_order_when_hashed_then_equal(tmp_path) -> None:
    """
    Scenario: Hash is order-independent — same content, same digest.
    Slice: slice-81 — workdir_content_hash determinism

    Given two workdirs with the same files created in different order,
    When workdir_content_hash runs on each,
    Then both digests are equal.
    """
    ### Given
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    _write(dir_a, "one.txt", b"first")
    _write(dir_a, "sub/two.txt", b"second")
    _write(dir_b, "sub/two.txt", b"second")
    _write(dir_b, "one.txt", b"first")

    ### When
    hash_a = scanners.workdir_content_hash(dir_a)
    hash_b = scanners.workdir_content_hash(dir_b)

    ### Then
    assert hash_a == hash_b


def test_given_git_dir_when_hashed_then_clone_metadata_ignored(tmp_path) -> None:
    """
    Scenario: .git/ contents never change the hash.
    Slice: slice-81 — workdir_content_hash .git exclusion

    Given two identical workdirs where only .git/ content differs,
    When workdir_content_hash runs on each,
    Then both digests are equal.
    """
    ### Given
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    _write(dir_a, "SKILL.md", b"skill")
    _write(dir_b, "SKILL.md", b"skill")
    _write(dir_a, ".git/HEAD", b"ref: refs/heads/main")
    _write(dir_b, ".git/HEAD", b"ref: refs/heads/other")

    ### When
    hash_a = scanners.workdir_content_hash(dir_a)
    hash_b = scanners.workdir_content_hash(dir_b)

    ### Then
    assert hash_a == hash_b


def test_given_dotgit_regular_file_when_hashed_then_included(tmp_path) -> None:
    """
    Scenario: A regular file named .git (e.g. a submodule pointer) is scanned
    content and must change the hash — only a .git *directory* is excluded.
    Slice: slice-81 — workdir_content_hash .git tightening

    Given two workdirs identical except for the bytes of a regular file
    named .git,
    When workdir_content_hash runs on each,
    Then the digests differ.
    """
    ### Given
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    _write(dir_a, "SKILL.md", b"skill")
    _write(dir_b, "SKILL.md", b"skill")
    _write(dir_a, ".git", b"gitdir: ../modules/a")
    _write(dir_b, ".git", b"gitdir: ../modules/b")

    ### When
    hash_a = scanners.workdir_content_hash(dir_a)
    hash_b = scanners.workdir_content_hash(dir_b)

    ### Then
    assert hash_a != hash_b


def test_given_item_type_and_workdir_when_keyed_then_prefixed_digest(tmp_path) -> None:
    """
    Scenario: snyk_content_hash_key is the single source for the stamped and
    looked-up hash format.
    Slice: slice-81 — SSOT stamp helper

    Given an item_type and a workdir,
    When snyk_content_hash_key runs,
    Then it returns '<item_type>:<workdir_content_hash(workdir)>'.
    """
    ### Given
    _write(tmp_path, "SKILL.md", b"content")

    ### When
    key = scanners.snyk_content_hash_key("skill", tmp_path)

    ### Then
    assert key == f"skill:{scanners.workdir_content_hash(tmp_path)}"


# ---------------------------------------------------------------------------
# GWT-81.1 — Same content within 7 days makes no Snyk call
# ---------------------------------------------------------------------------


def test_given_matching_prior_when_run_snyk_then_no_subprocess_and_reused() -> None:
    """
    Scenario: A fresh prior completed row is reused — zero Snyk calls.
    Slice: slice-81 — GWT-81.1 reuse path

    Given a completed Snyk row with the same content_hash completed 3 days ago,
    When run_snyk runs with that row injected as prior_result,
    Then no subprocess starts, the row is completed with the prior checks_run,
    and the detail starts with 'reused_from:<scan_run_id>'.
    """
    ### Given
    prior = {
        "scan_run_id": "run-old",
        "checks_run": 7,
        "content_hash": "skill:abc123",
        "status": "completed",
        "completed_at": (datetime.now(UTC) - timedelta(days=3)).isoformat(),
    }

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_run") as run_mock,
    ):
        findings, rows = scanners.run_snyk("/tmp/skill", "skill", prior_result=prior)

    ### Then
    run_mock.assert_not_called()
    assert findings == []
    assert rows[0]["status"] == "completed"
    assert rows[0]["checks_run"] == 7
    assert rows[0]["detail"].startswith("reused_from:run-old")


def test_given_prior_when_run_snyk_then_reused_row_is_not_a_reuse_candidate() -> None:
    """
    Scenario: The reused row's own detail starts 'reused_from:', so the prior
    lookup can never select it — no reuse chains.
    Slice: slice-81 — GWT-81.1/81.5 honesty marker

    Given run_snyk reuses a prior_result,
    When the returned row is inspected,
    Then its detail already starts with 'reused_from:' and it carries the
    prior content_hash.
    """
    ### Given
    prior = {"scan_run_id": "run-old", "checks_run": 3, "content_hash": "mcp_server:h"}

    ### When
    with patch.object(scanners, "_run") as run_mock:
        _findings, rows = scanners.run_snyk("/tmp/mcp", "mcp_server", prior_result=prior)

    ### Then
    run_mock.assert_not_called()
    assert rows[0]["detail"].startswith(scanners.SNYK_REUSED_DETAIL_PREFIX)
    assert rows[0]["content_hash"] == "mcp_server:h"


# ---------------------------------------------------------------------------
# GWT-81.2 — Changed content produces a different hash and runs Snyk
# ---------------------------------------------------------------------------


def test_given_changed_file_when_hashed_then_different_digest(tmp_path) -> None:
    """
    Scenario: Any file change produces a different content hash.
    Slice: slice-81 — GWT-81.2 hash sensitivity

    Given a workdir hashed before one file changed,
    When workdir_content_hash runs after the change,
    Then the digest differs.
    """
    ### Given
    _write(tmp_path, "SKILL.md", b"before")
    before = scanners.workdir_content_hash(tmp_path)
    _write(tmp_path, "SKILL.md", b"after")

    ### When
    after = scanners.workdir_content_hash(tmp_path)

    ### Then
    assert before != after


def test_given_no_prior_when_run_snyk_then_subprocess_runs_and_hash_stamped(tmp_path) -> None:
    """
    Scenario: Without a matching prior the Snyk CLI runs and the row is
    stamped with '<item_type>:<workdir hash>' for future reuse.
    Slice: slice-81 — GWT-81.2 fresh scan + stamping

    Given no prior_result,
    When run_snyk completes a real scan,
    Then _run is invoked once and the row's content_hash is
    '<item_type>:<workdir_content_hash(workdir)>'.
    """
    ### Given
    _write(tmp_path, "SKILL.md", b"skill content")
    payload = {"/tmp": {"error": None, "issues": [], "servers": []}}

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_which", side_effect=lambda b: b == "uvx"),
        patch.object(scanners, "_run", return_value=(0, json.dumps(payload), "")) as run_mock,
    ):
        findings, rows = scanners.run_snyk(tmp_path, "skill")

    ### Then
    run_mock.assert_called_once()
    assert rows[0]["status"] == "completed"
    expected = f"skill:{scanners.workdir_content_hash(tmp_path)}"
    assert rows[0]["content_hash"] == expected


def test_given_injected_key_when_run_snyk_then_no_recompute(tmp_path) -> None:
    """
    Scenario: A caller-supplied content_hash_key is stamped as-is — the workdir
    is never re-hashed (scan_app already computed it once for the lookup).
    Slice: slice-81 — injected key short-circuit

    Given workdir_content_hash would raise if called,
    When run_snyk completes a scan with content_hash_key injected,
    Then the row carries the injected key.
    """
    ### Given
    payload = {"/tmp": {"error": None, "issues": [], "servers": []}}

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(scanners, "_which", side_effect=lambda b: b == "uvx"),
        patch.object(scanners, "_run", return_value=(0, json.dumps(payload), "")),
        patch.object(
            scanners, "workdir_content_hash", side_effect=OSError("unreadable")
        ) as hash_mock,
    ):
        _findings, rows = scanners.run_snyk(tmp_path, "skill", content_hash_key="skill:K")

    ### Then
    hash_mock.assert_not_called()
    assert rows[0]["content_hash"] == "skill:K"


def test_given_valid_prior_when_run_snyk_package_then_normal_sca_scan(tmp_path) -> None:
    """
    Scenario: Package (SCA `snyk test`) targets never reuse — a different
    product and quota — and are never content-hashed.
    Slice: slice-81 — package exemption

    Given a valid completed prior_result,
    When run_snyk runs for a package target,
    Then the Snyk SCA CLI is invoked, no 'reused_from:' row is produced, and
    the workdir is not hashed.
    """
    ### Given
    prior = {"scan_run_id": "run-old", "checks_run": 7, "content_hash": "package:h"}

    ### When
    with (
        patch.dict("os.environ", {"SNYK_TOKEN": "t"}, clear=False),
        patch.object(
            scanners, "_snyk_detect_sca_ecosystems", return_value=(["requirements.txt"], [])
        ),
        patch.object(scanners, "_which", side_effect=lambda b: b == "snyk"),
        patch.object(scanners, "_run", return_value=(0, "{}", "")) as run_mock,
        patch.object(scanners, "workdir_content_hash") as hash_mock,
    ):
        _findings, rows = scanners.run_snyk(tmp_path, "package", prior_result=prior)

    ### Then
    run_mock.assert_called_once()
    hash_mock.assert_not_called()
    assert not rows[0].get("detail", "").startswith(scanners.SNYK_REUSED_DETAIL_PREFIX)


# ---------------------------------------------------------------------------
# GWT-81.3 — Unreachable and quota priors are never reused
# ---------------------------------------------------------------------------


class _FakePriorQuery:
    """Emulates the supabase-py filter chain for the reusable-prior lookup.

    Applies eq/gte/order/limit so tests exercise the real predicates
    (Snyk source, completed status, content_hash match, 7-day window);
    the 'reused_from:' exclusion is code-side in _snyk_reusable_prior.
    """

    def __init__(self, rows, count=None):
        self._rows = list(rows)
        self._count = count

    def eq(self, col, val):
        self._rows = [r for r in self._rows if r.get(col) == val]
        return self

    def gte(self, col, bound):
        self._rows = [r for r in self._rows if str(r.get(col) or "") >= bound]
        return self

    def order(self, col, desc=False):
        self._rows = sorted(self._rows, key=lambda r: str(r.get(col) or ""), reverse=desc)
        return self

    def limit(self, n):
        self._rows = self._rows[:n]
        return self

    def execute(self):
        total = len(self._rows) if self._count == "exact" else None
        return MagicMock(data=list(self._rows), count=total)


def _supabase_with_prior_rows(rows):
    """Supabase mock where scan_run_scanners selects see *rows*."""
    sb = MagicMock()

    def _table(name):
        table = MagicMock()
        table.select.side_effect = lambda *_a, **_k: _FakePriorQuery(rows)
        return table

    sb.table.side_effect = _table
    return sb


def _prior_row(scan_run_id, content_hash, completed_at, status="completed", detail="ok"):
    return {
        "scan_run_id": scan_run_id,
        "scanner_source": "Snyk",
        "status": status,
        "checks_run": 4,
        "detail": detail,
        "content_hash": content_hash,
        "completed_at": completed_at,
    }


def test_given_unreachable_prior_when_lookup_then_none() -> None:
    """
    Scenario: An unreachable prior with a matching hash is never reused.
    Slice: slice-81 — GWT-81.3 unreachable excluded

    Given a Snyk row with status 'unreachable' and the matching content_hash,
    When _snyk_reusable_prior runs,
    Then it returns None (Snyk runs normally).
    """
    ### Given
    row = _prior_row("r1", "skill:h", "2026-12-21T10:00:00+00:00", status="unreachable")
    sb = _supabase_with_prior_rows([row])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h", now=now)

    ### Then
    assert prior is None


def test_given_quota_prior_when_lookup_then_none() -> None:
    """
    Scenario: A quota-exhausted prior is never reused (it is unreachable).
    Slice: slice-81 — GWT-81.3 quota rows excluded

    Given a Snyk row whose detail starts 'snyk_quota_exhausted:' (unreachable),
    When _snyk_reusable_prior runs,
    Then it returns None.
    """
    ### Given
    row = _prior_row(
        "r1",
        "skill:h",
        "2026-12-21T10:00:00+00:00",
        status="unreachable",
        detail="snyk_quota_exhausted: Daily usage limit reached",
    )
    sb = _supabase_with_prior_rows([row])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h", now=now)

    ### Then
    assert prior is None


def test_given_prior_older_than_7_days_when_lookup_then_none() -> None:
    """
    Scenario: The reuse window is 7 days.
    Slice: slice-81 — GWT-81.3 staleness bound

    Given a completed Snyk row with matching hash completed 8 days ago,
    When _snyk_reusable_prior runs,
    Then it returns None.
    """
    ### Given
    row = _prior_row("r1", "skill:h", "2026-12-14T10:00:00+00:00")
    sb = _supabase_with_prior_rows([row])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h", now=now)

    ### Then
    assert prior is None


def test_given_null_hash_prior_when_lookup_then_none() -> None:
    """
    Scenario: Historical rows with NULL content_hash are never candidates.
    Slice: slice-81 — GWT-81.3 no backfill

    Given a completed Snyk row with content_hash NULL,
    When _snyk_reusable_prior runs for a real hash,
    Then it returns None.
    """
    ### Given
    row = _prior_row("r1", None, "2026-12-21T10:00:00+00:00")
    sb = _supabase_with_prior_rows([row])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h", now=now)

    ### Then
    assert prior is None


def test_given_supabase_error_when_lookup_then_fails_open() -> None:
    """
    Scenario: Lookup failure fails open — Snyk still runs.
    Slice: slice-81 — GWT-81.3 fail-open

    Given the prior query raises,
    When _snyk_reusable_prior runs,
    Then it returns None.
    """
    ### Given
    sb = MagicMock()
    sb.table.side_effect = RuntimeError("db down")

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h")

    ### Then
    assert prior is None


# ---------------------------------------------------------------------------
# GWT-81.4 — Other scanners keep running
# ---------------------------------------------------------------------------


def test_given_prior_result_when_run_all_scanners_skill_then_others_run() -> None:
    """
    Scenario: Snyk reuse does not affect the other scanner groups.
    Slice: slice-81 — GWT-81.4 other scanners unaffected

    Given a valid prior_result causing Snyk reuse,
    When run_all_scanners runs for a skill,
    Then Cisco and Tessl rows are produced as before.
    """
    ### Given
    cisco_rows = [{"scanner_source": "Cisco: static", "status": "completed", "checks_run": 1}]
    tessl_rows = [
        {"scanner_source": "Tessl: Review (Quality)", "status": "completed", "checks_run": 1}
    ]
    prior = {"scan_run_id": "run-old", "checks_run": 5, "content_hash": "skill:h"}

    ### When
    with (
        patch.object(scanners, "run_cisco_skill_scanner", return_value=([], cisco_rows)) as cisco,
        patch.object(scanners, "run_tessl", return_value=(77, tessl_rows)) as tessl,
        patch.object(scanners, "run_snyk", return_value=([], [])) as snyk,
        patch.object(scanners, "run_depshield", return_value=([], [])),
        patch.object(scanners, "run_cargo_audit", return_value=([], [])),
        patch.object(scanners, "run_ossprey", return_value=([], [])),
    ):
        result = scanners.run_all_scanners(
            "/w",
            "skill",
            "target",
            snyk_prior_result=prior,
            snyk_content_hash_key="skill:K",
        )

    ### Then
    cisco.assert_called_once()
    tessl.assert_called_once()
    assert snyk.call_args.kwargs.get("prior_result") == prior
    assert snyk.call_args.kwargs.get("content_hash_key") == "skill:K"
    sources = {row["scanner_source"] for row in result["scanner_rows"]}
    assert {"Cisco: static", "Tessl: Review (Quality)"} <= sources


# ---------------------------------------------------------------------------
# GWT-81.5 — Reused rows are not reuse candidates
# ---------------------------------------------------------------------------


def test_given_reused_and_original_rows_when_lookup_then_original_wins() -> None:
    """
    Scenario: A 'reused_from:' row is skipped in favour of the original scan.
    Slice: slice-81 — GWT-81.5 no reuse chains

    Given a newer 'reused_from:' row and an older real scan, both with the
    matching content_hash,
    When _snyk_reusable_prior runs,
    Then the original real scan's row is returned.
    """
    ### Given
    reused = _prior_row(
        "run-reused", "skill:h", "2026-12-21T10:00:00+00:00", detail="reused_from:run-real"
    )
    original = _prior_row("run-real", "skill:h", "2026-12-20T10:00:00+00:00")
    sb = _supabase_with_prior_rows([reused, original])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h", now=now)

    ### Then
    assert prior["scan_run_id"] == "run-real"


def test_given_only_reused_row_when_lookup_then_none() -> None:
    """
    Scenario: When only a reused row matches, there is no real scan to reuse.
    Slice: slice-81 — GWT-81.5 window counts from last real scan

    Given a single matching Snyk row whose detail starts 'reused_from:',
    When _snyk_reusable_prior runs,
    Then it returns None.
    """
    ### Given
    reused = _prior_row(
        "run-reused", "skill:h", "2026-12-21T10:00:00+00:00", detail="reused_from:run-real"
    )
    sb = _supabase_with_prior_rows([reused])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h", now=now)

    ### Then
    assert prior is None


# ---------------------------------------------------------------------------
# Wiring: _scan_item_inner looks up the prior, threads it, re-links findings
# ---------------------------------------------------------------------------


class _FakeTable:
    """Per-table select dispatcher for the _scan_item_inner wiring test."""

    def __init__(self, select_map):
        self._select_map = select_map
        self.inserted = []

    def select(self, cols, *_args, count=None, **_kwargs):
        rows = self._select_map.get(cols, [])
        return _FakePriorQuery(rows, count=count)

    def insert(self, row):
        self.inserted.append(row)
        chain = MagicMock()
        chain.execute.return_value = MagicMock(data=[row])
        return chain

    def update(self, *_args, **_kwargs):
        chain = MagicMock()
        chain.execute.return_value = MagicMock(data=[{"id": "x"}])
        for method in ("eq", "like", "gte", "limit"):
            getattr(chain, method).return_value = chain
        return chain


def _scan_clock(prior):
    """Keep the prior three days old regardless of when the test runs."""
    clock = MagicMock(wraps=datetime)
    clock.now.return_value = datetime.fromisoformat(prior["completed_at"]) + timedelta(days=3)
    return clock


@pytest.mark.parametrize(
    ("response", "quota_exhausted", "expected"),
    [
        pytest.param(MagicMock(data=[], count=0), False, "reuse", id="verified-empty"),
        pytest.param(RuntimeError("read failed"), False, "fresh", id="read-error"),
        pytest.param(RuntimeError("read failed"), True, "unreachable", id="read-error-quota"),
        pytest.param(MagicMock(data=None, count=0), False, "fresh", id="missing-data"),
        pytest.param(MagicMock(data=[], count=None), False, "fresh", id="missing-count"),
        pytest.param(MagicMock(data=[{"id": "f-1"}], count=2), False, "fresh", id="capped"),
    ],
)
def test_given_prior_when_reading_findings_then_snyk_requires_complete_evidence(
    response, quota_exhausted, expected
) -> None:
    """
    Scenario: Only a complete prior read can avoid the normal Snyk checks.
    Slice: slice-82 — issue #243

    Given a reusable scanner row and a fresh scan that would flag a red finding,
    When the prior findings query succeeds, fails or returns incomplete evidence,
    Then only verified empty evidence is reused, and the quota breaker still applies.
    """
    ### Given
    prior = _prior_row("run-old", "skill:H", datetime.now(UTC).isoformat())
    scanner_table = MagicMock(
        wraps=_FakeTable({"scan_run_id,checks_run,content_hash,completed_at,detail": [prior]})
    )
    findings = MagicMock()
    query = findings.select.return_value
    query.eq.return_value = query
    query.execute.side_effect = [response]
    runs = MagicMock()
    sb = MagicMock()
    tables = {"scan_run_scanners": scanner_table, "findings": findings, "scan_runs": runs}
    sb.table.side_effect = tables.__getitem__
    groups = [g for g in scanners.SCANNER_GROUPS if g["sources"] == scanners.SNYK_SOURCES]
    payload = {"skill": {"issues": [{"code": "E004", "message": "fresh finding"}]}}

    ### When
    with (
        patch.object(scan_app, "datetime", _scan_clock(prior)),
        patch.object(scan_app, "_acquire_target"),
        patch.object(scan_app, "snyk_content_hash_key", return_value="skill:H"),
        patch.object(scan_app, "_snyk_quota_exhausted_today", return_value=quota_exhausted),
        patch.object(scanners, "SCANNER_GROUPS", groups),
        patch.dict("os.environ", {"SNYK_TOKEN": "test"}),
        patch.object(scanners, "_which", return_value=True),
        patch.object(scanners, "_run", return_value=(0, json.dumps(payload), "")) as cli,
    ):
        scan_app._scan_item_inner(sb, "t", "skill", "run-new", "item-new", None)

    ### Then
    query.execute.assert_called_once()
    scanner_table.update.assert_called_once()
    row = scanner_table.update.call_args.args[0]
    assert row["content_hash"] == "skill:H"
    assert row["detail"].startswith("reused_from:run-old") == (expected == "reuse")
    if expected == "fresh":
        cli.assert_called_once()
        findings.insert.assert_called_once()
        finding = findings.insert.call_args.args[0]
        assert finding["message"] == "fresh finding"
        assert finding["severity"] == "red"
        assert finding["scan_run_id"] == "run-new"
    else:
        cli.assert_not_called()
        findings.insert.assert_not_called()
    if expected == "unreachable":
        assert row["status"] == "unreachable"
        assert row["detail"].startswith(scanners.SNYK_QUOTA_DETAIL_PREFIX)
        assert runs.update.call_args.args[0]["status"] == "partial-failed"
    else:
        assert row["status"] == "completed"
        assert row["checks_run"] == (4 if expected == "reuse" else 1)
        assert runs.update.call_args.args[0]["status"] == "complete"


def test_given_reusable_prior_when_scan_item_inner_then_prior_threaded_and_findings_relinked() -> (
    None
):
    """
    Scenario: _scan_item_inner finds the prior, passes it to run_all_scanners,
    and copies the prior run's Snyk findings onto the new run/item.
    Slice: slice-81 — wiring + GWT-81.1 findings carry-over

    Given a completed Snyk row 3 days old with matching content_hash and a
    Snyk finding on that prior run,
    When _scan_item_inner runs for a skill,
    Then run_all_scanners receives snyk_prior_result with that row and the
    prior finding is inserted with the new scan_run_id and item_id.
    """
    ### Given
    prior = _prior_row("run-old", "skill:H", "2026-12-19T10:00:00+00:00")
    prior_finding = {
        "id": "f-1",
        "scan_run_id": "run-old",
        "item_id": "item-old",
        "created_at": "2026-12-19T10:00:00+00:00",
        "severity": "red",
        "category": "prompt_injection",
        "message": "injection risk",
        "scanner_source": "Snyk",
    }
    scanner_rows_select = {
        "scan_run_id,checks_run,content_hash,completed_at,detail": [prior],
        "id": [],
    }
    sb = MagicMock()
    tables = {
        "scan_run_scanners": _FakeTable(scanner_rows_select),
        "findings": _FakeTable({"*": [prior_finding]}),
    }
    sb.table.side_effect = lambda name: tables.setdefault(name, _FakeTable({}))

    ### When
    with (
        patch.object(scan_app, "datetime", _scan_clock(prior)),
        patch.object(scan_app, "_acquire_target"),
        patch.object(scan_app, "snyk_content_hash_key", return_value="skill:H"),
        patch.object(
            scan_app,
            "run_all_scanners",
            return_value={
                "findings": [],
                "scanner_rows": [],
                "quality_score": None,
                "overall_status": "complete",
            },
        ) as run_all,
    ):
        scan_app._scan_item_inner(sb, "t", "skill", "run-new", "item-new", None)

    ### Then
    passed = run_all.call_args.kwargs["snyk_prior_result"]
    assert passed["scan_run_id"] == "run-old"
    assert run_all.call_args.kwargs["snyk_content_hash_key"] == "skill:H"
    copied = tables["findings"].inserted
    assert len(copied) == 1
    assert copied[0]["scan_run_id"] == "run-new"
    assert copied[0]["item_id"] == "item-new"
    assert "id" not in copied[0]


def test_given_no_prior_when_scan_item_inner_then_none_threaded() -> None:
    """
    Scenario: Without a matching prior, snyk_prior_result is None.
    Slice: slice-81 — wiring (no reuse candidate)

    Given no matching completed Snyk row,
    When _scan_item_inner runs,
    Then run_all_scanners is called with snyk_prior_result=None and no
    findings are copied.
    """
    ### Given
    sb = MagicMock()
    tables = {"scan_run_scanners": _FakeTable({}), "findings": _FakeTable({})}
    sb.table.side_effect = lambda name: tables.setdefault(name, _FakeTable({}))

    ### When
    with (
        patch.object(scan_app, "_acquire_target"),
        patch.object(scan_app, "snyk_content_hash_key", return_value="skill:H"),
        patch.object(
            scan_app,
            "run_all_scanners",
            return_value={
                "findings": [],
                "scanner_rows": [],
                "quality_score": None,
                "overall_status": "complete",
            },
        ) as run_all,
    ):
        scan_app._scan_item_inner(sb, "t", "skill", "run-new", "item-new", None)

    ### Then
    assert run_all.call_args.kwargs["snyk_prior_result"] is None
    assert run_all.call_args.kwargs["snyk_content_hash_key"] == "skill:H"
    assert tables["findings"].inserted == []


def test_given_many_reused_rows_when_lookup_then_real_row_still_found() -> None:
    """
    Scenario: The candidate fetch is deep enough that a real scan is found
    even behind a run of newer 'reused_from:' rows (limit > reuse chains).
    Slice: slice-81 — GWT-81.5 limit headroom

    Given seven 'reused_from:' rows newer than the original real scan, all
    with the matching content_hash,
    When _snyk_reusable_prior runs,
    Then the original real scan's row is still returned.
    """
    ### Given
    reused = [
        _prior_row(
            f"run-reused-{i}",
            "skill:h",
            f"2026-12-21T{i:02d}:00:00+00:00",
            detail="reused_from:run-real",
        )
        for i in range(7)
    ]
    original = _prior_row("run-real", "skill:h", "2026-12-20T10:00:00+00:00")
    sb = _supabase_with_prior_rows([*reused, original])
    now = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    ### When
    prior = scan_app._snyk_reusable_prior(sb, "skill:h", now=now)

    ### Then
    assert prior["scan_run_id"] == "run-real"


def test_given_hash_io_error_when_scan_item_inner_then_scan_proceeds_without_prior() -> None:
    """
    Scenario: Unreadable workdir content fails open — hashing never leaves a
    run non-terminal; Snyk runs normally with no prior and no stamp key.
    Slice: slice-81 — fail-open hashing

    Given snyk_content_hash_key raises OSError for the workdir,
    When _scan_item_inner runs,
    Then run_all_scanners is called with snyk_prior_result=None,
    snyk_content_hash_key=None, and the run completes.
    """
    ### Given
    sb = MagicMock()
    tables = {"scan_run_scanners": _FakeTable({}), "findings": _FakeTable({})}
    sb.table.side_effect = lambda name: tables.setdefault(name, _FakeTable({}))

    ### When
    with (
        patch.object(scan_app, "_acquire_target"),
        patch.object(scan_app, "snyk_content_hash_key", side_effect=OSError("unreadable")),
        patch.object(
            scan_app,
            "run_all_scanners",
            return_value={
                "findings": [],
                "scanner_rows": [],
                "quality_score": None,
                "overall_status": "complete",
            },
        ) as run_all,
    ):
        scan_app._scan_item_inner(sb, "t", "skill", "run-new", "item-new", None)

    ### Then
    assert run_all.call_args.kwargs["snyk_prior_result"] is None
    assert run_all.call_args.kwargs["snyk_content_hash_key"] is None
    assert tables["findings"].inserted == []


def test_given_run_all_scanners_error_when_scan_item_inner_then_no_findings_relinked() -> None:
    """
    Scenario: When the scan fails, no prior findings are re-linked onto the
    failed run.
    Slice: slice-81 — wiring (re-link only on success)

    Given a valid prior with a Snyk finding,
    When run_all_scanners raises during _scan_item_inner,
    Then the error propagates and no findings rows are inserted.
    """
    ### Given
    prior = _prior_row("run-old", "skill:H", "2026-12-19T10:00:00+00:00")
    prior_finding = {
        "id": "f-1",
        "scan_run_id": "run-old",
        "item_id": "item-old",
        "created_at": "2026-12-19T10:00:00+00:00",
        "severity": "red",
        "category": "prompt_injection",
        "message": "injection risk",
        "scanner_source": "Snyk",
    }
    scanner_rows_select = {
        "scan_run_id,checks_run,content_hash,completed_at,detail": [prior],
        "id": [],
    }
    sb = MagicMock()
    tables = {
        "scan_run_scanners": _FakeTable(scanner_rows_select),
        "findings": _FakeTable({"*": [prior_finding]}),
    }
    sb.table.side_effect = lambda name: tables.setdefault(name, _FakeTable({}))

    ### When / Then
    with (
        patch.object(scan_app, "datetime", _scan_clock(prior)),
        patch.object(scan_app, "_acquire_target"),
        patch.object(scan_app, "snyk_content_hash_key", return_value="skill:H"),
        patch.object(scan_app, "run_all_scanners", side_effect=RuntimeError("scanner boom")),
        pytest.raises(RuntimeError, match="scanner boom"),
    ):
        scan_app._scan_item_inner(sb, "t", "skill", "run-new", "item-new", None)

    assert tables["findings"].inserted == []
