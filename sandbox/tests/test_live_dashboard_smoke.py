"""
Smoke tests: live dashboard browser check via Playwright (SM-03).

Author: swami
Created: 2026-12-04
Scope: GWT-60.3 / GWT-60.4 — verify the deployed dashboard banner behaviour
       using a real browser (Playwright), not a mock DOM.

Target selection — cloud-first, local fallback:
  1. Cloud: if MONK_DASHBOARD_URL env var is set, use it.
  2. Cloud (auto): if monk CLI is available, resolve the live cluster URL.
  3. Local fallback: open AgentVetter.dc.html via file:// with a mock config.

Run before every live-cluster teardown:
  uv run python -m pytest sandbox/tests/test_live_dashboard_smoke.py -v

Skip behaviour: if playwright is not installed the tests are skipped (not
failed) so they don't block CI on environments without a browser.
"""
import os
import subprocess
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HTML_PATH = REPO_ROOT / "prototypes" / "dc-dashboard" / "AgentVetter.dc.html"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_dashboard_url() -> str | None:
    """Return the live dashboard URL, or None if no cluster is running."""
    # 1. Explicit env override (useful in CI or when URL is already known)
    if url := os.environ.get("MONK_DASHBOARD_URL", "").strip():
        return url
    # 2. Try monk CLI — parse cluster domain from `monk cluster status`
    try:
        result = subprocess.run(
            ["monk", "cluster", "status", "--json"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0:
            import json
            data = json.loads(result.stdout)
            peers = data.get("peers", [])
            for peer in peers:
                domain = peer.get("domain", "")
                if domain:
                    return f"https://{domain}"
    except (FileNotFoundError, subprocess.TimeoutExpired, Exception):
        pass
    return None


def _local_file_url(coverage_mode: str) -> str:
    """Write a temporary config.js and return a file:// URL for the HTML."""
    config_dir = HTML_PATH.parent
    config_path = config_dir / "agentvetter-dashboard.config.js"
    config_path.write_text(
        f'window.__AGENTVETTER_CONFIG = window.__AGENTVETTER_CONFIG || {{}};\n'
        f'window.__AGENTVETTER_CONFIG.COVERAGE_MODE = "{coverage_mode}";\n'
    )
    return f"file://{HTML_PATH}"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def playwright_page():
    """Yield a Playwright page, or skip the whole module if playwright absent."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("playwright not installed — install with: uv pip install playwright")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        yield page
        browser.close()


# ---------------------------------------------------------------------------
# SM-03: live / cloud check
# ---------------------------------------------------------------------------

class TestLiveDashboardSmoke:
    """
    Scenario: Playwright smoke check of the deployed dashboard.
    Slice: GWT-60.3 / GWT-60.4

    Cloud-first: uses the live Monk cluster URL when available.
    Local fallback: opens AgentVetter.dc.html via file:// with a mock config.
    """

    def test_gwt60_4_full_coverage_banner_absent_on_live_deploy(
        self, playwright_page
    ) -> None:
        """
        Scenario: Full-coverage-complete deploy — banner must be absent.
        Slice: GWT-60.4

        Given a live cluster URL with COVERAGE_MODE=full (all Tier 2 secrets present),
        When Playwright navigates to the dashboard,
        Then #partial-coverage-banner is NOT present in the DOM.
        """
        url = _resolve_dashboard_url()
        if url:
            playwright_page.goto(url, wait_until="domcontentloaded")
            source = "live cluster"
        else:
            playwright_page.goto(_local_file_url("full"), wait_until="domcontentloaded")
            source = "local file (full mode)"

        banner = playwright_page.locator("#partial-coverage-banner")
        count = banner.count()
        assert count == 0, (
            f"GWT-60.4 FAIL [{source}]: expected no banner for full-coverage-complete, "
            f"but #partial-coverage-banner was present ({count} element(s))"
        )

    def test_gwt60_3_partial_coverage_banner_present_on_mvl_deploy(
        self, playwright_page
    ) -> None:
        """
        Scenario: MVL-only deploy — banner must be present.
        Slice: GWT-60.3

        Given a local file:// page with COVERAGE_MODE=mvl,
        When Playwright opens the dashboard,
        Then #partial-coverage-banner is visible at the top of the viewport.

        Note: always uses local fallback — we don't reconfigure a live cluster
        just for this test.
        """
        playwright_page.goto(_local_file_url("mvl"), wait_until="domcontentloaded")
        banner = playwright_page.locator("#partial-coverage-banner")
        count = banner.count()
        assert count == 1, (
            f"GWT-60.3 FAIL: expected #partial-coverage-banner for mvl mode, "
            f"got {count} element(s)"
        )
        # Confirm it's pinned to the top
        box = banner.bounding_box()
        if box:
            assert box["y"] < 10, (
                f"Banner should be at top of viewport, but y={box['y']}"
            )

    def test_banner_copy_mentions_tier2_on_mvl_deploy(
        self, playwright_page
    ) -> None:
        """
        Scenario: Banner copy is correct on MVL deploy.
        Slice: GWT-60.3

        Given a local file:// page with COVERAGE_MODE=mvl,
        When Playwright reads the banner innerHTML,
        Then it mentions 'Partial coverage' and 'Tier 2'.
        """
        playwright_page.goto(_local_file_url("mvl"), wait_until="domcontentloaded")
        banner = playwright_page.locator("#partial-coverage-banner")
        text = banner.inner_text()
        assert "Partial coverage" in text, f"Banner must say 'Partial coverage', got: {text!r}"
        assert "Tier 2" in text, f"Banner must mention 'Tier 2', got: {text!r}"
