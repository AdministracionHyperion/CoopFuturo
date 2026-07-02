"""Policy for safe secret reference names.

This module rejects real-looking secret values. It validates only reference
names; it never resolves or loads a secret.
"""

from __future__ import annotations

import re


SAFE_REF_NAME_RE = re.compile(
    r"^(?:[A-Za-z0-9][A-Za-z0-9_./:-]{1,255}|<[A-Z0-9_]{3,128}>)$"
)
_API_KEY_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:sk|xi)[_-][A-Za-z0-9_:-]{12,}\b",
    re.I,
)
_WEBHOOK_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:whsec|webhooksecret|hooksecret)_[A-Za-z0-9_:-]{12,}\b",
    re.I,
)
_DB_URL_RE = re.compile(r"\b(?:postgres|postgresql)://", re.I)
_PRIVATE_KEY_RE = re.compile(
    r"-{5}BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-{5}",
    re.I,
)
_E164_PHONE_RE = re.compile(r"(?<![A-Za-z0-9.])\+\d[\d\s().-]{7,}\d(?![\w.])")
_REAL_AGENT_ID_RE = re.compile(r"(?<![A-Za-z0-9])agent_[A-Za-z0-9_]{12,}\b")
_REAL_NUMBER_ID_RE = re.compile(r"(?<![A-Za-z0-9])phnum_[A-Za-z0-9_]{12,}\b")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\.")
TEST_ONLY_MARKER = "TEST_ONLY"


class SecretRefPolicyViolation(ValueError):
    """Raised when a ref name looks like a real secret or provider value."""


def validate_secret_ref_name(name: str) -> str:
    ref = str(name or "").strip()
    if not ref:
        raise SecretRefPolicyViolation("secret ref name is required")
    if not SAFE_REF_NAME_RE.fullmatch(ref):
        raise SecretRefPolicyViolation("secret ref name contains unsafe characters")
    if _contains_secret_material(ref):
        raise SecretRefPolicyViolation("secret ref name contains secret-like material")
    return ref


def validate_synthetic_test_material(value: str) -> str:
    material = str(value or "").strip()
    if not material:
        raise SecretRefPolicyViolation("synthetic test material is required")
    if TEST_ONLY_MARKER not in material:
        raise SecretRefPolicyViolation("synthetic test material must be TEST_ONLY")
    if any(char in material for char in ("\n", "\r")):
        raise SecretRefPolicyViolation("synthetic test material is not single-line")
    if _contains_secret_material(material):
        raise SecretRefPolicyViolation("synthetic test material looks real")
    return material


def _contains_secret_material(value: str) -> bool:
    return any(
        pattern.search(value)
        for pattern in (
            _API_KEY_TOKEN_RE,
            _WEBHOOK_TOKEN_RE,
            _DB_URL_RE,
            _PRIVATE_KEY_RE,
            _E164_PHONE_RE,
            _REAL_AGENT_ID_RE,
            _REAL_NUMBER_ID_RE,
            _JWT_RE,
        )
    )
