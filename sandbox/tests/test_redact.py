"""Scenario: secret-looking values are masked before evidence is stored.

Slice: evidence redaction (open-item follow-up to the anon-exposure review).
@contract-shape:pure-function
Outcome anchor: Stored evidence never carries raw secret-looking values

The fake credentials are split across string literals so gitleaks does not
flag this file. The redacted text still contains the joined value at runtime.
"""

import pytest
import redact

FAKE_KEY = "sk-" + "live-4f2b9abcdef"
FAKE_TOKEN = "abc.def." + "ghi"
FAKE_ROW_KEY = "sk-" + "test-12345678"


def test_given_api_key_in_snippet_when_redacted_then_value_is_masked() -> None:
    """Scenario: an API key assignment in a snippet is masked.

    Slice: 79 evidence redaction (baseline rule).
    @contract-shape:pure-function
    """
    ### Given
    snippet = 'API_KEY = "' + FAKE_KEY + '"'

    ### When
    out = redact.redact_secrets(snippet)

    ### Then
    assert FAKE_KEY not in out
    assert "REDACTED" in out


def test_given_bearer_token_in_console_when_redacted_then_token_is_masked() -> None:
    """Scenario: a Bearer token in console output is masked.

    Slice: 79 evidence redaction (baseline rule).
    @contract-shape:pure-function
    """
    ### Given
    console = "curl -H 'Authorization: Bearer " + FAKE_TOKEN + "' https://x"

    ### When
    out = redact.redact_secrets(console)

    ### Then
    assert FAKE_TOKEN not in out
    assert "Bearer [REDACTED]" in out


def test_given_plain_text_when_redacted_then_text_is_unchanged() -> None:
    """Scenario: text with no secret-looking values is returned unchanged.

    Slice: 79 evidence redaction (negative control).
    @contract-shape:pure-function
    """
    ### Given
    text = "subprocess.run(ls, shell=True)"

    ### When / Then
    assert redact.redact_secrets(text) == text


def test_given_row_with_evidence_when_redacted_then_only_evidence_fields_change() -> None:
    """Scenario: redact_row masks evidence fields and leaves the rest of the row alone.

    Slice: 79 write-path helper (redact_row).
    @contract-shape:pure-function
    """
    ### Given
    snippet = 'token="' + FAKE_ROW_KEY + '"'
    row = {"snippet": snippet, "scanner_source": "Snyk", "severity": "red"}

    ### When
    out = redact.redact_row(row)

    ### Then
    assert FAKE_ROW_KEY not in out["snippet"]
    assert out["scanner_source"] == "Snyk"
    assert out["severity"] == "red"
    assert row["snippet"] == snippet  # input not mutated


def test_given_api_key_assignment_when_redacted_then_value_is_masked() -> None:
    """Scenario: an api_key assignment in evidence is masked.

    Slice: evidence redaction (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    value = "abc" + "def123456"
    text = 'api_key = "' + value + '"'

    ### When
    out = redact.redact_secrets(text)

    ### Then
    assert value not in out
    assert "api_key=[REDACTED]" in out


def test_given_github_aws_live_key_and_password_when_redacted_then_each_value_becomes_its_placeholder() -> (
    None
):
    """Scenario: common credential formats in evidence are replaced by placeholders.

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    cases = [
        ("gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4", "[REDACTED_TOKEN]"),
        ("AKIA" + "IOSFODNN7EXAMPLE", "[REDACTED_TOKEN]"),
        ("sk" + "_live_" + "abcdef12345678", "[REDACTED_KEY]"),
        ("pass" + "word=" + "hunter2secret", "password=[REDACTED]"),
    ]

    ### When / Then
    for raw, placeholder in cases:
        assert redact.redact_secrets(f"before {raw} after") == f"before {placeholder} after"


def test_given_quoted_multi_word_api_key_and_password_when_redacted_then_whole_value_is_masked() -> (
    None
):
    """Scenario: a quoted value with spaces is masked to its closing quote.

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    text = 'api_key = "alpha' + ' beta gamma" and password: "one' + ' two three"'

    ### When
    out = redact.redact_secrets(text)

    ### Then
    for word in ("alpha", "beta", "gamma", "one", "two", "three"):
        assert word not in out, word


def test_given_unterminated_quote_with_spaces_when_redacted_then_rest_of_line_is_masked() -> None:
    """Scenario: a password with no closing quote is masked to the end of its line.

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    text = 'password="correct horse battery'

    ### When / Then
    assert redact.redact_secrets(text) == "password=[REDACTED]"


