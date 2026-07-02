#!/usr/bin/env python3
"""Fail when sanitized exports contain forbidden file or directory artifacts."""

from __future__ import annotations

import fnmatch
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd().resolve()

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
FORBIDDEN_DIRS = {
    "audio",
    "transcripts",
    "recordings",
    "dumps",
    "backups",
    "node_modules",
    "venv",
    ".venv",
}
FORBIDDEN_FILE_PATTERNS = (
    ".env",
    ".env.*",
    "*.env",
    "*.pem",
    "*.key",
    "*.crt",
    "*.p12",
    "*.pfx",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    "*.dump",
    "*.bak",
    "*.backup",
    "*.log",
    "*.wav",
    "*.mp3",
    "*.ogg",
    "*.m4a",
    "*.flac",
)


def _is_within_skipped_dir(path: Path) -> bool:
    return any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts[:-1])


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


findings: list[tuple[str, str]] = []

for path in ROOT.rglob("*"):
    if path == ROOT:
        continue
    rel_parts = path.relative_to(ROOT).parts
    if any(part in SKIP_DIRS for part in rel_parts):
        continue
    name_lower = path.name.lower()
    if path.is_dir():
        if name_lower in FORBIDDEN_DIRS:
            findings.append((_rel(path), "forbidden-directory"))
        continue
    if _is_within_skipped_dir(path):
        continue
    if any(fnmatch.fnmatch(name_lower, pattern) for pattern in FORBIDDEN_FILE_PATTERNS):
        findings.append((_rel(path), "forbidden-file"))

if findings:
    print("PROHIBITED_FILE_SCAN_FAILED")
    for rel_path, label in findings[:200]:
        print(f"{rel_path}: {label}")
    if len(findings) > 200:
        print(f"... {len(findings) - 200} more findings")
    sys.exit(1)

print("PROHIBITED_FILE_SCAN_PASSED")
