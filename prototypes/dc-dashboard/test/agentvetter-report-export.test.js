/**
 * Tests for agentvetter-report-export.js (GWT-71.2 report export serializer).
 *
 * Author: swami
 * Created: 2026-09-20
 * Scope: maskSecrets default/reveal; buildReportPayload evidence/verdicts/provenance/coverage;
 *   serializeReportJson / serializeReportMarkdown non-empty with Coverage section
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  maskSecrets,
  buildReportPayload,
  serializeReportJson,
  serializeReportMarkdown,
} from '../agentvetter-report-export.js';

const SECRET_SNIPPET = 'Authorization: Bearer sk-ant-abcdefghijklmnopqrstuv';
const API_KEY_LINE = 'api_key=sk-abcdefghijklmnopqrstuv';

const SAMPLE_FINDING = {
  id: 'f-sqli-1',
  title: 'SQL injection in login',
  severity: 'High',
  triageStatus: 'to_fix',
  evidenceHighlight: `query = "SELECT * FROM users WHERE id=" + id; ${SECRET_SNIPPET}`,
  message: API_KEY_LINE,
  snippet: SECRET_SNIPPET,
  source: 'login.js:42',
  sink: 'db.query',
  verdictLine: 'Likely exploitable with crafted id.',
  agreement: '2 of 3 agree',
  fixes: { suggestion: 'Use parameterized queries' },
  evidenceVerification: 'Confirmed in unit fixture',
  evidence_status: 'evidence_verified',
  independently_confirmed: true,
  howWeDecided: {
    judges: [{ slot: 'j1', verdict: 'true_positive' }],
    final: 'true_positive',
    rawIds: ['judge-raw-aaa'],
  },
  scanner: 'semgrep',
  weaknessIds: ['CWE-89'],
  aiSecIds: ['AML.T0043'],
};

const SAMPLE_COVERAGE = {
  repo: 'acme/app',
  commit: 'abc1234',
  discovered: 10,
  scanned: 8,
  failed: 1,
  skipped: 1,
  targets: [{ path: 'src/login.js', status: 'scanned' }],
  scanners: [{ id: 'semgrep', status: 'ok' }, { id: 'gap-x', status: 'unsupported', reason: 'lang' }],
  unsupportedReasons: ['gap-x: lang'],
};

test('GWT-71.2 given secret text when maskSecrets default then secrets masked', () => {
  // -- Given --
  const text = SECRET_SNIPPET;

  // -- When --
  const actual = maskSecrets(text);

  // -- Then --
  assert.equal(actual.masked, true, 'masked flag must be true by default');
  assert.doesNotMatch(actual.text, /sk-ant-abcdefghijklmnopqrstuv/, 'raw secret must not appear');
  assert.match(actual.text, /REDACTED/i, 'redaction marker required');
});

test('GWT-71.2 given revealSecrets true when buildReportPayload then secrets revealed', () => {
  // -- Given --
  const findings = [SAMPLE_FINDING];

  // -- When --
  const actual = buildReportPayload({
    findings,
    coverage: SAMPLE_COVERAGE,
    meta: { repo: 'acme/app', commit: 'abc1234', exportedAt: '2026-09-20T12:00:00Z' },
    revealSecrets: true,
  });

  // -- Then --
  const blob = JSON.stringify(actual);
  assert.match(blob, /sk-ant-abcdefghijklmnopqrstuv/, 'revealSecrets must preserve Bearer/sk tokens');
  assert.match(blob, /api_key=sk-abcdefghijklmnopqrstuv/, 'revealSecrets must preserve api_key lines');
});

test('GWT-71.2 given finished triage when buildReportPayload then evidence verdicts provenance coverage', () => {
  // -- Given --
  const findings = [SAMPLE_FINDING];
  const coverage = SAMPLE_COVERAGE;
  const meta = { repo: 'acme/app', commit: 'abc1234', exportedAt: '2026-09-20T12:00:00Z' };

  // -- When --
  const actual = buildReportPayload({ findings, coverage, meta });

  // -- Then --
  assert.equal(actual.meta.repo, 'acme/app');
  assert.equal(actual.meta.commit, 'abc1234');
  assert.ok(actual.findings.length === 1, 'one finding exported');

  const finding = actual.findings[0];
  assert.ok(finding.evidence, 'evidence required');
  assert.ok(finding.verdicts, 'verdicts required');
  assert.ok(finding.fixes, 'fixes required when present');
  assert.ok(finding.verification, 'verification required');
  assert.ok(finding.provenance || finding.howWeDecided, 'provenance/howWeDecided required');
  assert.equal(finding.scanner, 'semgrep');
  assert.deepEqual(finding.weaknessIds, ['CWE-89']);

  const blob = JSON.stringify(finding);
  assert.doesNotMatch(blob, /sk-ant-abcdefghijklmnopqrstuv/, 'secrets masked by default in findings');
  assert.match(blob, /REDACTED/i);

  assert.equal(actual.coverage.discovered, 10);
  assert.equal(actual.coverage.scanned, 8);
  assert.equal(actual.coverage.failed, 1);
  assert.equal(actual.coverage.skipped, 1);
  assert.ok(actual.coverage.targets, 'coverage targets when provided');
  assert.ok(actual.coverage.scanners, 'coverage scanners when provided');
  assert.ok(actual.coverage.unsupportedReasons, 'unsupported reasons when provided');
});

test('GWT-71.2 given payload when serializeReportJson and Markdown then non-empty with Coverage', () => {
  // -- Given --
  const payload = buildReportPayload({
    findings: [SAMPLE_FINDING],
    coverage: SAMPLE_COVERAGE,
    meta: { repo: 'acme/app', commit: 'abc1234' },
  });

  // -- When --
  const json = serializeReportJson(payload);
  const md = serializeReportMarkdown(payload);

  // -- Then --
  assert.ok(json.length > 0, 'JSON serializer must be non-empty');
  assert.match(json, /"coverage"/, 'JSON must include coverage');
  assert.match(json, /"discovered"/);

  assert.ok(md.length > 0, 'Markdown serializer must be non-empty');
  assert.match(md, /## Coverage/, 'Markdown must include Coverage section');
  assert.match(md, /## Findings/, 'Markdown must include Findings section');
  assert.match(md, /discovered/i);
  assert.doesNotMatch(md, /sk-ant-abcdefghijklmnopqrstuv/, 'Markdown must keep secrets masked');
});

// Parity with the CLI rule owner (slice 79, operator decision 2026-12-03).
// Both copies must mask the same inputs identically; a drift fails here.
import { maskSecrets as cliMaskSecrets } from '../../../cli/src/evidenceVerify.js';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const DASHBOARD_SOURCE = path.join(TEST_DIR, '..', 'agentvetter-report-export.js');
const CLI_SOURCE = path.join(TEST_DIR, '..', '..', '..', 'cli', 'src', 'evidenceVerify.js');

/** The rule block both copies must share: SECRET_WS, SECRET_VALUE and SECRET_RULES, as source text. */
function ruleBlockSource(file) {
  const match = readFileSync(file, 'utf8').match(/const SECRET_WS[\s\S]*?const SECRET_RULES = \[[\s\S]*?\n\];/);
  assert.ok(match, `rule block not found in ${file}`);
  return match[0];
}