def test_given_api_key_spanning_newline_when_redacted_then_whole_value_is_masked() -> None:
    """Scenario: a quoted value that spans lines is masked in full.

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    text = 'api_key="sk-part1\nsecret2"'

    ### When / Then
    assert redact.redact_secrets(text) == "api_key=[REDACTED]"


def test_given_key_after_non_ascii_letter_when_redacted_then_letter_is_kept_and_key_masked() -> (
    None
):
    """Scenario: ASCII word boundaries mask a key after a non-ASCII letter, pinned to the sandbox expectation (CLI counterpart in cli/test/evidenceVerify.test.js).

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    text = "\u00e9sk-ant-" + "abcdefgh" + "12345678"

    ### When / Then
    assert redact.redact_secrets(text) == "\u00e9[REDACTED_KEY]"


def test_given_non_breaking_space_after_password_label_when_redacted_then_quoted_value_is_masked() -> (
    None
):
    """Scenario: Unicode whitespace after a label is matched by the sandbox (CLI counterpart in cli/test/evidenceVerify.test.js).

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    text = 'password:\u00a0"correct horse"'

    ### When / Then
    assert redact.redact_secrets(text) == "password=[REDACTED]"


def test_given_byte_order_mark_as_separator_when_redacted_then_bearer_and_password_are_masked() -> (
    None
):
    """Scenario: a zero-width no-break space counts as whitespace in the sandbox (CLI counterpart in cli/test/evidenceVerify.test.js).

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets("Bearer\ufefftok") == "Bearer [REDACTED]"
    assert redact.redact_secrets('password:\ufeff"correct horse"') == "password=[REDACTED]"


def test_given_control_and_zero_width_separators_when_redacted_then_bearer_tokens_are_masked() -> (
    None
):
    """Scenario: NEL, unit-separator and zero-width-space characters separate a Bearer token as whitespace.

    Slice: stored-evidence masking (PR #212 review follow-up).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets("Bearer\x85tok") == "Bearer [REDACTED]"
    assert redact.redact_secrets("Bearer\x1ftok") == "Bearer [REDACTED]"
    assert redact.redact_secrets("Bearer\u200btok") == "Bearer [REDACTED]"


JWT = "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxMjMifQ" + "." + "c2lnbmF0dXJlMTIz"
CF_BODY = "a1B2c3D4e5F6g7H8i9J0" * 2
FAKE_NETLIFY = "abcdefghijklmnop" + "12345"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (JWT, "[REDACTED]"),
        ("auth=" + JWT + " end", "auth=[REDACTED] end"),
        ("x-auth-" + JWT, "x-auth-[REDACTED]"),
        ("jwt_" + JWT, "jwt_[REDACTED]"),
    ],
    ids=["plain", "after-equals", "after-dash", "after-underscore"],
)
def test_given_jwt_in_any_position_when_redacted_then_token_is_masked(
    text: str, expected: str
) -> None:
    """Scenario: a JWT is masked wherever it appears in scanned text.

    Slice: 79 security hardening (GWT-62.1).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets(text) == expected


