"""Configure and run the project's optional continuous engineering schedule."""
import argparse
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import fcntl
import json
import math
import os
from pathlib import Path
import re
import secrets
import signal
import sqlite3
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
import policy
import team
from team import require

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
 id INTEGER PRIMARY KEY, job TEXT, slot TEXT, started REAL, revision TEXT, level INTEGER,
 status TEXT, detail TEXT DEFAULT '', metrics TEXT DEFAULT '{}', workspace TEXT,
 UNIQUE(job,slot));
CREATE TABLE IF NOT EXISTS calls(
 id INTEGER PRIMARY KEY, run INTEGER, started REAL, role TEXT, cents INTEGER, status TEXT, answer TEXT);
CREATE TABLE IF NOT EXISTS signals(
 kind TEXT, token TEXT, created REAL, PRIMARY KEY(kind,token));
CREATE TABLE IF NOT EXISTS findings(
 job TEXT, metric TEXT, first_run INTEGER, last_run INTEGER, hits INTEGER,
 baseline REAL, value REAL, threshold REAL, score REAL, PRIMARY KEY(job,metric));
CREATE TABLE IF NOT EXISTS grants(job TEXT PRIMARY KEY, digest TEXT, profile TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, recorded REAL, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS watcher(session TEXT PRIMARY KEY, pid INTEGER, heartbeat REAL, stopped INTEGER);
CREATE INDEX IF NOT EXISTS run_dates ON runs(started);
CREATE INDEX IF NOT EXISTS call_dates ON calls(started);
CREATE INDEX IF NOT EXISTS signal_dates ON signals(created);
"""


def utc():
    return datetime.now(timezone.utc)


def directory(root):
    state = root / ".scrum"
    require(state.is_dir() and not state.is_symlink(), "initialize .scrum first")
    path = state / "engineering"
    require(not path.is_symlink() and (not path.exists() or path.is_dir()), "unsafe engineering directory")
    return path


@contextmanager
def database(root, write=False):
    folder = directory(root)
    path = folder / "history.sqlite3"
    require(not path.is_symlink() and (not path.exists() or path.is_file()), "unsafe history file")
    if write:
        folder.mkdir(mode=0o700, exist_ok=True)
        source = path.as_uri() + "?mode=rwc"
    elif path.exists():
        source = path.as_uri() + "?mode=ro"
    else:
        source = ":memory:"
    with closing(sqlite3.connect(source, uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        if write or source == ":memory:":
            db.executescript(SCHEMA)
        if not write:
            db.execute("PRAGMA query_only=ON")
        yield db


@contextmanager
def exclusive(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("another scheduler or coordinator is running") from None
        yield
    finally:
        os.close(fd)


def rows(db, sql, *params):
    return [dict(row) for row in db.execute(sql, params)]


def audit(db, action, detail):
    db.execute("INSERT INTO audit(recorded,action,detail) VALUES(?,?,?)", (time.time(), action, detail))


def usage(db, cfg, now):
    zone = ZoneInfo(cfg["engineering"]["timezone"])
    start = now.astimezone(zone).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    counts = rows(db, """SELECT COUNT(*) calls,COALESCE(SUM(cents),0) reserved_cents,
        COUNT(*)-COUNT(cents) unpriced FROM calls WHERE started>=?""", start)[0]
    counts["investigations"] = db.execute("""SELECT COUNT(*) FROM runs WHERE
        started>=? AND level>=2 AND status!='limited'""", (start,)).fetchone()[0]
    return counts


def report(root, now=None):
    now = now or utc()
    cfg, revision = policy.load(root)
    with database(root) as db:
        due = policy.schedule(cfg, now)
        for name, value in due.items():
            if value["due"] and db.execute("SELECT 1 FROM runs WHERE job=? AND slot=?",
                                            (name, value["due"])).fetchone():
                value["due"] = None
        watchers = rows(db, "SELECT session,pid,heartbeat FROM watcher WHERE stopped=0 ORDER BY heartbeat DESC LIMIT 1")
        watcher = watchers[0] if watchers else None
        if watcher:
            watcher["recent"] = now.timestamp() - watcher["heartbeat"] < 90
        findings = rows(db, """SELECT * FROM findings ORDER BY score DESC,last_run DESC LIMIT 50""")
        return dict(revision=revision, config=cfg, schedule=due, levels=policy.LEVELS,
                    watcher=watcher, usage=usage(db, cfg, now), findings=findings,
                    grants=rows(db, "SELECT job,digest FROM grants"),
                    runs=rows(db, """SELECT id,job,slot,started,level,status,detail FROM runs ORDER BY id DESC LIMIT 30"""),
                    review=rows(db, "SELECT id,job,status FROM runs WHERE status IN ('uncertain','running','external','review')"),
                    calls=rows(db, "SELECT run,role,cents,status FROM calls ORDER BY id DESC LIMIT 30"))


def summary(root):
    try:
        if not (root / ".scrum/config.yaml").exists() and not directory(root).exists():
            return None
        data = report(root)
        return dict(enabled=data["config"]["engineering"]["enabled"], watcher=data["watcher"],
                    usage=data["usage"], review=data["review"], latest=data["runs"][:3],
                    findings=data["findings"][:5])
    except (OSError, ValueError, sqlite3.Error, TypeError, KeyError):
        return {"error": "Check continuous engineering settings and history"}


def observe(root, cfg, job):
    """Read counts, never raw team messages, traces, environment or provider logs."""
    def collect(events, room):
        board = team.board(events)
        answered = {e["parent"] for e in events if e.get("kind") == "answer"}
        return dict(held=sum(t["state"] in team.HOLDS.values() for t in board.values()),
                    pending_questions=sum(e.get("kind") == "question" and e["id"] not in answered for e in events),
                    awaiting_review=sum(t["state"] == "submitted" for t in board.values()))
    counts = team.with_room(root, True, collect)
    metrics = {key: dict(value=value, threshold=0, impact=1) for key, value in counts.items()}
    if cfg["permissions"]["inspect_logs"]:
        folder = directory(root) / "metrics"
        path = folder / (job + ".json")
        require(not folder.is_symlink() and not path.is_symlink(), "unsafe metrics path")
        if path.exists():
            require(path.is_file() and path.stat().st_size <= 32768, "invalid metrics report")
            data = json.loads(path.read_bytes(), object_pairs_hook=policy.unique)
            require(isinstance(data, dict) and len(data) <= 64, "expected up to 64 metrics")
            for key, item in data.items():
                require(re.fullmatch("[a-z][a-z0-9_]{0,47}", key) and key not in metrics and
                        isinstance(item, dict) and set(item) == {"value", "threshold", "impact"} and
                        all(type(v) in (float, int) and 0 <= v <= 1e12 and math.isfinite(v)
                            for v in item.values()) and 1 <= item["impact"] <= 5, "invalid numeric metric")
                metrics[key] = item
    return metrics


def record(db, run, job, metrics):
    db.execute("UPDATE runs SET metrics=? WHERE id=?", (json.dumps(metrics), run))
    for key, item in metrics.items():
        value, threshold = item["value"], item["threshold"]
        excess = max(0, value - threshold)
        if not excess:
            db.execute("UPDATE findings SET last_run=?,value=?,threshold=?,score=0 WHERE job=? AND metric=?",
                       (run, value, threshold, job, key))
            continue
        score = item["impact"] * excess / max(threshold, 1)
        db.execute("""INSERT INTO findings VALUES(?,?,?,?,1,?,?,?,?)
            ON CONFLICT(job,metric) DO UPDATE SET last_run=excluded.last_run,hits=hits+1,
            value=excluded.value,threshold=excluded.threshold,score=excluded.score""",
                   (job, key, run, run, value, value, threshold, score))


def slots(db, cfg, now):
    for job, item in policy.schedule(cfg, now).items():
        if not item["level"]:
            continue
        if item["due"]:
            yield job, item["due"], item["level"]
        event = cfg["schedules"][job].get("event")
        if event:
            pending = rows(db, """SELECT token FROM signals WHERE kind=? AND created BETWEEN ? AND ?
                           AND NOT EXISTS (SELECT 1 FROM runs WHERE job=? AND slot=kind || '/' || token)
                           ORDER BY created LIMIT 100""", event, now.timestamp() - 86400, now.timestamp(), job)
            for row in pending:
                yield job, event + "/" + row["token"], item["level"]


def cycle(root, db, now=None, stopping=lambda: False):
    """The caller owns the scheduler directory lock. Reserve each occurrence before doing work."""
    realtime = now is None
    now = now or utc()
    cfg, revision = policy.load(root)
    results = []
    with db:
        db.execute("DELETE FROM grants WHERE job IN (SELECT job FROM runs WHERE status IN ('running','external'))")
        db.execute("UPDATE runs SET status='uncertain',detail='Interrupted. Reconcile before continuing.' WHERE status IN ('running','external')")
    if db.execute("SELECT 1 FROM runs WHERE status='uncertain'").fetchone():
        return {"blocked": "reconcile interrupted runs", "runs": []}
    for job, slot, level in slots(db, cfg, now):
        if stopping() or policy.load(root)[1] != revision:
            break
        if realtime and (utc() - now).total_seconds() >= 60:
            break  # Recompute the clock and budgets after slow work.
        with db:
            limited = level >= 2 and usage(db, cfg, now)["investigations"] >= cfg["limits"]["daily_investigations"]
            cursor = db.execute("""INSERT OR IGNORE INTO runs(job,slot,started,revision,level,status)
                VALUES(?,?,?,?,?,?)""", (job, slot, now.timestamp(), revision, level, "limited" if limited else "running"))
            if not cursor.rowcount:
                continue
            run = cursor.lastrowid
        status, detail = "limited", "Daily investigation limit reached"
        if not limited:
            try:
                metrics = observe(root, cfg, job)
                with db:
                    record(db, run, job, metrics)
                issues = [k for k, v in metrics.items() if v["value"] > v["threshold"]]
                status, detail = "observed", f"{len(issues)} above threshold"
                if job == "morning_briefing":
                    top = rows(db, "SELECT job,metric FROM findings WHERE score>0 ORDER BY score DESC LIMIT 5")
                    detail = "Priorities: " + (", ".join(d["job"] + "/" + d["metric"] for d in top) or "none recorded")
                elif level >= 2:
                    status, detail = "investigated", "Check " + ", ".join(issues) if issues else "No threshold exceeded"
                    grant = db.execute("SELECT * FROM grants WHERE job=?", (job,)).fetchone()
                    if grant:
                        import investigation
                        with exclusive(root / ".scrum"):
                            status, detail = investigation.perform(root, db, run, job, cfg, revision, grant,
                                                                   metrics, stopping)
                    elif level >= 3:
                        status, detail = "review", "No approved specialist or improvement profile"
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, ImportError) as exc:
                status, detail = "review", "Check evidence, approval or job limits"
                if isinstance(exc, ValueError) and str(exc) in (
                        "daily call limit", "daily spending limit", "job approval is stale",
                        "approval changed", "schedule changed", "active work or unresolved story",
                        "another scheduler or coordinator is running", "expired investigation"):
                    detail = str(exc)
                if db.execute("SELECT 1 FROM calls WHERE run=? AND status='reserved'", (run,)).fetchone():
                    status, detail = "uncertain", "Inspect provider activity before continuing"
                if db.execute("SELECT status FROM runs WHERE id=?", (run,)).fetchone()[0] == "external":
                    status, detail = "uncertain", "Inspect external action before continuing"
        with db:
            if status == "uncertain":
                db.execute("DELETE FROM grants WHERE job=?", (job,))
            db.execute("UPDATE runs SET status=?,detail=? WHERE id=?", (status, detail, run))
        results.append(dict(id=run, job=job, status=status, detail=detail))
        if status == "uncertain":
            break
    return {"runs": results}


def run_loop(root, watch, child):
    with database(root, True) as db, exclusive(directory(root)):
        if not watch:
            return cycle(root, db)
        session = secrets.token_hex(8)
        stopped = False

        def stop(*_):
            nonlocal stopped
            stopped = True

        def stopping():
            return stopped or bool(db.execute("SELECT stopped FROM watcher WHERE session=?", (session,)).fetchone()[0])

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        with db:
            db.execute("UPDATE watcher SET stopped=1")
            db.execute("INSERT INTO watcher VALUES(?,?,?,0)", (session, os.getpid(), time.time()))
        print(json.dumps(dict(session=session, pid=os.getpid())), flush=True)
        if child:
            sys.stdout.close()
        try:
            while not stopping():
                with db:
                    db.execute("UPDATE watcher SET heartbeat=? WHERE session=?", (time.time(), session))
                cycle(root, db, stopping=stopping)
                for _ in range(15):
                    if stopping():
                        break
                    time.sleep(1)
        finally:
            with db:
                db.execute("UPDATE watcher SET stopped=1 WHERE session=?", (session,))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    for cmd in ("show", "tick", "resume"):
        sub.add_parser(cmd)
    for cmd in ("preview", "apply"):
        p = sub.add_parser(cmd)
        p.add_argument("--patch", required=True, help="JSON settings patch, or - for stdin")
        if cmd == "apply":
            p.add_argument("--if-match", required=True)
    sub.add_parser("pause").add_argument("--until", help="ISO time with explicit UTC offset")
    sub.add_parser("watch").add_argument("--background", action="store_true")
    sub.add_parser("stop").add_argument("session")
    p = sub.add_parser("notify")
    p.add_argument("event", choices=("deployment", "incident"))
    p.add_argument("token", type=team.identifier)
    for cmd in ("preview-job", "approve-job"):
        p = sub.add_parser(cmd)
        p.add_argument("job", choices=policy.JOBS)
        p.add_argument("profile", type=Path)
        if cmd == "approve-job":
            p.add_argument("--approve", required=True)
    sub.add_parser("revoke").add_argument("job", choices=policy.JOBS)
    sub.add_parser("inspect").add_argument("run", type=int)
    p = sub.add_parser("resolve")
    p.add_argument("run", type=int)
    p.add_argument("--reason", required=True)
    args = parser.parse_args()
    root = args.project.resolve(strict=True)
    if args.action == "show":
        return report(root)
    cfg, revision = policy.load(root)
    if args.action in ("preview", "apply", "pause", "resume"):
        if args.action in ("pause", "resume"):
            until = getattr(args, "until", None) or ""
            if until:
                require(policy.instant(until) > utc(), "pause expiry must be in the future")
            patch = dict(engineering=dict(paused=args.action == "pause" and not until, paused_until=until))
        else:
            patch = policy.parse(sys.stdin.read(65537) if args.patch == "-" else args.patch)
        after = policy.validate(policy.merge(cfg, patch))
        if args.action == "preview":
            return dict(revision=revision, config=after, schedule=policy.schedule(after, utc()))
        saved = policy.save(root, patch, getattr(args, "if_match", revision))
        return dict(revision=saved, config=after)
    if args.action in ("watch", "tick"):
        bg = getattr(args, "background", False)
        if bg and os.getenv("SCRUM_WATCH_CHILD") != "1":
            proc = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--project",
                                     str(root), "watch", "--background"], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
                                    env={**os.environ, "SCRUM_WATCH_CHILD": "1"}, text=True)
            line = proc.stdout.readline()
            require(line.startswith("{"), line.strip() or "scheduler could not start")
            return json.loads(line)
        return run_loop(root, args.action == "watch", bg)
    if args.action == "inspect":
        with database(root) as db:
            run = rows(db, "SELECT * FROM runs WHERE id=?", args.run)
            require(run, "unknown run")
            run[0]["metrics"] = json.loads(run[0]["metrics"])
            return dict(run=run[0], calls=rows(db, "SELECT * FROM calls WHERE run=?", args.run),
                        audit=rows(db, "SELECT * FROM audit WHERE detail LIKE ?", f"run {args.run} %"))
    if args.action in ("preview-job", "approve-job"):
        import investigation
        profile = policy.parse(args.profile.read_text())
        manifest = investigation.preview(root, cfg, args.job, profile)
        if args.action == "preview-job":
            return manifest
        require(manifest["approval"] == args.approve, "approval differs from preview")
    with database(root, True) as db, db:
        if args.action == "notify":
            db.execute("INSERT OR IGNORE INTO signals VALUES(?,?,?)", (args.event, args.token, time.time()))
        elif args.action == "stop":
            require(db.execute("UPDATE watcher SET stopped=1 WHERE session=? AND stopped=0",
                               (args.session,)).rowcount, "unknown or stopped scheduler")
        elif args.action == "resolve":
            require(args.reason.strip(), "supply recovery evidence")
            require(db.execute("UPDATE runs SET status='resolved' WHERE id=? AND status IN ('uncertain','review')",
                               (args.run,)).rowcount, "run is not awaiting reconciliation")
            audit(db, "resolve", f"run {args.run} {args.reason}")
        elif args.action == "approve-job":
            db.execute("INSERT OR REPLACE INTO grants VALUES(?,?,?)",
                       (args.job, args.approve, json.dumps(profile)))
            audit(db, "approve", args.job + " " + args.approve)
        elif args.action == "revoke":
            db.execute("DELETE FROM grants WHERE job=?", (args.job,))
            audit(db, "revoke", args.job)
        return dict(action=args.action, ok=True)


if __name__ == "__main__":
    try:
        result = main()
        if result is not None:
            print(json.dumps(result, indent=2))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, subprocess.SubprocessError) as error:
        sys.exit(f"Engineering: {error}")
