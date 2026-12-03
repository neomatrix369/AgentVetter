import test from 'node:test';
import assert from 'node:assert/strict';
import { storableIdentifier, upsertItem } from '../src/orchestrator.js';

const HASHED = /^url-redacted:[0-9a-f]{32}$/;

test('given a URL with userinfo and a query when stored then the value is hashed and no credential remains', () => {
  /**
   * Scenario: a URL with a query never stores its credentials or query-string secrets.
   * Slice: 79 — identifier sanitising (operator decision 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given a URL with userinfo and a token in the query,
   * When storableIdentifier runs,
   * Then the stored value is a hash containing no part of the raw URL.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://user:ghp_secret@example.com/org/repo?token=abc#frag');
  assert.match(stored, HASHED);
  assert.equal(stored.includes('ghp_secret'), false);
});

test('given a non-http scheme with userinfo when stored then the userinfo is removed', () => {
  /**
   * Scenario: ssh and database schemes are sanitised like http(s).
   * Slice: 79 — identifier sanitising (critical: non-http credential leak).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given an ssh URL with a token in its userinfo,
   * When storableIdentifier runs,
   * Then the stored value keeps scheme, host and path only.
   */
  // -- Given / When / Then --
  assert.equal(storableIdentifier('ssh://git:ghp_secret@github.com/o/r'), 'ssh://github.com/o/r');
  assert.equal(storableIdentifier('postgres://app:pw@db/x'), 'postgres://db/x');
});

test('given two URLs that differ only in their query when stored then their keys differ', () => {
  /**
   * Scenario: distinct query strings stay distinct targets (no row collision).
   * Slice: 79 — identifier sanitising (important: collision regression).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given https://example.com/skill?v=1 and ?v=2,
   * When storableIdentifier runs on both,
   * Then the stored keys differ.
   */
  // -- Given / When / Then --
  assert.notEqual(
    storableIdentifier('https://example.com/skill?v=1'),
    storableIdentifier('https://example.com/skill?v=2'),
  );
});

test('given a query that spans a line break when stored then it is hashed, not kept', () => {
  /**
   * Scenario: a newline inside the query cannot leak a secret.
   * Slice: 79 — identifier sanitising (fail closed on line breaks).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given an https identifier whose query contains a newline before a token,
   * When storableIdentifier runs,
   * Then the stored value is a hash without the token.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://h/p?tok=x\ny');
  assert.match(stored, HASHED);
  assert.equal(stored.includes('tok'), false);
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

test('given a slash inside the userinfo when stored then the value is hashed', () => {
  /**
   * Scenario: an unencoded slash in userinfo cannot hide credentials from the strip.
   * Slice: 79 — identifier sanitising (fail closed on slash in userinfo).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given https://user:pa/ss@host/x,
   * When storableIdentifier runs,
   * Then the stored value is a hash with no credential text.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://user:pa/ss@host/x');
  assert.match(stored, HASHED);
  assert.equal(stored.includes('pa'), false);
});

test('given an @ inside the path of a valid URL when stored then it is hashed and stable', () => {
  /**
   * Scenario: an @ in a path is ambiguous, so the value is hashed; repeat calls agree.
   * Slice: 79 — identifier sanitising (path-@ regression).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given https://github.com/x/y@v1,
   * When storableIdentifier runs twice,
   * Then both results are the same hash.
   */
  // -- Given / When / Then --
  const stored = storableIdentifier('https://github.com/x/y@v1');
  assert.match(stored, HASHED);
  assert.equal(stored, storableIdentifier('https://github.com/x/y@v1'));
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

test('given a credentialed URL target when upserted then the inserted items row carries no credential', async () => {
  /**
   * Scenario: the stored items row never carries userinfo from a URL target (driving port: upsertItem).
   * Slice: 79 — identifier sanitising at the insert path (review 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given a remote target https://user:tok@host/x and an empty items table,
   * When upsertItem runs,
   * Then the inserted identifier contains no part of the credential.
   */
  // -- Given --
  const inserts = [];
  const result = (value) => {
    const chain = {
      select: () => chain, eq: () => chain, order: () => chain, update: () => chain,
      limit: () => Promise.resolve(value), maybeSingle: () => Promise.resolve(value),
      single: () => Promise.resolve(value),
      then: (ok, fail) => Promise.resolve(value).then(ok, fail),
    };
    return chain;
  };
  const supabase = {
    from: () => ({
      select: () => result({ data: [], error: null }),
      insert: (row) => { inserts.push(row); return result({ data: { id: 'new', ...row }, error: null }); },
    }),
  };

  // -- When --
  await upsertItem(supabase, { type: 'skill', target: 'https://user:tok@host/x', avail: 'remote', locus: 'remote' });

  // -- Then --
  assert.equal(inserts.length, 1, 'one row inserted');
  assert.equal(inserts[0].identifier.includes('tok'), false, 'credential must not be stored');
  assert.equal(inserts[0].identifier.includes('user'), false, 'userinfo must not be stored');
});

test('given malformed scheme separators with userinfo when stored then no credential remains', () => {
  /**
   * Scenario: a URL with one slash, or no slash, after the scheme is still sanitised.
   * Slice: 79 — identifier sanitising (critical: fail-open on malformed separators, review 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given https:/user:tok@host/x, https:user:tok@host/x and URL text embedded after other text,
   * When storableIdentifier runs on each,
   * Then no stored value contains the credential.
   */
  // -- Given / When / Then --
  for (const input of ['https:/user:tok@host/x', 'https:user:tok@host/x', 'see https://user:tok@host/x']) {
    const stored = storableIdentifier(input);
    assert.equal(stored.includes('tok'), false, `credential leaked for ${input}`);
    assert.equal(stored.includes('user'), false, `userinfo leaked for ${input}`);
  }
});

test('given scoped identifiers and scheme-like text with @ when stored then the scoped name is unchanged and the scheme form is hashed', () => {
  /**
   * Scenario: @scope/pkg stays as-is; a scheme-like identifier with @ is userinfo-shaped and hashed.
   * Slice: 79 — identifier sanitising (fail closed on scheme:…@ without slashes, review 2026-12-03).
   * @contract-shape:bounded-change
   * Outcome anchor: Stored evidence never carries raw secret-looking values
   *
   * Given @scope/pkg, and ssh:git:token@host (no slashes after the scheme),
   * When storableIdentifier runs,
   * Then @scope/pkg is unchanged and the ssh form is a hash without the token.
   */
  // -- Given / When / Then --
  assert.equal(storableIdentifier('@scope/pkg'), '@scope/pkg');
  assert.equal(storableIdentifier('npm:pkg@1.0'), 'npm:pkg@1.0');
  const stored = storableIdentifier('ssh:git:ghp_secret@github.com/o/r');
  assert.match(stored, /^url-redacted:[0-9a-f]{32}$/);
  assert.equal(stored.includes('ghp_secret'), false);
});