@pytest.mark.parametrize(
    "scheme_and_creds",
    [
        "postgresql://" + "app:hunter" + "2@db.internal:5432/app",
        "postgres://" + "app:pw" + "@db/x",
        "mysql://" + "root:r00t" + "@127.0.0.1/shop",
        "mariadb://" + "u:p" + "@db/x",
        "mongodb+srv://" + "svc:pw" + "@cluster0.example.net/prod",
        "redis://" + ":pw" + "@cache:6379/0",
        "amqp://" + "guest:g" + "@broker/vhost",
    ],
)
def test_given_connection_uri_when_redacted_then_whole_uri_is_masked(scheme_and_creds: str) -> None:
    """Scenario: connection strings with embedded credentials are masked in full.

    Slice: 79 security hardening (GWT-62.2).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets(f"dsn={scheme_and_creds} end") == "dsn=[REDACTED] end"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("token cfut_" + CF_BODY + "k1l2m3 end", "token [REDACTED] end"),
        ("token cfat_" + CF_BODY + "k1l2m3 end", "token [REDACTED] end"),
        ("token cfk_" + CF_BODY + "k1l2m3 end", "token [REDACTED] end"),
        ("token FlyV1 fm2_AbCdEf0123456789XyZ end", "token [REDACTED] end"),
        ("token fo1_AbCdEf0123456789XyZ0123 end", "token [REDACTED] end"),
        (
            "deploy NETLIFY_AUTH_TOKEN=" + FAKE_NETLIFY + " end",
            "deploy netlify_token=[REDACTED] end",
        ),
        (
            "deploy DEPLOY_NETLIFY_AUTH_TOKEN=" + FAKE_NETLIFY + " end",
            "deploy DEPLOY_netlify_token=[REDACTED] end",
        ),
        ("tag X_fm2_AbCdEf0123456789XyZ end", "tag X_[REDACTED] end"),
        ("tag X_cfut_" + CF_BODY + "k1l2m3 end", "tag X_[REDACTED] end"),
    ],
    ids=[
        "cf-user",
        "cf-account",
        "cf-global",
        "fly-fm2",
        "fly-fo1",
        "netlify-labelled",
        "netlify-underscore-prefix",
        "fly-underscore-prefix",
        "cf-underscore-prefix",
    ],
)
def test_given_service_token_in_amended_format_when_redacted_then_token_is_masked(
    text: str, expected: str
) -> None:
    """Scenario: service tokens in the amended formats are masked (fo1_ kept by operator decision); a labelled Netlify value keeps only its label name.

    Slice: 79 security hardening (GWT-62.3, amended).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("tag X_ghp_" + "a" * 36 + " end", "tag X_[REDACTED_TOKEN] end"),
        ("tag KEY_sk_live_" + "a" * 12 + " end", "tag KEY_[REDACTED_KEY] end"),
        ("tag X_AKIA" + "A" * 16 + " end", "tag X_[REDACTED_TOKEN] end"),
        ("tag ghp_" + "a" * 36 + "_end", "tag [REDACTED_TOKEN]_end"),
        ("tag AKIA" + "A" * 16 + "_x", "tag [REDACTED_TOKEN]_x"),
        ("tag tokenghp_" + "a" * 36 + " end", "tag token[REDACTED_TOKEN] end"),
        ("tag keyAKIA" + "A" * 16 + " end", "tag key[REDACTED_TOKEN] end"),
        ("tag x" + JWT + " end", "tag x[REDACTED] end"),
        ("tag dbxpostgres://u:p@h/x end", "tag dbx[REDACTED] end"),
        ("tag postgresql+psycopg2://u:p@h/x end", "tag [REDACTED] end"),
    ],
    ids=[
        "github-underscore-prefix",
        "stripe-style-underscore-prefix",
        "aws-underscore-prefix",
        "github-underscore-suffix",
        "aws-underscore-suffix",
        "github-glued-to-word",
        "aws-glued-to-word",
        "jwt-glued-to-word",
        "db-uri-glued-to-word",
        "db-uri-driver-suffix",
    ],
)
def test_given_token_attached_to_text_when_redacted_then_token_is_masked(
    text: str, expected: str
) -> None:
    """Scenario: tokens are masked when glued to a word or joined by an underscore.

    Covers GitHub, live-key and AWS tokens (GWT-62.3, underscore boundary) and the
    JWT and DB-URI glued clauses (GWT-62.1 and GWT-62.2).

    Slice: 79 security hardening (GWT-62.1, 62.2, 62.3).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "commit 3f786850e387550fdab836ed7e6dc881de23001b imports pkg.sub.module",
        "release v1.0-release-20241231 shipped",
        "token cfut_" + CF_BODY[:39] + " end",
        "token " + CF_BODY + " end",
        "token abcdefghijklmnop12345 end",
        "apiKey=abcdefghijk",
        "paſsword=hunter2value",
    ],
    ids=[
        "git-sha-and-dotted",
        "v1-release",
        "cf-39-chars",
        "cf-legacy-unprefixed",
        "netlify-unlabelled",
        "kelvin-lookalike-key-ascii-only",
        "long-s-lookalike-password-ascii-only-parked-2026-11-24",
    ],
)
def test_given_shape_outside_the_rules_when_redacted_then_text_is_unchanged(text: str) -> None:
    """Scenario: hashes, release identifiers, short or legacy Cloudflare strings and unlabelled Netlify tokens are left unchanged.

    Known limit, not a fix: matching is ASCII-only, so a password label spelt with a lookalike letter (long s, Kelvin sign) is NOT masked. Parked by the operator (DECISIONS 2026-11-24, ASCII-only matching).

    Slice: 79 security hardening (GWT-62.3 negatives, amended).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets(text) == text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("\u00e9NETLIFY_AUTH_TOKEN=" + FAKE_NETLIFY, "\u00e9netlify_token=[REDACTED]"),
        (
            "dsn=postgresql://app:pw@h/x\u00a0end FlyV1\u00a0fm2_AbCdEf0123456789XyZ",
            "dsn=[REDACTED]\u00a0end [REDACTED]",
        ),
    ],
    ids=["non-ascii-before-label", "nbsp-separators"],
)
def test_given_unicode_boundary_and_spacing_when_redacted_then_masking_is_pinned(
    text: str, expected: str
) -> None:
    """Scenario: non-ASCII letters and Unicode spaces are masked to the pinned sandbox expectation (CLI counterpart in cli/test/evidenceVerify.test.js).

    Slice: 79 security hardening (review follow-up, parity).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets(text) == expected


def test_given_jwt_in_evidence_row_when_redact_row_then_snippet_is_masked() -> None:
    """Scenario: a JWT in an evidence row's snippet is masked by the write-path helper.

    Slice: 79 security hardening (GWT-62.1, write path).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    row = {"snippet": "auth=" + JWT, "scanner_source": "Snyk"}

    ### When
    out = redact.redact_row(row)

    ### Then
    assert out["snippet"] == "auth=[REDACTED]"
    assert out["scanner_source"] == "Snyk"


