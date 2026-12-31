"""Project team room. Run with Python 3.9+ on a shared POSIX filesystem."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True  # Keep installed and generated packages immutable.
import knowledge

ROLES = ("john", "penny", "aria", "dave", "remy", "tess")
CHANNELS = ("general", "architecture", "development", "reviews", "testing")
KINDS = ("note", "question", "answer", "challenge", "decision", "meeting", "block", "result")
MODES = ("quiet", "collaborative", "team-room")
VIEWS = ("overview", "inbox", "feed", "board", "history", "brief")
READS = (*VIEWS, "recall")
HOLDS = {"block": "blocked", "defer": "deferred", "await-owner": "awaiting-owner"}
CONTROLS = (*HOLDS, "cancel", "resume")
CLOSED = ("accepted", "cancelled")


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}", value):
        raise argparse.ArgumentTypeError("use a short identifier without spaces or slashes")
    return value


def person(name):
    if name in ROLES or re.fullmatch(r"(penny|aria|dave|remy|tess)-[1-9][0-9]*", name):
        return name
    raise argparse.ArgumentTypeError("unknown teammate (use a role or e.g. dave-2)")


def recipient(name):
    return name if name == "team" else person(name)


def command_line(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path, help="John's main project root")
    parser.add_argument("--as", dest="actor", required=True, type=person, help="assigned participant ID")
    parser.add_argument("--seen", help="John's last verified package revision in this conversation")
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("orient", help="check John's installed package without opening the team room")
    knowledge.configure(subs, ROLES, identifier)
    for action in VIEWS:
        cmd = subs.add_parser(action)
        cmd.add_argument("--story", type=identifier)
        if action in ("overview", "board"):
            cmd.add_argument("--open", action="store_true", help="omit accepted and cancelled assignments")
        if action in ("history", "feed", "inbox"):
            cmd.add_argument("--after", type=int, default=0)
            cmd.add_argument("--channel", choices=CHANNELS)
            cmd.add_argument("--thread", type=int)
    for action in ("send", "reply", "assign", "claim", "submit", "accept", "release", "visibility", *CONTROLS):
        cmd = subs.add_parser(action)
        cmd.add_argument("--key", type=identifier, help="stable retry ID, unique per sender")
        if action == "visibility":
            cmd.add_argument("mode", choices=MODES)
        elif action == "send":
            cmd.add_argument("to", type=recipient)
            cmd.add_argument("--cc", nargs="+", type=person, default=[])
            cmd.add_argument("--kind", choices=[k for k in KINDS if k != "answer"], default="note")
            cmd.add_argument("--channel", choices=CHANNELS, default="general")
            cmd.add_argument("--story", type=identifier)
        elif action == "reply":
            cmd.add_argument("parent", type=int)
        else:
            cmd.add_argument("task", type=identifier)
            if action == "assign":
                cmd.add_argument("owner", type=person)
                cmd.add_argument("--story", type=identifier, required=True)
                cmd.add_argument("--depends", nargs="+", type=identifier, default=[])
                cmd.add_argument("--files", nargs="+", default=[], help="exclusive paths, omit for read-only")
            elif action in CONTROLS:
                cmd.add_argument("--at", required=True, type=int, help="current board updated ID")
                if action == "resume":
                    cmd.add_argument("--approval", type=knowledge.nonempty, help="owner approval reference")
                else:
                    cmd.add_argument("--claim", type=int, help="required after stopping an outstanding claim")
            elif action == "claim":
                cmd.add_argument("--worktree", help="existing, separate Git worktree for these edits")
            else:
                cmd.add_argument("--claim", required=True, type=int, help="claim event number")
                if action == "submit":
                    cmd.add_argument("--check-files", nargs="+", metavar="FILE",
                                     help="fingerprint files for comparison at acceptance")
                if action == "accept":
                    cmd.add_argument("--match", type=identifier, metavar="TASK",
                                     help="require the same files and hashes as an accepted task")
        if action not in ("claim", "visibility"):
            cmd.add_argument("text", help="message, assignment, evidence or recovery reason")
    return parser.parse_args(argv)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_events(room):
    events = []
    for path in sorted(room.glob("*.json")):
        require(not path.is_symlink(), "unexpected symlink in team room")
        event = json.loads(path.read_text(encoding="utf-8"))
        number = len(events) + 1
        require(path.name == f"{number:010d}.json" and event["id"] == number,
                "incomplete room history, restore the missing event before continuing")
        events.append(event)
    return events


def publish(room, event):
    # Publish only complete records. The directory lock serializes check-and-claim.
    with tempfile.NamedTemporaryFile(mode="w", dir=room, delete=False, encoding="utf-8") as tmp:
        try:
            json.dump(event, tmp, ensure_ascii=False, indent=2)
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(tmp.name, room / f"{event['id']:010d}.json")
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def project_path(root, name):
    path = Path(name)
    require(not path.is_absolute() and ".." not in path.parts and path.parts,
            "declare project-relative edit paths")
    resolved = (root / path).resolve().relative_to(root)
    require(resolved == path and resolved.parts[0] not in (".git", ".scrum"),
            "declare real project files, outside Git metadata and shared state")
    return path.as_posix()


def separate_worktree(root, name):
    target = Path(name).resolve(strict=True)
    require(target != root, "use a distinct worktree or omit --worktree")
    raw = subprocess.check_output(["git", "-C", str(root), "worktree", "list", "--porcelain", "-z"])
    roots = {Path(os.fsdecode(x[9:])).resolve() for x in raw.split(b"\0") if x.startswith(b"worktree ")}
    require(root in roots and target in roots, "worktree must belong to the same Git repository")
    return target


def fingerprints(root, names):
    result = {}
    for name in names:
        path = project_path(root, name)
        require((root / path).is_file(), f"missing evidence file: {path}")
        digest = hashlib.sha256()
        with (root / path).open("rb") as stream:
            for chunk in iter(lambda: stream.read(131072), b""):
                digest.update(chunk)
        result[path] = digest.hexdigest()
    return result


def legacy_deferral(text):
    # Older hosts had only release. Preserve explicit stop markers without rewriting history.
    return bool(re.search(r"^deferred by owner\b|\bdo not resume automatically\b", text.strip(), re.I))


def ready(task):
    return task["state"] == "queued" and not task["waiting_for"]


def board(events):
    tasks = {}
    for event in events:
        action = event["action"]
        if "task" not in event:
            continue
        name = event["task"]
        if action == "assign":
            tasks[name] = {**event, "state": "queued"}
        elif action == "claim":
            tasks[name].update(state="active", claim=event["id"], workspace=event["workspace"],
                               project=event.get("project"), provider=event.get("provider"))
        elif action in (*CONTROLS, "release"):
            task = tasks[name]
            state = HOLDS.get(action, "cancelled" if action == "cancel" else "queued")
            if action == "release" and legacy_deferral(event["text"]):
                state = "deferred"
                task["legacy_hold"] = True
            else:
                task.pop("legacy_hold", None)
            task.update(state=state, reason=event["text"])
            for field in ("workspace", "claim", "evidence", "project", "sha256", "provider"):
                task.pop(field, None)
            if action == "resume":
                task["resumed_by"] = event["id"]
                task["approval"] = event.get("approval")
        elif action == "submit":
            tasks[name].update(state="submitted", evidence=event["text"])
            if "sha256" in event:
                tasks[name]["sha256"] = event["sha256"]
        elif action == "accept":
            tasks[name].update(state="accepted", acceptance=event["text"])
        tasks[name]["updated"] = event["id"]
    for task in tasks.values():
        task["waiting_for"] = [d for d in task["depends"] if tasks[d]["state"] != "accepted"]
        task["ready"] = ready(task)
        if task["state"] == "queued":
            # An old invitation becomes relevant again on release or prerequisite acceptance.
            for dependency in task["depends"]:
                if tasks[dependency]["state"] == "accepted":
                    task["updated"] = max(task["updated"], tasks[dependency]["updated"])
    return tasks


def task_change(event, tasks, root):
    action, name, actor = event["action"], event["task"], event["actor"]
    if action == "assign":
        require(name not in tasks, "assignment ID already used")
        require(all(d in tasks for d in event["depends"]), "define prerequisite tasks first")
        return
    require(name in tasks, "unknown assignment")
    task = tasks[name]
    if action in CONTROLS:
        require(event["at"] == task["updated"], "stale task version, refresh board")
        state = task["state"]
        require(state not in CLOSED, "closed assignment")
        if action == "resume":
            require(state in HOLDS.values(), "only held work can resume")
            if state in ("deferred", "awaiting-owner"):
                require(event["approval"], "record fresh owner approval before resuming")
        else:
            require(event.get("claim") == task.get("claim"), "stale or missing claim")
            if state in HOLDS.values():
                require(action == "cancel" or (state == "blocked" and action in ("defer", "await-owner")),
                        "cannot change this hold without resuming it")
        return
    if action == "claim":
        require(actor == task["owner"], "different assignment owner")
        require(ready(task), "held, busy, finished or waiting for dependencies")
        workspace = separate_worktree(root, event["worktree"]) if event["worktree"] else root
        event["workspace"] = str(workspace)
        event["project"] = str(root)
        for name in task["files"]:
            project_path(workspace, name)
        for other in tasks.values():
            if other["state"] not in ("active", "submitted"):
                continue
            require(other["project"] == str(root), "reconcile outstanding claims from another project root")
            if other["workspace"] != str(workspace):
                continue
            for left in map(Path, task["files"]):
                for right in map(Path, other["files"]):
                    require(left != right and left not in right.parents and right not in left.parents,
                            f"edit overlaps {other['task']} in this workspace")
        return
    require(event["claim"] == task.get("claim"), "stale or missing claim")
    if action == "submit":
        require(actor == task["owner"] and task["state"] == "active", "only the active owner can submit")
        if event.get("check_files"):
            require(task["project"] == str(root), "reconcile the moved project before submitting")
            workspace = Path(task["workspace"])
            if workspace != root:
                require(separate_worktree(root, workspace) == workspace, "worktree moved")
            event["sha256"] = fingerprints(workspace, event["check_files"])
            if "reviewed" in event:
                require(event.pop("reviewed") == event["sha256"], "inputs changed during review")
    elif action == "accept":
        require(task["state"] == "submitted", "verify submitted evidence first")
        if event.get("match"):
            previous = tasks.get(event["match"])
            require(previous and previous["state"] == "accepted" and previous["story"] == task["story"],
                    "match requires an accepted task for this story")
            require(previous.get("sha256") and previous["sha256"] == task.get("sha256"),
                    "checked files do not match prior evidence, repeat affected checks")
        if "sha256" in task:
            actual = fingerprints(root, task["sha256"])
            changed = [name for name, digest in actual.items() if task["sha256"][name] != digest]
            require(not changed, "submitted files differ in main checkout: " + ", ".join(changed))
    elif action == "release":
        require(not legacy_deferral(event["text"]), "use defer for owner holds")
        require(task["state"] in ("active", "submitted"), "claim is no longer outstanding")


def runner_status(root, events):
    """Inspect the local supervisor lock and its reservations without contacting a provider."""
    start = next((e for e in reversed(events) if e["action"] == "runner-start"), None)
    if not start:
        return {"running": False}
    fd = os.open(root / ".scrum", os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            running = False
        except BlockingIOError:
            running = True
    finally:
        os.close(fd)
    grant = events[start["grant"] - 1]
    config = grant["manifest"]["config"]
    calls = [e for e in events if e["action"] == "runner-call" and e["grant"] == grant["id"]]
    failures = [dict(job=e["job"], reason=e["reason"], event=e["id"]) for e in events
                if e["action"] == "runner-error" and e["grant"] == grant["id"]]
    resolved = {e["ticket"] for e in events if "ticket" in e}
    pending = [dict(job=e["job"], worker=e["worker"], via=e["via"], claim=e["claim"],
                    ticket=e["id"], started=e["time"], timeout=e["timeout"]) for e in calls
               if e["id"] not in resolved]
    state = "running" if running else "interrupted"
    if running and not pending and start["watch"]:
        state = "watching"
    if running and any((datetime.now(timezone.utc) - datetime.fromisoformat(c["started"])).total_seconds()
                       > c["timeout"] + 5 for c in pending):
        state = "stalled"
    for e in events[start["id"]:]:
        if e["action"] == "runner-stop":
            state = "stopping" if running else "interrupted"
        if e["action"] == "runner-end":
            state = e["reason"]
            running = False
    return dict(running=running, state=state, session=start["id"], name=start["name"],
                calls=len(calls), max_calls=config["max_calls"], expires=grant["expires"],
                concurrency=config["concurrency"], budget_cents=config.get("budget_cents"),
                reserved_cents=sum(e["cents"] or 0 for e in calls),
                unpriced_calls=sum(e["cents"] is None for e in calls), failures=failures,
                in_flight=pending if running else [], uncertain=[] if running else pending)


def visibility(events):
    return next((e["mode"] for e in reversed(events) if e["action"] == "visibility"), "team-room")


def visible_messages(messages, mode):
    if mode == "team-room":
        return messages
    visible = {"decision", "block", "result"}
    if mode == "collaborative":
        visible.update(("question", "answer", "challenge", "meeting"))
    return [e for e in messages if e["kind"] in visible]


def run(args, root, events, room):
    if args.action == "recall":
        return knowledge.recall(events, story=args.story, role=args.role, kind=args.kind, name=args.name,
                                query=args.query, history=args.history, legacy=args.legacy)
    tasks = board(events)
    messages = [e for e in events if e["action"] in ("send", "reply")]
    mode = visibility(events)
    # Resolve prerequisites and replies against the entire log before narrowing a view.
    if args.action in READS and args.story is not None:
        tasks = {k: t for k, t in tasks.items() if t["story"] == args.story}
        messages = [e for e in messages if e["story"] == args.story]
    if args.action == "brief" or (args.action in ("overview", "board") and args.open):
        tasks = {k: t for k, t in tasks.items() if t["state"] not in CLOSED}
    if args.action == "board":
        return tasks
    if args.action in ("overview", "brief"):
        answered = {e["parent"] for e in messages if e["kind"] == "answer"}
        pending = [e for e in messages if e["kind"] == "question" and e["id"] not in answered]
        result = {"visibility": mode, "latest": len(events), "tasks": tasks, "pending": pending}
        if args.action == "brief":
            role = args.actor.split("-")[0]
            if role != "john":
                tasks = {k: t for k, t in tasks.items() if t["owner"] == args.actor}
                result["pending"] = [e for e in pending if args.actor in (e["actor"], e["to"], *e["cc"])]
            if role == "john":
                result["coordinator"] = runner_status(root, events)
            result["tasks"] = tasks
            result["ready"] = [k for k, t in tasks.items() if ready(t)]
            result["held"] = [k for k, t in tasks.items() if t["state"] in HOLDS.values()]
            entries = knowledge.recall(events, story=args.story, role=role, legacy=True)
            result["knowledge"] = [r for r in entries if r["status"] == "current"]
            result["review_needed"] = [r for r in entries if r["status"] == "review-needed"]
            result["decision_messages"] = [r["id"] for r in entries if r["status"] == "unverified"]
        return result
    if args.action in ("inbox", "feed", "history"):
        selected = [e for e in messages if e["id"] > args.after
                    and (args.channel is None or e["channel"] == args.channel)
                    and (args.thread is None or e["thread"] == args.thread)]
        if args.action == "inbox":
            inbox = [e for e in selected if args.actor in (e["to"], *e["cc"])
                     or (e["to"] == "team" and e["actor"] != args.actor)]
            if args.channel is None and args.thread is None:
                inbox.extend(task for task in tasks.values() if task["owner"] == args.actor
                             and task["updated"] > args.after and task["state"] == "queued")
            return sorted(inbox, key=lambda e: e.get("updated", e["id"]))
        return visible_messages(selected, mode) if args.action == "feed" else selected

    request = {k: v for k, v in vars(args).items() if k not in ("project", "seen")}
    if args.action == "remember" and not args.scope:
        request["scope"] = "team" if args.actor == "john" else args.actor.split("-")[0]
    if args.action == "assign":
        request["files"] = [project_path(root, path) for path in args.files]
    if args.key:
        for previous in events:
            if previous["actor"] == args.actor and previous.get("key") == args.key:
                require(all(previous.get(k) == v for k, v in request.items()), "retry key reused for different input")
                if args.action == "claim":
                    task = tasks[args.task]
                    require(task["state"] == "active" and task["claim"] == previous["id"]
                            and task["project"] == str(root), "expired claim, check board before retry")
                return previous
    if "text" in request:
        require(request["text"].strip(), "provide a nonempty message or evidence")
    if args.action in ("assign", "accept", "release", "visibility", *CONTROLS):
        require(args.actor == "john", "John coordinates assignments and visibility")
    event = dict(request, id=len(events) + 1, time=datetime.now(timezone.utc).isoformat())
    if args.action in knowledge.WRITES:
        knowledge.validate(event, events)
    elif args.action == "send":
        require(args.to != args.actor, "choose another recipient")
        require(args.kind != "question" or args.to != "team", "address a question to one owner")
        event["thread"] = event["id"]
    elif args.action == "reply":
        parent = next((e for e in messages if e["id"] == args.parent), None)
        require(parent and parent["actor"] != args.actor, "reply to a real peer message")
        require(parent["to"] in ("team", args.actor) or args.actor in parent["cc"], "not a recipient")
        answer = parent["kind"] == "question" and parent["to"] == args.actor
        event.update(thread=parent["thread"], story=parent["story"], channel=parent["channel"],
                     to=parent["actor"], cc=sorted(set([parent["to"], *parent["cc"]]) - {args.actor, "team"}),
                     kind="answer" if answer else "note")
    elif args.action != "visibility":
        task_change(event, tasks, root)
    publish(room, event)
    return event


def execute(args):
    root = args.project.resolve(strict=True)
    require(args.actor == "john" or (args.action != "orient" and args.seen is None),
            "only John checks the installed team revision")
    check = None
    if args.actor == "john" and (args.action in ("orient", "brief") or args.seen is not None):
        try:
            import orientation
            check = orientation.check(root, args.seen)
        except ImportError:
            check = {"action": "unavailable", "instruction": "Check for a missing orientation helper."}
        if args.action == "orient":
            return check
        if args.action not in READS:
            require(check["action"] == "current", "team package changed or unavailable; reorient before writing")
    result = with_room(root, args.action in READS, lambda events, room: run(args, root, events, room))
    if args.actor == "john" and args.action == "brief":
        # Put the signal first, even for pre-upgrade conversations calling the old syntax.
        try:
            import engineering
            summary = engineering.summary(root)
        except ImportError:
            summary = {"error": "Check the installed engineering helpers"}
        if summary is not None:
            result["engineering"] = summary
        return {"orientation": check, **result}
    return result


def with_room(root, read_only, operation):
    """Read a single consistent snapshot, holding the room lock only for local work."""
    state = root / ".scrum"
    room = state / "room"
    require(state.is_dir() and not state.is_symlink(), "John must initialize shared .scrum first")
    require(not room.is_symlink(), "team room cannot be a symlink")
    if read_only and not room.exists():
        return operation([], room)
    if not read_only:
        room.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(room, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH if read_only else fcntl.LOCK_EX)
        result = operation(read_events(room), room)
        if not read_only:
            os.fsync(fd)
        return result
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        print(json.dumps(execute(command_line()), ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(f"Team room: {error}")
