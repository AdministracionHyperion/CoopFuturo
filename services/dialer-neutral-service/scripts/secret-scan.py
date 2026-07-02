#!/usr/bin/env python3
from __future__ import annotations
import fnmatch
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
FORBIDDEN_NAMES = ['.env', '.env.*', '*.env']
FORBIDDEN_EXTS = {'.pem', '.key', '.crt', '.p12', '.pfx', '.db', '.sqlite', '.sqlite3', '.dump', '.bak', '.backup', '.log', '.wav', '.mp3', '.ogg', '.m4a', '.flac', '.mp4', '.webm'}
TEXT_EXTS = {'.py', '.md', '.txt', '.toml', '.yml', '.yaml', '.json', '.sql', '.ini', '.cfg', '.sh', '.dockerignore', '.gitignore', '.html', '.css', '.js', '.ts', '.tsx', '.jsx', '.csv'}
SKIP_DIRS = {'.git', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', '.local', 'node_modules', 'venv', '.venv', 'dist', 'build', 'coverage'}
SAFE_LITERAL_MARKERS = ('${', '<', '[', 'REDACTED', 'PLACEHOLDER', 'example', 'changeme')
PATTERNS = [
    ('private-key-block', re.compile(r'-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----')),
    ('aws-access-key', re.compile(r'\bAKIA[0-9A-Z]{16}\b')),
    ('github-token', re.compile(r'\bgh[pousr]_[A-Za-z0-9_]{20,}\b')),
    ('openai-key', re.compile(r'\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b')),
    ('google-api-key', re.compile(r'\bAIza[0-9A-Za-z_-]{25,}\b')),
    ('jwt-token', re.compile(r'\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b')),
    ('phone-number-id', re.compile(r'\bphnum_[A-Za-z0-9]{12,}\b')),
    ('agent-id', re.compile(r'\bagent_[A-Za-z0-9]{12,}\b')),
    ('e164-phone', re.compile(r'(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])')),
    ('audio-url', re.compile(r"https?://[^\s\"']*(?:audio|recording|transcript)[^\s\"']*", re.I)),
]
SENSITIVE_LITERAL_ASSIGN = re.compile(r'''(?ix)
\b([A-Z0-9_]*(?:API_KEY|TOKEN|SECRET|PASSWORD|PASSWD|PRIVATE_KEY)[A-Z0-9_]*|api_key|token|secret|password|jwt_secret|admin_password_hash)\b
\s*[:=]\s*
(["'])
([^"'\n]+)
\2
''')
SENSITIVE_YAML_ASSIGN = re.compile(r'''(?im)^
\s*([A-Z0-9_]*(?:API_KEY|TOKEN|SECRET|PASSWORD|PASSWD|PRIVATE_KEY)[A-Z0-9_]*)\s*:\s*(?!\$\{|$)([^#\n]+)
''')
SETENV_LITERAL = re.compile(r'''(?ix)
setenv\(\s*["']([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PRIVATE_KEY)[A-Z0-9_]*)["']\s*,\s*(["'])([^"'\n]+)\2
''')
RAW_TRANSCRIPT = re.compile(r'(?is)"transcript"\s*:\s*\[\s*\{(?=[^\]]*(?:"role"|"speaker"))(?=[^\]]*(?:"text"|"message"|"content"))(?=[^\]]*:[\s]*"(?!<|\[|REDACTED|schema|Optional)[^"]{20,}")[^\]]{80,}\]')

findings = []
for path in ROOT.rglob('*'):
    rel = path.relative_to(ROOT)
    if path.is_dir():
        continue
    if any(part in SKIP_DIRS for part in rel.parts[:-1]):
        continue
    lower_name = path.name.lower()
    if any(fnmatch.fnmatch(lower_name, pat) for pat in FORBIDDEN_NAMES):
        findings.append((str(rel), 'forbidden-env-file', 'filename'))
        continue
    if path.suffix.lower() in FORBIDDEN_EXTS:
        findings.append((str(rel), 'forbidden-file-extension', path.suffix))
        continue
    if path.suffix.lower() not in TEXT_EXTS and path.name not in {'.gitignore', '.dockerignore'}:
        continue
    try:
        text = path.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        continue
    for label, pattern in PATTERNS:
        for m in pattern.finditer(text):
            token = m.group(0)
            if any(marker in token for marker in ('REDACTED', 'PLACEHOLDER')):
                continue
            findings.append((str(rel), label, token[:120]))
    # Schema/source files may describe a transcript field without carrying a raw transcript.
    schema_like = str(rel).endswith('docs/openapi.json') or str(rel).endswith('schemas/webhook_schemas.py')
    if not schema_like and RAW_TRANSCRIPT.search(text):
        findings.append((str(rel), 'raw-transcript-like-json', 'transcript array with message objects'))
    for m in SENSITIVE_LITERAL_ASSIGN.finditer(text):
        value = m.group(3).strip()
        if any(marker in value for marker in SAFE_LITERAL_MARKERS):
            continue
        findings.append((str(rel), 'sensitive-literal-assignment', f'{m.group(1)}=<literal>'))
    for m in SETENV_LITERAL.finditer(text):
        value = m.group(3).strip()
        if any(marker in value for marker in SAFE_LITERAL_MARKERS):
            continue
        findings.append((str(rel), 'sensitive-setenv-literal', f'{m.group(1)}=<literal>'))
    if path.suffix.lower() in {'.yml', '.yaml', '.json'}:
        for m in SENSITIVE_YAML_ASSIGN.finditer(text):
            value = m.group(2).strip().strip('\"\'')
            if not value or value in {'str', 'int', 'float', 'bool', 'Optional[str]'} or any(marker in value for marker in SAFE_LITERAL_MARKERS):
                continue
            findings.append((str(rel), 'sensitive-yaml-assignment', f'{m.group(1)}=<literal>'))

if findings:
    print('SECRET_SCAN_FAILED')
    for rel, label, detail in findings[:200]:
        print(f'{rel}: {label}: {detail}')
    if len(findings) > 200:
        print(f'... {len(findings) - 200} more findings')
    sys.exit(1)
print('SECRET_SCAN_PASSED')
