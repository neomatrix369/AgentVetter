import test from 'node:test';
import assert from 'node:assert/strict';
import { storableIdentifier } from '../src/orchestrator.js';

test('given a URL identifier with userinfo and a query when stored then only scheme, host and path remain', () => {
  /**
   * Scenario: a URL target never stores credentials or query-string secrets in the anon-readable items table.
   * Slice: 79 — identifier sanitising (operator decision 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given a URL with userinfo and a token in the query string,
   * When storableIdentifier runs,
   * Then the stored identifier keeps scheme, host and path only.
   */
  // -- Given / When / Then --
  assert.equal(
    storableIdentifier('https://user:ghp_secret@example.com/org/repo?token=abc#frag'),
    'https://example.com/org/repo',
  );
});

test('given a malformed URL with userinfo when stored then userinfo is still stripped', () => {
  /**
   * Scenario: a URL that does not parse still loses its userinfo (fail closed).
   * Slice: 79 — identifier sanitising.
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given a malformed https URL with userinfo,
   * When storableIdentifier runs,
   * Then the userinfo is removed.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://tok@:::bad');
  assert.equal(stored.includes('tok'), false, 'token must not be stored');
});

test('given a repo-style identifier when stored then it is unchanged so dedupe keys still match', () => {
  /**
   * Scenario: org/repo/path identifiers pass through untouched.
   * Slice: 79 — identifier sanitising (dedupe compatibility).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given an org/repo/path identifier,
   * When storableIdentifier runs,
   * Then the value is returned as-is.
   */
  // -- Given / When / Then --
  assert.equal(storableIdentifier('org/repo/skills/a.md'), 'org/repo/skills/a.md');
});

test('given a query that spans a line break when stored then the whole query is removed', () => {
  /**
   * Scenario: a newline cannot hide a query-string secret from the strip.
   * Slice: 79 — identifier sanitising (fail closed on line breaks).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given an https identifier whose query contains a newline before a token,
   * When storableIdentifier runs,
   * Then nothing after the '?' remains.
   */
  // -- Given / When / Then --
  assert.equal(storableIdentifier('https://h/p?tok=x\ny'), 'https://h/p');
});

test('given userinfo containing a second @ when stored then no part of it remains', () => {
  /**
   * Scenario: the userinfo strip runs to the last @ in the authority.
   * Slice: 79 — identifier sanitising (fail closed on multiple @).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given an https identifier with two @ signs before the host,
   * When storableIdentifier runs,
   * Then only the host and path remain.
   */
  // -- Given / When / Then --
  assert.equal(storableIdentifier('https://a@b@host/x'), 'https://host/x');
});

test('given a slash inside the userinfo when stored then the userinfo is still removed', () => {
  /**
   * Scenario: an unencoded slash in the userinfo cannot hide credentials from the strip.
   * Slice: 79 — identifier sanitising (fail closed on slash in userinfo).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given an https identifier whose userinfo contains a slash before the real @,
   * When storableIdentifier runs,
   * Then the credentials are removed and the host and path remain.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://user:pa/ss@host/x');
  assert.match(stored, /^url-redacted:[0-9a-f]{32}$/, 'stored as a hash, never as raw text');
  assert.equal(stored.includes('pa'), false);
});

test('given an @ inside the path of a valid URL when stored then the path is never rewritten to a wrong host', () => {
  /**
   * Scenario: a URL whose path contains @ is not corrupted into a different host (regression).
   * Slice: 79 — identifier sanitising (path-@ regression, review round 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given https://github.com/x/y@v1,
   * When storableIdentifier runs,
   * Then the result is not https://v1 and stays a stable hash.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://github.com/x/y@v1');
  assert.notEqual(stored, 'https://v1');
  assert.equal(stored, storableIdentifier('https://github.com/x/y@v1'), 'stable across calls');
});

test('given a question mark inside the userinfo when stored then no credential text remains', () => {
  /**
   * Scenario: a "?" in the userinfo cannot end the strip early and leak the rest of the credential.
   * Slice: 79 — identifier sanitising (fail closed on ? in userinfo, review 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given https://user:pa?ss@host/x,
   * When storableIdentifier runs,
   * Then the stored value is a hash with no fragment of the credential.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://user:pa?ss@host/x');
  assert.match(stored, /^url-redacted:[0-9a-f]{32}$/);
});

test('given two targets that differ only by an @ in the path when stored then their keys differ', () => {
  /**
   * Scenario: distinct URLs never collapse to one identifier (dedupe safety).
   * Slice: 79 — identifier sanitising (collision regression, review 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given https://a.com/pkg@1.0 and https://b.com/pkg@1.0,
   * When storableIdentifier runs on both,
   * Then the two stored identifiers differ.
   */
  // -- Given / When / Then --
  assert.notEqual(storableIdentifier('https://a.com/pkg@1.0'), storableIdentifier('https://b.com/pkg@1.0'));
});

test('given a URL with leading whitespace and userinfo when stored then the userinfo is not kept', () => {
  /**
   * Scenario: surrounding whitespace cannot disable the sanitising.
   * Slice: 79 — identifier sanitising (fail closed, review 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given " https://tok@host/x" with a leading space,
   * When storableIdentifier runs,
   * Then the token is not stored.
   */
  // -- Given / When / Then --
  assert.equal(storableIdentifier(' https://tok@host/x').includes('tok'), false);
});
