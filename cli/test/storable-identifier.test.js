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
  assert.equal(storableIdentifier('https://tok@:::bad'), 'https://:::bad');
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
  assert.equal(storableIdentifier('https://user:pa/ss@host/x'), 'https://host/x');
});
