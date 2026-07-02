#!/usr/bin/env python3
"""Fail on real-looking provider, secret, phone, audio and transcript artifacts."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Pattern

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd().resolve()

TEXT_EXTS = {
    ".py",
    ".md",
    ".txt",
    ".toml",
    ".yml",
    ".yaml",
    ".json",
    ".sql",
    ".ini",
    ".cfg",
    ".sh",
    ".dockerignore",
    ".gitignore",
    ".html",
    ".css",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".csv",
}
SKIP_DIRS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".local",
    "node_modules",
    "venv",
    ".venv",
    "dist",
    "build",
    "coverage",
}
SAFE_VALUE_MARKERS = (
    "${",
    "<",
    "[",
    "REDACTED",
    "PLACEHOLDER",
    "example",
    "example.invalid",
    "changeme",
)
SCANNER_PATHS = {
    "scripts/secret-scan.py",
    "scripts/dangerous-pattern-scan.py",
}
TEST_FIXTURE_PATHS = {
    "src/Dialer/tests/fixtures/safe_test_values.py",
}


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _is_text_file(path: Path) -> bool:
    return path.suffix.lower() in TEXT_EXTS or path.name in {".gitignore", ".dockerignore"}


def _safe_value(value: str) -> bool:
    return not value.strip() or any(marker in value for marker in SAFE_VALUE_MARKERS)


def _add_finding(findings: list[tuple[str, str]], path: Path, label: str) -> None:
    findings.append((_rel(path), label))


KNOWN_SECRET_ASSIGNMENT = re.compile(
    r"""(?mx)
    ^\s*
    (ELEVENLABS_API_KEY|DEMO_API_KEY|AUTH_JWT_SECRET|SIP_PASSWORD|DB_PASSWORD|
     GOOGLE_CLOUD_PRIVATE_KEY)
    \s*[:=]\s*
    (?P<value>[^#\n]+)
    """
)
SENSITIVE_LITERAL_ASSIGNMENT = re.compile(
    r"""(?ix)
    \b([A-Z0-9_]*(?:API_KEY|TOKEN|SECRET|PASSWORD|PASSWD|PRIVATE_KEY)[A-Z0-9_]*|
       api_key|token|secret|password|jwt_secret|admin_password_hash)
    \b
    \s*[:=]\s*
    (?P<quote>["'])
    (?P<value>[^"'\n]+)
    (?P=quote)
    """
)
AUDIO_FIELD_URL = re.compile(
    r"""(?ix)
    \b(audio_url|audioUrl|recordingUrl)\b
    \s*[:=]\s*
    (?P<quote>["'])
    (?P<value>https?://[^"'\s]+)
    (?P=quote)
    """
)
RAW_TRANSCRIPT = re.compile(
    r"""(?is)
    ["']transcript["']\s*:\s*\[
    \s*\{(?=[^\]]*(?:["']role["']|["']speaker["']))
    (?=[^\]]*(?:["']text["']|["']message["']|["']content["']))
    (?=[^\]]*:\s*["'](?!<|\[|REDACTED|schema|Optional)[^"']{20,}["'])
    [^\]]{80,}\]
    """
)
PATTERNS: tuple[tuple[str, Pattern[str]], ...] = (
    ("private-key-block", re.compile(r"-{5}BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-{5}")),
    ("phone-number-id", re.compile(r"\bphnum_[A-Za-z0-9]{12,}\b")),
    ("agent-id", re.compile(r"\bagent_[A-Za-z0-9]{12,}\b")),
    ("e164-phone", re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")),
)

findings: list[tuple[str, str]] = []

for path in ROOT.rglob("*"):
    if not path.is_file():
        continue
    rel_path = _rel(path)
    if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts[:-1]):
        continue
    if not _is_text_file(path):
        continue
    text = path.read_text(encoding="utf-8", errors="ignore")

    for match in KNOWN_SECRET_ASSIGNMENT.finditer(text):
        if rel_path in SCANNER_PATHS:
            continue
        if not _safe_value(match.group("value").strip().strip("\"'")):
            _add_finding(findings, path, "known-secret-assignment")

    for match in SENSITIVE_LITERAL_ASSIGNMENT.finditer(text):
        if rel_path in SCANNER_PATHS:
            continue
        if not _safe_value(match.group("value")):
            _add_finding(findings, path, "sensitive-literal-assignment")

    for match in AUDIO_FIELD_URL.finditer(text):
        if not _safe_value(match.group("value")):
            _add_finding(findings, path, "real-audio-url")

    if rel_path not in {"src/Dialer/adapters/primary/api/schemas/webhook_schemas.py"}:
        if RAW_TRANSCRIPT.search(text):
            _add_finding(findings, path, "raw-transcript-like-json")

    for label, pattern in PATTERNS:
        for match in pattern.finditer(text):
            token = match.group(0)
            if rel_path in SCANNER_PATHS:
                continue
            if label == "e164-phone" and rel_path in TEST_FIXTURE_PATHS:
                continue
            if _safe_value(token):
                continue
            _add_finding(findings, path, label)
            break

if findings:
    print("DANGEROUS_PATTERN_SCAN_FAILED")
    for rel_path, label in findings[:200]:
        print(f"{rel_path}: {label}")
    if len(findings) > 200:
        print(f"... {len(findings) - 200} more findings")
    sys.exit(1)

print("DANGEROUS_PATTERN_SCAN_PASSED")
