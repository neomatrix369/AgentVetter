/**
 * Slice 71 Stream B — report export serializer (pure ESM, browser-safe).
 * Masks secrets by default; builds JSON/Markdown payloads with coverage.
 *
 * WHY-NEW-FILE: prototypes/dc-dashboard/agentvetter-report-export.js
 *   CLOSEST-EXISTING: cli/src/evidenceVerify.js (maskSecrets / SECRET_RULES)
 *   EXTENSION-COST: Node-only fs would break browser dashboard export
 *   PARALLEL-RATIONALE: SLICE-71-CONTRACT assigns Stream B exclusive ownership
 */

/*
 * Verbatim mirror of the rule block in
 * cli/src/evidenceVerify.js: SECRET_WS, SECRET_VALUE, the JWT scanner (JWT_CHAR,
 * jwtEnd, maskJwts) and SECRET_RULES (slice 79, operator decision 2026-12-03).
 * The CLI module imports Node fs, so it cannot load in the browser; the parity
 * test in test/agentvetter-report-export.test.js fails if the two copies drift.
 */
const SECRET_WS = String.raw`\t\n\v\f\r \x1c-\x1f\x85\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\u200b\u2060\ufeff`;
const SECRET_VALUE = String.raw`(?:"[^"]*"|'[^']*'|["'][^\n]*|[^"'&${SECRET_WS}]+)`;
const JWT_CHAR = /[A-Za-z0-9_-]/;
// Linear-time JWT scan (slice 79, operator decision 2026-12-03: fail closed).
// A token is "eyJ" then three runs of token characters joined by dots: header and payload need at least one, the signature may be empty.
// No length cap: an oversized JWT is masked in full. A failed start skips its whole
// character run, so each run is scanned a bounded number of times.
function jwtEnd(text, start) {
  let p = start + 3;
  for (let seg = 0; seg < 3; seg += 1) {
    let q = p;
    while (q < text.length && JWT_CHAR.test(text[q])) q += 1;
    if (q - p < (seg === 2 ? 0 : 1)) return -1;
    if (seg === 2) return q;
    if (text[q] !== '.') return -1;
    p = q + 1;
  }
  return -1;
}
function maskJwts(text, replacement) {
  let out = '';
  let i = 0;
  for (;;) {
    const j = text.indexOf('eyJ', i);
    if (j === -1) break;
    const end = jwtEnd(text, j);
    if (end === -1) {
      let k = j + 3;
      while (k < text.length && JWT_CHAR.test(text[k])) k += 1;
      out += text.slice(i, k);
      i = k;
    } else {
      out += text.slice(i, j) + replacement;
      i = end;
    }
  }
  return out + text.slice(i);
}
const SECRET_RULES = [
  { re: new RegExp(String.raw`Bearer[${SECRET_WS}]+[^${SECRET_WS}]+`, 'gi'), to: 'Bearer [REDACTED]' },
  { re: /(?<![A-Za-z0-9])(sk-|sk-ant-|ospy_|tsi_|dashscope)[A-Za-z0-9_-]{8,}(?![A-Za-z0-9])/gi, to: '[REDACTED_KEY]' },
  { re: new RegExp(String.raw`api[_-]?key["']?[${SECRET_WS}]*[:=][${SECRET_WS}]*${SECRET_VALUE}`, 'gi'), to: 'api_key=[REDACTED]' },
  { re: /gh[pousr]_[A-Za-z0-9]{20,}(?![A-Za-z0-9])/g, to: '[REDACTED_TOKEN]' },
  { re: /github_pat_[A-Za-z0-9_]{20,}(?![A-Za-z0-9])/g, to: '[REDACTED_TOKEN]' },
  { re: /AKIA[0-9A-Z]{16}(?![A-Za-z0-9])/g, to: '[REDACTED_TOKEN]' },
  { re: /(?<![A-Za-z0-9])(sk|rk)[_-](live|test)[_-][A-Za-z0-9]{8,}(?![A-Za-z0-9])/gi, to: '[REDACTED_KEY]' },
  { re: new RegExp(String.raw`password["']?[${SECRET_WS}]*[:=][${SECRET_WS}]*${SECRET_VALUE}`, 'gi'), to: 'password=[REDACTED]' },
  { apply: (text) => maskJwts(text, '[REDACTED]') },
  { re: new RegExp(String.raw`(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?)(?:\+[A-Za-z0-9_]+)?:\/\/[^${SECRET_WS}'"<>]+`, 'gi'), to: '[REDACTED]' },
  { re: new RegExp(String.raw`(?:FlyV1[${SECRET_WS}]+)?(?:fo1|fm2)_[A-Za-z0-9_-]{16,}(?![A-Za-z0-9])|cf(?:ut|at|k)_[A-Za-z0-9]{40,}(?![A-Za-z0-9])`, 'g'), to: '[REDACTED]' },
  { re: new RegExp(String.raw`(?<![A-Za-z0-9])netlify[_-]?(?:auth[_-]?)?token["']?[${SECRET_WS}]*[:=][${SECRET_WS}]*${SECRET_VALUE}`, 'gi'), to: 'netlify_token=[REDACTED]' },
];

