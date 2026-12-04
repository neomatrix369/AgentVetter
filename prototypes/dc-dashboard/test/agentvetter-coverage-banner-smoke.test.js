/**
 * Smoke tests: coverage-honesty banner rendering in AgentVetter.dc.html
 *
 * Author: swami
 * Created: 2026-12-04
 * Scope: GWT-60.3 / GWT-60.4 — verify the inline banner script creates the
 *        partial-coverage element when COVERAGE_MODE !== 'full', and suppresses
 *        it when COVERAGE_MODE === 'full'. Run before any teardown of a live
 *        deploy; also gates every PR via the prototype-dashboard-tests CI job.
 *
 * Why a separate smoke file: the contract tests in test_monk_kit_contract.py
 * verify the YAML/bash *source strings* exist. This file verifies the banner
 * *behaviour* — the actual DOM side-effect the operator sees in a browser.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const HTML_PATH = join(HERE, '..', 'AgentVetter.dc.html');

// ── minimal DOM mock ──────────────────────────────────────────────────────────

function makeMockDocument() {
  const domListeners = {};
  const inserted = [];
  const body = {
    firstChild: null,
    insertBefore(el) {
      inserted.push(el);
      body.firstChild = el;
    },
  };
  const created = [];
  return {
    body,
    created,
    inserted,
    createElement(tag) {
      const el = {
        tag,
        id: '',
        style: { cssText: '' },
        innerHTML: '',
        _attrs: {},
        setAttribute(k, v) { this._attrs[k] = v; },
        getAttribute(k) { return this._attrs[k]; },
      };
      created.push(el);
      return el;
    },
    addEventListener(event, fn) {
      domListeners[event] = fn;
    },
    fireDOMContentLoaded() {
      if (domListeners['DOMContentLoaded']) domListeners['DOMContentLoaded']();
    },
  };
}

// ── extract the banner IIFE from the HTML ─────────────────────────────────────

function extractBannerScript() {
  const html = readFileSync(HTML_PATH, 'utf8');
  // The banner block is the first <script> tag in the file (inline, no src)
  const match = html.match(/<script>\s*(\(function[\s\S]*?\}\)\(\);)\s*<\/script>/);
  assert.ok(match, 'Could not find the inline banner IIFE in AgentVetter.dc.html');
  return match[1];
}

function runBannerScript(coverageMode) {
  const doc = makeMockDocument();
  const script = extractBannerScript();
  // Provide minimal browser globals then evaluate the IIFE
  const fn = new Function('window', 'document', script); // eslint-disable-line no-new-func
  const win = { __AGENTVETTER_CONFIG: coverageMode !== undefined ? { COVERAGE_MODE: coverageMode } : {} };
  fn(win, doc);
  doc.fireDOMContentLoaded();
  return doc;
}

// ── tests ─────────────────────────────────────────────────────────────────────

test('smoke: banner script is present in AgentVetter.dc.html', () => {
  const html = readFileSync(HTML_PATH, 'utf8');
  assert.ok(html.includes('partial-coverage-banner'), 'HTML must contain partial-coverage-banner id');
  assert.ok(html.includes('COVERAGE_MODE'), 'HTML must reference COVERAGE_MODE');
});

test('smoke GWT-60.3: when COVERAGE_MODE is mvl then partial-coverage banner is inserted', () => {
  const doc = runBannerScript('mvl');
  assert.strictEqual(doc.inserted.length, 1, 'exactly one banner element should be inserted');
  const banner = doc.inserted[0];
  assert.strictEqual(banner.id, 'partial-coverage-banner');
  assert.strictEqual(banner._attrs['role'], 'status');
  assert.strictEqual(banner._attrs['aria-live'], 'polite');
  assert.ok(banner.innerHTML.includes('Partial coverage'), 'banner text must say Partial coverage');
  assert.ok(banner.innerHTML.includes('Tier 2'), 'banner text must mention Tier 2');
  assert.ok(banner.innerHTML.includes('full-coverage-complete'), 'banner must name the target state');
});

test('smoke GWT-60.3: when COVERAGE_MODE is absent (no config) then partial-coverage banner is inserted', () => {
  const doc = runBannerScript(undefined);
  assert.strictEqual(doc.inserted.length, 1, 'missing config treated as non-full: banner should appear');
  assert.strictEqual(doc.inserted[0].id, 'partial-coverage-banner');
});

test('smoke GWT-60.4: when COVERAGE_MODE is full then NO banner is inserted', () => {
  const doc = runBannerScript('full');
  assert.strictEqual(doc.inserted.length, 0, 'full-coverage-complete: banner must NOT appear');
  assert.strictEqual(doc.created.length, 0, 'no DOM element should be created for full coverage');
});

test('smoke: banner element has correct accessibility attributes', () => {
  const doc = runBannerScript('mvl');
  const banner = doc.inserted[0];
  assert.strictEqual(banner._attrs['role'], 'status', 'role=status required for screen readers');
  assert.strictEqual(banner._attrs['aria-live'], 'polite', 'aria-live=polite required');
});

test('smoke: banner style pins to top of viewport', () => {
  const doc = runBannerScript('mvl');
  const css = doc.inserted[0].style.cssText;
  assert.ok(css.includes('position:fixed'), 'banner must be position:fixed');
  assert.ok(css.includes('top:0'), 'banner must be pinned to top');
  assert.ok(css.includes('z-index:9999'), 'banner must have high z-index');
});