def test_given_adversarial_jwt_like_run_when_redacted_then_it_finishes_quickly() -> None:
    """Scenario: a long run of JWT-like fragments is scanned within a bounded time (each failed start skips its character run, so total cost is linear).

    Slice: 79 security hardening (review follow-up, JWT rule).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    import time

    ### Given
    text = "eyJ-" * 5000
    dotted = ("eyJ" + "a" * 50 + ".") * 400

    ### When
    started = time.perf_counter()
    redact.redact_secrets(text)
    redact.redact_secrets(dotted)
    elapsed = time.perf_counter() - started

    ### Then
    assert elapsed < 2.0, f"redaction took {elapsed:.2f}s"


# ---------------------------------------------------------------------------
# Boundary and contract cases (slice 79 AT-completeness follow-up)
# ---------------------------------------------------------------------------

JWT_TEST_SIZE = 2048  # test-input size only; the scanner has no cap
CF_USER_TOKEN_MIN = 40  # documented Cloudflare body length (GWT-62.3)


def test_given_empty_text_when_redacted_then_empty_text_is_returned() -> None:
    """Scenario: empty evidence passes through unchanged.

    Slice: 79 boundary coverage (empty input).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets("") == ""


def test_given_cloudflare_token_at_minimum_length_when_redacted_then_masked() -> None:
    """Scenario: a prefixed Cloudflare token with exactly 40 body characters is masked.

    Slice: 79 boundary coverage (GWT-62.3 lower bound).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    token = "cfut_" + CF_BODY[:CF_USER_TOKEN_MIN]

    ### When
    out = redact.redact_secrets("token " + token + " end")

    ### Then
    assert out == "token [REDACTED] end"


def test_given_jwt_segment_at_test_input_size_when_redacted_then_masked() -> None:
    """Scenario: a JWT with a 2048-character segment is masked.

    Slice: 79 boundary coverage (oversized-input boundary; the scanner has no cap).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    token = "eyJ" + "a" * JWT_TEST_SIZE + ".abcde.fghij"

    ### When
    out = redact.redact_secrets("x " + token + " y")

    ### Then
    assert out == "x [REDACTED] y"