/**
 * @param {unknown} text
 * @param {{ reveal?: boolean }} [opts]
 * @returns {{ text: string, masked: boolean }}
 */
export function maskSecrets(text, { reveal = false } = {}) {
  const source = String(text ?? '');
  if (reveal) return { text: source, masked: false };
  let out = source;
  let masked = false;
  for (const rule of SECRET_RULES) {
    const next = rule.apply ? rule.apply(out) : out.replace(rule.re, rule.to);
    if (next !== out) masked = true;
    out = next;
  }
  return { text: out, masked };
}

/**
 * Deep-mask every string leaf unless revealSecrets is true.
 * @param {unknown} value
 * @param {boolean} revealSecrets
 * @returns {unknown}
 */
function maskValue(value, revealSecrets) {
  if (typeof value === 'string') {
    return maskSecrets(value, { reveal: revealSecrets }).text;
  }
  if (Array.isArray(value)) {
    return value.map((item) => maskValue(item, revealSecrets));
  }
  if (value != null && typeof value === 'object') {
    return maskObject(value, revealSecrets);
  }
  return value;
}

/**
 * @param {Record<string, unknown>} obj
 * @param {boolean} revealSecrets
 * @returns {Record<string, unknown>}
 */
function maskObject(obj, revealSecrets) {
  const out = {};
  for (const [key, val] of Object.entries(obj)) {
    out[key] = maskValue(val, revealSecrets);
  }
  return out;
}

/**
 * Normalize one finding for export (evidence, verdicts, fixes, verification, provenance).
 * @param {Record<string, unknown>} finding
 * @param {boolean} revealSecrets
 * @returns {Record<string, unknown>}
 */
function normalizeFinding(finding, revealSecrets) {
  const src = finding && typeof finding === 'object' ? finding : {};
  const row = {
    id: src.id,
    title: src.title,
    severity: src.severity,
    triageStatus: src.triageStatus,
    reportDisposition: src.reportDisposition,
    evidence: pickEvidence(src),
    verdicts: pickVerdicts(src),
    fixes: src.fixes ?? src.fix ?? undefined,
    verification: pickVerification(src),
    provenance: pickProvenance(src),
    howWeDecided: src.howWeDecided,
    scanner: src.scanner ?? src.scannerDetails,
    weaknessIds: src.weaknessIds ?? src.weakness_ids ?? src.cweIds,
    aiSecIds: src.aiSecIds ?? src.ai_sec_ids,
    message: src.message,
    snippet: src.snippet,
    file_path: src.file_path ?? src.filePath,
    location: src.location,
  };
  return dropUndefined(maskObject(row, revealSecrets));
}

