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