@pytest.mark.parametrize(
    "token",
    [
        "eyJ" + "a" * (JWT_TEST_SIZE + 1) + ".abcde.fghij",
        "eyJaaaaa.abcde." + "b" * (JWT_TEST_SIZE + 1),
    ],
    ids=["header-over-size", "signature-over-size"],
)
def test_given_jwt_segment_over_test_input_size_when_redacted_then_masked_in_full(
    token: str,
) -> None:
    """Scenario: a JWT with an oversized segment is masked in full, never partly.

    Slice: 79 fail-closed decision (operator 2026-12-03). This replaces the 2026-11-24
    residual-risk pin. The scan is linear, so no length cap is needed for safety.
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets("x " + token + " y") == "x [REDACTED] y"


def test_given_two_secrets_in_one_text_when_redacted_then_both_are_masked() -> None:
    """Scenario: several secrets in one snippet are all masked, not just the first.

    Slice: 79 boundary coverage (many-cardinality, C3).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    github_token = "ghp_" + "a" * 36
    text = 'API_KEY="' + FAKE_KEY + '" and ' + github_token + " end"

    ### When
    out = redact.redact_secrets(text)

    ### Then
    assert FAKE_KEY not in out
    assert github_token not in out
    assert out.count("REDACTED") == 2  # noqa: PLR2004


def test_given_redacted_text_when_redacted_again_then_output_is_unchanged() -> None:
    """Scenario: redaction is idempotent, so re-running it on stored evidence changes nothing.

    Slice: 79 boundary coverage (idempotency, C4a).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given
    text = 'API_KEY="' + FAKE_KEY + '" and ghp_' + "a" * 36 + " and " + FAKE_TOKEN

    ### When
    once = redact.redact_secrets(text)
    twice = redact.redact_secrets(once)

    ### Then
    assert twice == once


def test_given_non_string_when_redacted_then_type_error_is_raised() -> None:
    """Scenario: redact_secrets refuses non-string input with a TypeError.

    Slice: 79 input contract (operator decision 2026-12-03). redact_row keeps non-string
    fields untouched; this is the lower-level function's contract.
    @contract-shape:pure-function
    Outcome anchor: Invalid input fails loudly instead of passing through unredacted
    """
    ### Given / When / Then
    with pytest.raises(TypeError, match="expects str"):
        redact.redact_secrets(None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("eyJhbGciOiJIUzI1NiJ9.e30.c2ln", "[REDACTED]"),
        ("x eyJhbGciOiJub25lIn0.e30. y", "x [REDACTED] y"),
        ("eyJhbGciOiJIUzI1NiJ9.x.c2ln", "[REDACTED]"),
    ],
    ids=["short-payload-signed", "unsigned-empty-signature", "one-char-payload"],
)
def test_given_jwt_with_one_char_segment_when_redacted_then_masked(
    text: str, expected: str
) -> None:
    """Scenario: a JWT with a one-character payload or empty signature is replaced exactly.

    Slice: 79 fail-closed decision, segment minimum lowered to 1 (operator 2026-12-03).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets(text) == expected


def test_given_eyj_prose_without_jwt_shape_when_redacted_then_unchanged() -> None:
    """Scenario: the bare prefix 'eyJ' followed by dots, with no segment content, is not masked.

    Slice: 79 fail-closed decision (negative control for the 1-character minimum).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets("eyJ.x.y") == "eyJ.x.y"


@pytest.mark.parametrize(
    "token",
    [
        "eyJ" + "a" * 65536 + ".abcde.fghij",
        "eyJhbGciOiJIUzI1NiJ9." + "a" * 65536 + ".fghij",
        "eyJhbGciOiJIUzI1NiJ9.abcde." + "b" * 65536,
    ],
    ids=["header-64kib", "payload-64kib", "signature-64kib"],
)
def test_given_jwt_segment_of_64_kib_when_redacted_then_masked_in_full(token: str) -> None:
    """Scenario: a 64 KiB header, payload or signature is masked in full (no hidden cap in any segment).

    Slice: 79 fail-closed decision (operator 2026-12-03).
    @contract-shape:pure-function
    Outcome anchor: Stored evidence never carries raw secret-looking values
    """
    ### Given / When / Then
    assert redact.redact_secrets("x " + token + " y") == "x [REDACTED] y"
