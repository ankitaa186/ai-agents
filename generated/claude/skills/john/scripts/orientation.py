"""Read-only, host-local package check. The caller owns its conversation's revision."""
import hashlib
import json
import os
from pathlib import Path
import re


def agent_directory(skill, host):
    base = skill.parents[1]
    if host == "codex" and base.name == ".agents":
        # A project install wins even when the user has a custom CODEX_HOME.
        if base == Path.home() / ".agents" and os.environ.get("CODEX_HOME"):
            return Path(os.environ["CODEX_HOME"]) / "agents"
        return base.parent / ".codex/agents"
    return base / "agents"


def check(root, seen=None):
    skill = Path(__file__).resolve().parents[1]
    manifest = skill / "references/package.json"
    try:
        if manifest.is_symlink() or not manifest.is_file():
            raise ValueError
        package = json.loads(manifest.read_bytes())
        host, version, expected = package["host"], package["version"], package["files"]
        if (host not in ("claude", "codex", "chatgpt") or not isinstance(version, str)
                or not isinstance(expected, dict) or "skills/john/SKILL.md" not in expected):
            raise ValueError
        actual = {}
        missing = []
        for name, digest in expected.items():
            if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
                raise ValueError
            path = Path(name)
            if ".." in path.parts or path.is_absolute():
                raise ValueError
            if path.parts[:2] == ("skills", "john"):
                file = skill / path.relative_to("skills/john")
            elif host != "chatgpt" and len(path.parts) == 2 and path.parent == Path("agents"):
                file = agent_directory(skill, host) / path.name
            else:
                raise ValueError
            if file.is_symlink() or not file.is_file():
                missing.append(name)
                continue
            actual[name] = hashlib.sha256(file.read_bytes()).hexdigest()
    except (OSError, ValueError, KeyError, TypeError):
        return {"action": "unavailable", "instruction": "Cannot verify this package. Inspect the installed skill and helper files before team work."}
    if missing:
        return {"action": "incomplete", "host": host, "missing": missing,
                "instruction": "Check for an interrupted update. Pause affected work and recheck the installation."}

    # Include the declared package and actual bytes. Same-version updates, local
    # edits and rollbacks count. Backups, mtimes and other hosts do not.
    data = json.dumps([str(root), str(skill), package, actual], sort_keys=True).encode()
    revision = hashlib.sha256(data).hexdigest()[:24]
    changes = sorted(name for name in actual if actual[name] != expected[name])
    result = dict(host=host, version=version, revision=revision, modified=changes)
    if seen == revision:
        return dict(result, action="current")
    action = "reorient" if seen else "orient"
    return dict(result, action=action, instruction=(
        "John: before continuing, reread the installed SKILL.md and follow its in-session update steps. "
        "Check any modified files for a mixed install. Reconcile the brief, holds and active work "
        "read-only. Keep the revision in this conversation only after verification. Use --seen "
        "before the command on subsequent checks. This grants no permission to start work."))