/**
 * @param {Record<string, unknown>} src
 * @returns {unknown}
 */
function pickEvidence(src) {
  if (src.evidence != null) return src.evidence;
  const highlight = src.evidenceHighlight ?? src.snippet;
  if (highlight == null && src.message == null) return undefined;
  return {
    highlight: highlight ?? undefined,
    message: src.message,
    source: src.source,
    sink: src.sink,
  };
}

/**
 * @param {Record<string, unknown>} src
 * @returns {unknown}
 */
function pickVerdicts(src) {
  if (src.verdicts != null) return src.verdicts;
  if (src.verdictLine == null && src.verdict == null) return undefined;
  return {
    line: src.verdictLine,
    verdict: src.verdict,
    agreement: src.agreement,
  };
}

/**
 * @param {Record<string, unknown>} src
 * @returns {unknown}
 */
function pickVerification(src) {
  if (src.verification != null) return src.verification;
  if (src.evidenceVerification == null && src.evidence_status == null) return undefined;
  return {
    evidenceVerification: src.evidenceVerification,
    evidence_status: src.evidence_status,
    independently_confirmed: src.independently_confirmed,
  };
}

/**
 * @param {Record<string, unknown>} src
 * @returns {unknown}
 */
function pickProvenance(src) {
  if (src.provenance != null) return src.provenance;
  if (src.howWeDecided == null) return undefined;
  return { howWeDecided: src.howWeDecided };
}

/**
 * @param {Record<string, unknown>} obj
 * @returns {Record<string, unknown>}
 */
function dropUndefined(obj) {
  const out = {};
  for (const [key, val] of Object.entries(obj)) {
    if (val !== undefined) out[key] = val;
  }
  return out;
}

/**
 * @param {Record<string, unknown>|null|undefined} coverage
 * @param {boolean} revealSecrets
 * @returns {Record<string, unknown>}
 */
function normalizeCoverage(coverage, revealSecrets) {
  const src = coverage && typeof coverage === 'object' ? coverage : {};
  const row = {
    repo: src.repo,
    commit: src.commit,
    discovered: src.discovered ?? 0,
    scanned: src.scanned ?? 0,
    failed: src.failed ?? 0,
    skipped: src.skipped ?? 0,
    targets: src.targets,
    scanners: src.scanners,
    statuses: src.statuses,
    unsupportedReasons: src.unsupportedReasons ?? src.unsupported_reasons,
  };
  return dropUndefined(maskObject(row, revealSecrets));
}

/**
 * @param {{
 *   findings?: unknown[],
 *   coverage?: Record<string, unknown>,
 *   meta?: Record<string, unknown>,
 *   revealSecrets?: boolean,
 * }} [input]
 * @returns {{
 *   meta: { repo?: unknown, commit?: unknown, exportedAt?: unknown },
 *   findings: Record<string, unknown>[],
 *   coverage: Record<string, unknown>,
 * }}
 */
export function buildReportPayload({
  findings,
  coverage,
  meta,
  revealSecrets = false,
} = {}) {
  const metaSrc = meta && typeof meta === 'object' ? meta : {};
  const rawMeta = {
    repo: metaSrc.repo,
    commit: metaSrc.commit,
    exportedAt: metaSrc.exportedAt,
  };
  return {
    meta: dropUndefined(maskObject(rawMeta, revealSecrets)),
    findings: (Array.isArray(findings) ? findings : []).map((f) =>
      normalizeFinding(f, revealSecrets),
    ),
    coverage: normalizeCoverage(coverage, revealSecrets),
  };
}

/**
 * @param {unknown} payload
 * @returns {string}
 */
export function serializeReportJson(payload) {
  return `${JSON.stringify(payload, null, 2)}\n`;
}

/**
 * @param {{
 *   meta?: Record<string, unknown>,
 *   findings?: Record<string, unknown>[],
 *   coverage?: Record<string, unknown>,
 *   headline?: unknown,
 * }} payload
 * @returns {string}
 */
