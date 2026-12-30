"""Validate and pin the inputs to an optional local coordinator run."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import dispatch
import team
from team import require


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate JSON key")
    return dict(pairs)


def integer(obj, key, maximum):
    value = obj.get(key)
    require(type(value) is int and 1 <= value <= maximum, f"{key} must be 1..{maximum}")


def executable(via):
    require(via in ("claude", "codex"), "use claude or codex")
    binary = shutil.which(via)
    require(binary, f"{via} is not on PATH")
    return str(Path(binary).absolute())


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.DEVNULL,
                                   timeout=60).decode().strip()


def paths(root, names):
    require(isinstance(names, list) and all(isinstance(n, str) for n in names), "expected file names")
    for name in names:
        require(team.project_path(root, name) == name and not {".git", ".scrum"} & set(Path(name).parts),
                "use normalized project file names outside Git and shared state")
    require(len(set(names)) == len(names), "duplicate file name")
    return names


def output_hashes(root, names):
    result = {}
    for name in paths(root, names):
        path = root / name
        require(not path.is_symlink(), "unsafe output")
        if path.exists():
            require(path.is_file(), "name individual files for isolated edits")
            result.update(team.fingerprints(root, [name]))
        else:
            result[name] = None
    return result


def revision(events, job):
    # Accepting a prerequisite must not invalidate the authorized assignment.
    return next(e["id"] for e in reversed(events) if e.get("task") == job and
                e["action"] in ("assign", "release", *team.CONTROLS))


def load(path):
    config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(isinstance(config, dict), "plan must be an object")
    return config


def preview(root, config, events):
    require(not set(config) - {
        "name", "concurrency", "max_calls", "window_seconds", "timeout_seconds", "budget_cents",
        "claude_call_cents", "unpriced_codex", "routes"}, "unknown plan field")
    team.identifier(config["name"])
    require(type(config.get("unpriced_codex", False)) is bool,
            "unpriced_codex must be boolean")
    for key, maximum in (("concurrency", 8), ("max_calls", 500), ("window_seconds", 86400),
                         ("timeout_seconds", 900)):
        integer(config, key, maximum)
    routes = config["routes"]
    require(isinstance(routes, dict) and 0 < len(routes) <= 100, "specify 1..100 task routes")
    board = team.board(events)
    jobs, binaries, roles = {}, {}, {}
    for job, route in routes.items():
        require(job in board, "unknown task " + job)
        task = board[job]
        require(isinstance(route, dict) and not set(route) - {"via", "include", "peers", "base", "outputs_from"},
                "unknown route field")
        owner = task["owner"]
        peers = route.get("peers", {})
        require(isinstance(peers, dict) and owner not in peers, "invalid peer map")
        for actor, via in [(owner, route["via"]), *peers.items()]:
            if via == "codex":
                require("budget_cents" not in config,
                        f"{job} -> {actor}: Codex has no dollar cap, incompatible with budget_cents")
                require(config.get("unpriced_codex") is True,
                        f"{job} -> {actor}: Codex has no dollar cap, requires explicit unpriced_codex=true")
            roles[actor] = digest(dispatch.role_text(actor))
            binaries[via] = executable(via)
        includes = paths(root, route.get("include", []))
        _, hashes = dispatch.inputs(root, includes)
        outputs = output_hashes(root, task["files"])
        if outputs:
            base = route.get("base", "")
            require(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base) and
                    git(root, "rev-parse", "--verify", base + "^{commit}") == base,
                    "pin an existing full Git commit as base for edits")
            require(Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root,
                    "use the Git project root")
        else:
            require("base" not in route, "base is for edit tasks only")
        # Explicitly selected future handoffs may be sent only after independent acceptance.
        sources = route.get("outputs_from", {})
        require(isinstance(sources, dict), "outputs_from must map files to dependencies")
        for name in paths(root, list(sources)):
            dependency = sources[name]
            require(dependency in task["depends"] and name in board[dependency]["files"]
                    and name not in hashes and name not in outputs, "invalid dependency output")
        jobs[job] = dict(owner=owner, story=task["story"], assignment=task["text"],
                         depends=task["depends"], revision=revision(events, job),
                         inputs=hashes, outputs=outputs)
    if "budget_cents" in config:
        integer(config, "budget_cents", 1000000)
    if "claude" in binaries:
        integer(config, "claude_call_cents", 1000000)
    manifest = dict(root=str(root), config=config, jobs=jobs, order=list(routes), binaries=binaries, roles=roles,
                    worktree_parent=str(root.parent) if any(j["outputs"] for j in jobs.values()) else None)
    return dict(manifest, approval=digest(manifest))


def workspace(root, spec, route):
    """Create a retained, detached checkout. Never switch the user's checkout or delete partial work."""
    require(output_hashes(root, list(spec["outputs"])) == spec["outputs"], "edit paths changed")
    target = Path(tempfile.mkdtemp(prefix=f".{root.name}-scrum-", dir=root.parent)).resolve()
    git(root, "worktree", "add", "--detach", str(target), route["base"])
    require(output_hashes(target, list(spec["outputs"])) == spec["outputs"],
            f"base differs from approved outputs, inspect {target}")
    return str(target)


def context(root, spec, route, board):
    expected = dict(spec["inputs"])
    for name, dependency in route.get("outputs_from", {}).items():
        prior = board[dependency]
        require(prior["state"] == "accepted" and name in prior.get("sha256", {}),
                "dependency has no accepted fingerprint")
        expected[name] = prior["sha256"][name]
    contents, hashes = dispatch.inputs(root, list(expected))
    require(hashes == expected, "inputs changed after approval")
    return contents, hashes
