/**
 * GWT-62.4: the file:// dashboard must not add a CSP meta tag, because that would block local opens.
 *
 * Author: swami
 * Scope: slice 79 — automated guard for the no-CSP-meta invariant (manual browser evidence is in the gate JSON).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DASHBOARD_HTML = path.join(HERE, '..', 'AgentVetter.dc.html');

test('given the dashboard HTML when scanned then it carries no Content-Security-Policy meta tag', () => {
  /**
   * Scenario: no in-page CSP meta tag exists, so file:// opens are not blocked (GWT-62.4).
   * Slice: 79 — GWT-62.4.
   * @contract-shape:pure-function
   * Outcome anchor: Local dashboard opens from file:// without in-page policy blocks
   *
   * Given the dashboard HTML,
   * When it is searched for an http-equiv Content-Security-Policy meta element,
   * Then none is found.
   */
  // -- Given / When / Then --
  const html = readFileSync(DASHBOARD_HTML, 'utf8');
  assert.equal(/<meta[^>]*http-equiv\s*=\s*["']?content-security-policy/i.test(html), false);
});