export function serializeReportMarkdown(payload) {
  const src = payload && typeof payload === 'object' ? payload : {};
  const lines = ['# AgentVetter Report', ''];
  appendMetaSection(lines, src.meta);
  if (src.headline != null) {
    lines.push('## Headline', '', String(src.headline), '');
  }
  appendFindingsSection(lines, src.findings);
  appendCoverageSection(lines, src.coverage);
  return `${lines.join('\n').trimEnd()}\n`;
}

/**
 * @param {string[]} lines
 * @param {Record<string, unknown>|undefined} meta
 */
function appendMetaSection(lines, meta) {
  if (!meta || Object.keys(meta).length === 0) return;
  lines.push('## Meta', '');
  for (const [key, val] of Object.entries(meta)) {
    lines.push(`- **${key}**: ${stringifyLeaf(val)}`);
  }
  lines.push('');
}

/**
 * @param {string[]} lines
 * @param {unknown} findings
 */
function appendFindingsSection(lines, findings) {
  lines.push('## Findings', '');
  const list = Array.isArray(findings) ? findings : [];
  if (list.length === 0) {
    lines.push('_No findings._', '');
    return;
  }
  for (const finding of list) {
    appendOneFinding(lines, finding);
  }
}

/**
 * @param {string[]} lines
 * @param {Record<string, unknown>} finding
 */
function appendOneFinding(lines, finding) {
  const title = finding.title ?? finding.id ?? 'Finding';
  const severity = finding.severity ? ` (${finding.severity})` : '';
  lines.push(`### ${title}${severity}`, '');
  if (finding.evidence != null) {
    lines.push('**Evidence**', '', fence(stringifyBlock(finding.evidence)), '');
  }
  if (finding.verdicts != null) {
    lines.push('**Verdicts**', '', fence(stringifyBlock(finding.verdicts)), '');
  }
  if (finding.fixes != null) {
    lines.push('**Fixes**', '', fence(stringifyBlock(finding.fixes)), '');
  }
  if (finding.verification != null) {
    lines.push('**Verification**', '', fence(stringifyBlock(finding.verification)), '');
  }
  if (finding.provenance != null || finding.howWeDecided != null) {
    const prov = finding.provenance ?? { howWeDecided: finding.howWeDecided };
    lines.push('**Provenance**', '', fence(stringifyBlock(prov)), '');
  }
  if (finding.scanner != null) {
    lines.push(`- **Scanner**: ${stringifyLeaf(finding.scanner)}`);
  }
  if (finding.weaknessIds != null) {
    lines.push(`- **Weakness IDs**: ${stringifyLeaf(finding.weaknessIds)}`);
  }
  lines.push('');
}

/**
 * @param {string[]} lines
 * @param {Record<string, unknown>|undefined} coverage
 */
function appendCoverageSection(lines, coverage) {
  lines.push('## Coverage', '');
  const cov = coverage && typeof coverage === 'object' ? coverage : {};
  const keys = [
    'repo',
    'commit',
    'discovered',
    'scanned',
    'failed',
    'skipped',
    'targets',
    'scanners',
    'statuses',
    'unsupportedReasons',
  ];
  for (const key of keys) {
    if (cov[key] === undefined) continue;
    lines.push(`- **${key}**: ${stringifyLeaf(cov[key])}`);
  }
  lines.push('');
}

/**
 * @param {unknown} value
 * @returns {string}
 */
function stringifyLeaf(value) {
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
    return String(value);
  }
  return JSON.stringify(value);
}

/**
 * @param {unknown} value
 * @returns {string}
 */
function stringifyBlock(value) {
  if (typeof value === 'string') return value;
  return JSON.stringify(value, null, 2);
}

/**
 * @param {string} body
 * @returns {string}
 */
function fence(body) {
  return `\`\`\`\n${body}\n\`\`\``;
}