test('given the CLI and dashboard rule sources when compared then their rule blocks are identical', () => {
  /**
   * Scenario: a one-character edit to any rule, whitespace class or flag in either copy fails the build.
   * Slice: 79 — dashboard export mirror parity (operator decision 2026-12-03).
   * @contract-shape:pure-function
   * Outcome anchor: Exported reports never carry raw secret-looking values
   *
   * Given the rule block in each source file,
   * When the two blocks are compared as text,
   * Then they are identical.
   */
  const cliBlock = ruleBlockSource(CLI_SOURCE);
  const dashboardBlock = ruleBlockSource(DASHBOARD_SOURCE);
  assert.ok(cliBlock.length > 500, 'CLI rule block must be non-trivial');
  assert.equal(dashboardBlock, cliBlock);
});

const PARITY_CORPUS = [
  SECRET_SNIPPET,
  API_KEY_LINE,
  'ghp_' + 'a'.repeat(36),
  'AKIA' + 'A'.repeat(16),
  'password=' + 'hunter2value',
  'eyJ' + 'a'.repeat(20) + '.abcdefgh.ijklmnop',
  'eyJ' + 'a'.repeat(3000) + '.abcde.fghij',
  'eyJaaaaa.abcde.' + 'b'.repeat(2049),
  'eyJhbGciOiJIUzI1NiJ9.e30.c2ln',
  'postgresql://u:p@h/x',
  'FlyV1 fm2_' + 'a'.repeat(20),
  'cfut_' + 'a1B2c3D4e5F6g7H8i9J0' + 'a1B2c3D4e5F6g7H8i9J0',
  'netlify_token=' + 'abcdefghijklmnop',
  'rk_test_' + 'abcdefgh1234',
];
const NEGATIVE_CONTROL = 'nothing secret here';

test('given shared corpus when dashboard and CLI maskSecrets run then outputs are identical', () => {
  /**
   * Scenario: the dashboard mirror and the CLI rule owner mask every corpus entry the same way.
   * Slice: 79 — dashboard export mirror parity (operator decision 2026-12-03).
   * @contract-shape:pure-function
   * Outcome anchor: Exported reports never carry raw secret-looking values
   *
   * Given the shared corpus,
   * When each entry runs through both maskSecrets copies,
   * Then the outputs are equal.
   */
  for (const input of [...PARITY_CORPUS, NEGATIVE_CONTROL]) {
    assert.equal(maskSecrets(input).text, cliMaskSecrets(input).text, input);
  }
});

test('given secret corpus entries when maskSecrets runs then each one is changed', () => {
  /**
   * Scenario: every secret entry in the corpus is actually masked, so the parity test is not vacuous.
   * Slice: 79 — dashboard export mirror parity.
   * @contract-shape:pure-function
   * Outcome anchor: Exported reports never carry raw secret-looking values
   *
   * Given the corpus minus the negative control,
   * When maskSecrets runs,
   * Then each output differs from its input.
   */
  for (const input of PARITY_CORPUS) {
    assert.notEqual(maskSecrets(input).text, input, input);
  }
});
