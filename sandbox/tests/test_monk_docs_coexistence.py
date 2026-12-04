"""
Author: Mani Sarkar / Claude Sonnet 4.6
Created: 2026-12-04
Scope: GWT-61.1–61.4 contract checks for Monk Docs Coexistence (Slice 61).
       Docs-only: honesty assertions + file-presence and link checks.
       No Monk runtime is invoked — all checks are static file reads.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent

QUICKSTART = REPO_ROOT / "QUICKSTART.md"
MONK_CHOICES = REPO_ROOT / "docs" / "explanation" / "monk-deployment-choices.md"
MONK_DEPLOY = REPO_ROOT / "docs" / "user-guide" / "monk-deploy.md"
MONK_OPS = REPO_ROOT / "docs" / "reference" / "monk-operations.md"
DOCS_README = REPO_ROOT / "docs" / "README.md"
STATUS_DOC = REPO_ROOT / "docs" / "STATUS.md"


# ---------------------------------------------------------------------------
# GWT-61.1 — Workstation path remains primary until VERIFIED
# ---------------------------------------------------------------------------


class TestGWT611WorkstationPrimaryPath:
    """GWT-61.1 — Workstation path remains primary until Monk is VERIFIED."""

    def test_given_quickstart_when_opened_then_workstation_path_precedes_cloud_deploy(
        self,
    ) -> None:
        """
        Scenario: QUICKSTART retains workstation live as primary path.
        Slice: GWT-61.1 — unbounded-preservation

        Given a new operator opens QUICKSTART,
        When they look for how to run Live,
        Then the workstation .env + CLI path is still the documented default
        And Monk / cloud deploy appears after, not before it.
        """
        ### Given / When
        text = QUICKSTART.read_text()

        ### Then
        demo_pos = text.find("Try the demo")
        cloud_pos = text.find("Deploy (Cloud)")
        assert demo_pos >= 0, "QUICKSTART must still have 'Try the demo' section"
        assert cloud_pos >= 0, "QUICKSTART must have 'Deploy (Cloud)' section"
        assert demo_pos < cloud_pos, (
            "Workstation 'Try the demo' path must appear before 'Deploy (Cloud)'"
        )

    def test_given_quickstart_when_live_section_read_then_workstation_commands_present(
        self,
    ) -> None:
        """
        Scenario: Live (Advanced) section uses workstation bootstrap commands.
        Slice: GWT-61.1

        Given QUICKSTART,
        When Live (Advanced) section is read,
        Then it still references cp .env.example and agentvetter setup.
        """
        ### Given / When
        text = QUICKSTART.read_text()

        ### Then
        assert "cp .env.example .env" in text, (
            "QUICKSTART must still contain workstation bootstrap command"
        )
        assert "agentvetter setup" in text, "QUICKSTART must still reference agentvetter setup"


# ---------------------------------------------------------------------------
# GWT-61.2 — Monk operator path points at real Monk UX
# ---------------------------------------------------------------------------


class TestGWT612MonkOperatorPath:
    """GWT-61.2 — Monk operator path is aligned with real Monk UX."""

    def test_given_monk_deploy_doc_exists_then_it_references_local_dashboard(self) -> None:
        """
        Scenario: monk-deploy.md warns about Monk local dashboard for secrets.
        Slice: GWT-61.2 — bounded-change

        Given the monk-deploy how-to,
        When an operator follows "deploy with Monk",
        Then they see that secrets go into the Monk local dashboard, not git or chat.
        """
        ### Given
        assert MONK_DEPLOY.exists(), "docs/user-guide/monk-deploy.md must exist"

        ### When
        text = MONK_DEPLOY.read_text()

        ### Then
        has_dashboard_ref = "127.0.0.1:7419" in text or "local dashboard" in text.lower()
        assert has_dashboard_ref, (
            "monk-deploy.md must reference the Monk local dashboard (127.0.0.1:7419)"
        )

    def test_given_monk_deploy_doc_when_read_then_option_a_and_b_paths_present(self) -> None:
        """
        Scenario: monk-deploy.md contains both Cloudflare (A) and Hetzner/Monk (B) paths.
        Slice: GWT-61.2

        Given the how-to doc,
        When opened,
        Then it describes Option A (Cloudflare Pages) and Option B (Hetzner via Monk).
        """
        ### Given
        assert MONK_DEPLOY.exists(), "docs/user-guide/monk-deploy.md must exist"

        ### When
        text = MONK_DEPLOY.read_text()

        ### Then
        assert "Option A" in text, "monk-deploy.md must describe Option A (Cloudflare Pages)"
        assert "Option B" in text, "monk-deploy.md must describe Option B (Hetzner via Monk)"

    def test_given_monk_choices_doc_exists_then_it_has_comparison_table(self) -> None:
        """
        Scenario: monk-deployment-choices.md exists and has an Option A vs B table.
        Slice: GWT-61.2

        Given the explanation doc,
        When opened,
        Then it describes both cloud deploy options.
        """
        ### Given / When
        assert MONK_CHOICES.exists(), "docs/explanation/monk-deployment-choices.md must exist"
        text = MONK_CHOICES.read_text()

        ### Then
        assert "Option A" in text, "monk-deployment-choices.md must describe Option A"
        assert "Option B" in text, "monk-deployment-choices.md must describe Option B"


# ---------------------------------------------------------------------------
# GWT-61.3 — Evidence-state labels are visible
# ---------------------------------------------------------------------------


class TestGWT613EvidenceStateLabels:
    """GWT-61.3 — Capability claims carry correct evidence-state labels."""

    def test_given_monk_docs_when_scanned_then_no_bare_immediately_deployable_claim(
        self,
    ) -> None:
        """
        Scenario: Honesty grep — "immediately deployable via Monk" only beside VERIFIED.
        Slice: GWT-61.3 — unbounded-preservation

        Given all monk docs,
        When scanned for the banned phrase,
        Then "immediately deployable via Monk" is absent
        Or appears only adjacent to a VERIFIED evidence label.
        """
        ### Given
        docs = [d for d in [MONK_CHOICES, MONK_DEPLOY, MONK_OPS] if d.exists()]

        ### When / Then
        for doc in docs:
            text = doc.read_text()
            matches = list(re.finditer(r"immediately deployable via Monk", text, re.IGNORECASE))
            for m in matches:
                start, end = m.start(), m.end()
                context = text[max(0, start - 150) : end + 150]
                assert "VERIFIED" in context, (
                    f"Found 'immediately deployable via Monk' without adjacent VERIFIED "
                    f"in {doc.name}:\n{context}"
                )

    def test_given_monk_deploy_doc_when_checked_then_evidence_state_label_present(
        self,
    ) -> None:
        """
        Scenario: Evidence-state label in monk-deploy.md is correctly qualified.
        Slice: GWT-61.3

        Given the how-to doc,
        When capability claims are read,
        Then VERIFIED appears only adjacent to a specific evidence anchor (slice 59 / deploy proof),
        NOT as a bare "Monk is VERIFIED" assertion,
        And at least one non-VERIFIED label (PROPOSED / DECIDED / IMPLEMENTED) is also present.
        """
        ### Given
        assert MONK_DEPLOY.exists(), "docs/user-guide/monk-deploy.md must exist"

        ### When
        text = MONK_DEPLOY.read_text()

        ### Then — VERIFIED must only appear as a qualified deploy-proof label, not a bare Monk claim
        for m in re.finditer(r"\bVERIFIED\b", text):
            start, end = m.start(), m.end()
            context = text[max(0, start - 150) : end + 150]
            # Acceptable anchors: "deploy proof", "operator", "slice 59", or "(operator,"
            has_anchor = any(
                anchor in context.lower()
                for anchor in ("deploy proof", "slice 59", "(operator,", "operator,")
            )
            assert has_anchor, (
                "monk-deploy.md contains VERIFIED without a qualifying anchor "
                "(expected: 'deploy proof', 'Slice 59', or '(operator,'):\n" + context
            )

        ### And — at least one non-VERIFIED evidence label must also appear
        non_verified_labels = {"PROPOSED", "DECIDED", "IMPLEMENTED"}
        found = any(label in text for label in non_verified_labels)
        assert found, (
            f"monk-deploy.md must contain at least one of {non_verified_labels} "
            f"alongside any VERIFIED label"
        )

    def test_given_monk_choices_doc_when_scanned_then_no_capsules_shipped_without_verified(
        self,
    ) -> None:
        """
        Scenario: No "Capsules shipped" / "registry published" claim without VERIFIED.
        Slice: GWT-61.3

        Given the explanation doc,
        When scanned for Capsules or registry publish as shipped,
        Then no such claim is present without an adjacent VERIFIED label.
        """
        ### Given / When
        if not MONK_CHOICES.exists():
            return
        text = MONK_CHOICES.read_text()

        ### Then
        # Look for "Capsules" or "registry publish" combined with "shipped" / "live"
        # but NOT adjacent to VERIFIED
        pattern = re.compile(
            r"(Capsules|registry publish)(?:.{0,120}?)(shipped|live(?! dashboard)|deployed)",
            re.IGNORECASE | re.DOTALL,
        )
        for m in pattern.finditer(text):
            context = text[max(0, m.start() - 50) : m.end() + 50]
            assert "VERIFIED" in context, (
                f"Capsules/registry claimed as shipped without VERIFIED:\n{context}"
            )


# ---------------------------------------------------------------------------
# GWT-61.4 — ADR and plan are cross-linked
# ---------------------------------------------------------------------------


class TestGWT614ADRCrossLinks:
    """GWT-61.4 — ADR-0001 and plan slices are cross-linked from docs."""

    def test_given_monk_choices_doc_when_opened_then_adr_0001_is_referenced(self) -> None:
        """
        Scenario: monk-deployment-choices.md links to ADR-0001.
        Slice: GWT-61.4 — bounded-change

        Given the explanation doc,
        When opened,
        Then it references ADR-0001.
        """
        ### Given
        assert MONK_CHOICES.exists(), "docs/explanation/monk-deployment-choices.md must exist"

        ### When
        text = MONK_CHOICES.read_text()

        ### Then
        assert "ADR-0001" in text or "0001-monk" in text, (
            "monk-deployment-choices.md must reference ADR-0001"
        )

    def test_given_docs_readme_when_opened_then_monk_deploy_row_present(self) -> None:
        """
        Scenario: docs/README.md has a row or entry for Monk / cloud deploy.
        Slice: GWT-61.4

        Given docs/README.md,
        When the navigation table is read,
        Then there is at least one row pointing to monk-deploy or monk-deployment-choices.
        """
        ### Given / When
        text = DOCS_README.read_text()

        ### Then
        has_ref = (
            "monk-deploy" in text
            or "monk-deployment-choices" in text
            or "deploy (cloud)" in text.lower()
        )
        assert has_ref, "docs/README.md must reference monk-deploy.md or monk-deployment-choices.md"

    def test_given_monk_ops_doc_when_checked_then_it_exists(self) -> None:
        """
        Scenario: docs/reference/monk-operations.md exists.
        Slice: GWT-61.4

        Given the reference doc,
        When checked,
        Then the file exists.
        """
        ### Given / When / Then
        assert MONK_OPS.exists(), "docs/reference/monk-operations.md must exist"

    def test_given_monk_deploy_doc_when_opened_then_runbook_link_present(self) -> None:
        """
        Scenario: monk-deploy.md links to the MVL runbook for ongoing ops.
        Slice: GWT-61.4

        Given the how-to doc,
        When the after-deploy section is read,
        Then it links to monk-mvl-runbook.md or monk-operations.md.
        """
        ### Given
        assert MONK_DEPLOY.exists(), "docs/user-guide/monk-deploy.md must exist"

        ### When
        text = MONK_DEPLOY.read_text()

        ### Then
        has_ops_link = "monk-operations" in text or "monk-mvl-runbook" in text
        assert has_ops_link, "monk-deploy.md must link to monk-operations.md or monk-mvl-runbook.md"
