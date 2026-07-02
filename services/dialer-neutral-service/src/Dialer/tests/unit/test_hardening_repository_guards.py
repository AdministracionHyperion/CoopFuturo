from __future__ import annotations

from pathlib import Path


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def test_no_forbidden_runtime_artifacts_present() -> None:
    root = _repo_root()
    forbidden_names = {
        ".env",
        "audio",
        "transcripts",
        "recordings",
        "dumps",
        "backups",
        "node_modules",
        "venv",
        ".venv",
    }
    forbidden_suffixes = {
        ".pem",
        ".key",
        ".crt",
        ".p12",
        ".pfx",
        ".db",
        ".sqlite",
        ".sqlite3",
        ".dump",
        ".bak",
        ".backup",
        ".log",
        ".wav",
        ".mp3",
        ".ogg",
        ".m4a",
        ".flac",
    }

    findings = []
    for path in root.rglob("*"):
        if ".git" in path.parts:
            continue
        if path.name in forbidden_names or path.suffix.lower() in forbidden_suffixes:
            findings.append(str(path.relative_to(root)))

    assert findings == []


def test_internal_hyperion_route_has_no_elevenlabs_provider_dependency() -> None:
    route_path = (
        _repo_root()
        / "src"
        / "Dialer"
        / "adapters"
        / "primary"
        / "api"
        / "routes"
        / "internal_hyperion.py"
    )
    text = route_path.read_text(encoding="utf-8")

    assert "ElevenLabsCallProvider" not in text
    assert ".initiate_call(" not in text
    assert "outbound-call" not in text


def test_operator_provider_prompts_are_spanish() -> None:
    tools_root = _repo_root() / "src" / "Dialer" / "tools"
    blocked_prompt_fragments = {
        "Enter Twilio",
        "Enter ElevenLabs",
        "Enter NEW ElevenLabs",
        "Enter authorized destination",
        "Approval phrase",
        "Caller authorization phrase",
        "Unexpected behavior",
        "(yes/no)",
        "Type exactly",
    }

    findings = []
    for path in sorted(tools_root.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for fragment in blocked_prompt_fragments:
            if fragment in text:
                findings.append(f"{path.relative_to(_repo_root())}: {fragment}")

    assert findings == []
