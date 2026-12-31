"""Project-local scheduling policy shared by John, the settings UI and the scheduler."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import team
from team import require

DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
LEVELS = ["Manual", "Observe", "Investigate", "Improve", "Deliver", "Operate"]
AREAS = ("log_analysis", "documentation", "unit_tests", "application_code",
         "database_migrations", "finance", "production_infrastructure", "deployment")
PERMISSIONS = ("inspect_logs", "run_offline_tests", "modify_code", "commit", "push", "deploy", "production_writes")
LIMITS = dict(daily_model_calls=500, concurrent_agents=8, investigation_minutes=240,
              daily_investigations=100, improvement_iterations=3, daily_budget_cents=1000000)
# A zero daily dollar allowance means calls are disabled unless unpriced Codex is explicitly authorized.
JOBS = {
    "health_check": ("log_analysis", "6h", "00:00"),
    "daily_review": ("application_code", "1d", "06:00"),
    "morning_briefing": ("documentation", "1d", "08:00"),
    "deep_investigation": ("application_code", "2d", "02:00"),
    "architecture_review": ("application_code", "sunday", "04:00"),
    "regression_testing": ("unit_tests", "1d", "01:00"),
    "post_deployment": ("deployment", "deployment", "00:00"),
    "incident_review": ("log_analysis", "incident", "00:00"),
}


def defaults():
    schedules = {}
    for name, (area, cadence, clock) in JOBS.items():
        field = "day" if cadence in DAYS else "event" if cadence in ("deployment", "incident") else "every"
        schedules[name] = dict(enabled=name in ("health_check", "daily_review", "morning_briefing"),
                               area=area, level=5, time=clock, **{field: cadence})
    return dict(engineering=dict(enabled=False, autonomy_level=1, timezone="UTC", paused=False,
                                 paused_until="", allow_unpriced_codex=False),
                schedules=schedules, activity_levels=dict.fromkeys(AREAS, 5),
                limits=dict(daily_model_calls=0, concurrent_agents=1, investigation_minutes=30,
                            daily_investigations=5, improvement_iterations=1, daily_budget_cents=0),
                permissions=dict.fromkeys(PERMISSIONS, False))


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate configuration key")
    return dict(pairs)


def parse(text):
    """Small YAML mapping subset with explicit scalar types and no constructors."""
    require(len(text.encode()) <= 65536, "configuration exceeds 64 KiB")
    if text.lstrip().startswith("{"):
        return json.loads(text, object_pairs_hook=unique)
    data = {}
    stack = [data]
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        line = re.fullmatch(r"( *)([a-z][a-z0-9_]*):(?: +(.+?))? *", raw)
        require(line and len(line[1]) % 2 == 0, f"line {number}: use two-space YAML mappings")
        depth, key, value = len(line[1]) // 2, line[2], (line[3] or "").strip()
        require(depth < len(stack), f"line {number}: unexpected indentation")
        stack = stack[:depth + 1]
        parent = stack[-1]
        require(key not in parent, f"duplicate key {key}")
        value = re.split(r"\s+#", value, maxsplit=1)[0]
        if not value or value.startswith("#"):
            parent[key] = {}
            stack.append(parent[key])
        elif value.startswith('"') or value in ("true", "false") or value.isdigit():
            parent[key] = json.loads(value)
        elif value.startswith("'") and value.endswith("'") and len(value) >= 2:
            parent[key] = value[1:-1]
        else:
            require(re.fullmatch(r"[A-Za-z0-9._+:/-]+", value), f"line {number}: unsupported YAML value")
            parent[key] = value
    require(data, "empty configuration")
    return data


def dump(mapping, indent=""):
    lines = []
    for key, value in mapping.items():
        if isinstance(value, dict):
            lines.append(f"{indent}{key}:\n" + dump(value, indent + "  "))
        else:
            lines.append(f"{indent}{key}: {json.dumps(value)}\n")
    return "".join(lines)


def merge(base, patch):
    require(isinstance(patch, dict), "expected a settings mapping")
    result = dict(base)
    cadence = {"day", "every", "event"}
    if cadence & base.keys() and cadence & patch.keys():
        require(len(cadence & patch.keys()) == 1, "choose one schedule cadence")
        for key in cadence:
            result.pop(key, None)
        result[next(iter(cadence & patch.keys()))] = ""
    for key, value in patch.items():
        require(key in result, f"unknown setting {key}")
        if isinstance(result[key], dict):
            result[key] = merge(result[key], value)
        else:
            require(type(value) is type(result[key]), f"wrong type for {key}")
            result[key] = value
    return result


def instant(value):
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(when.tzinfo is not None, "pause expiry needs a UTC offset")
    return when


def validate(data):
    cfg = merge(defaults(), data)
    e = cfg["engineering"]
    try:
        ZoneInfo(e["timezone"])
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("unknown IANA timezone") from None
    if e["paused_until"]:
        instant(e["paused_until"])
    for value in [e["autonomy_level"], *cfg["activity_levels"].values()]:
        require(0 <= value <= 5, "level must be 0..5")
    for key, maximum in LIMITS.items():
        minimum = 0 if key.startswith("daily_") else 1
        require(minimum <= cfg["limits"][key] <= maximum, f"{key} must be {minimum}..{maximum}")
    for name, job in cfg["schedules"].items():
        require(job["area"] in AREAS and 0 <= job["level"] <= 5, f"invalid area or level for {name}")
        require(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", job["time"]), "time must be HH:MM")
        if "every" in job:
            require(re.fullmatch(r"(?:(?:1|2|3|4|6|8|12|24)h|(?:[1-9]|[12]\d|30)d)", job["every"]),
                    "use a divisor of 24 hours (6h) or 1d through 30d")
        elif "day" in job:
            require(job["day"] in DAYS, "use a lowercase weekday")
        else:
            require(job["event"] in ("deployment", "incident"), "invalid event")
    return cfg


def load(root):
    state = root / ".scrum"
    require(state.is_dir() and not state.is_symlink(), "initialize a real .scrum directory first")
    path = state / "config.yaml"
    require(not path.is_symlink(), "config.yaml cannot be a symlink")
    if not path.exists():
        return defaults(), "new"
    require(path.is_file() and path.stat().st_size <= 65536, "invalid configuration file")
    raw = path.read_bytes()
    return validate(parse(raw.decode())), hashlib.sha256(raw).hexdigest()


def save(root, patch, revision):
    def write(events, room):
        prior, current = load(root)
        require(current == revision, "settings changed, refresh the preview")
        data = dump(validate(merge(prior, patch))).encode()
        path = root / ".scrum/config.yaml"
        if hashlib.sha256(data).hexdigest() == current:
            return current
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            try:
                tmp.write(data)
                tmp.flush()
                os.fsync(tmp.fileno())
                require(load(root)[1] == revision, "settings changed during save")
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        fd = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return hashlib.sha256(data).hexdigest()
    return team.with_room(root, False, write)


def level(cfg, name, now):
    e, job = cfg["engineering"], cfg["schedules"][name]
    if (not e["enabled"] or not job["enabled"] or e["paused"] or
            (e["paused_until"] and now < instant(e["paused_until"]))):
        return 0
    return min(e["autonomy_level"], job["level"], cfg["activity_levels"][job["area"]],
               1 if name == "morning_briefing" else 5)


def occurrences(job, zone, now):
    """Local wall time. Skip gaps and use only the first instant of a repeated hour."""
    if "event" in job:
        return
    local = now.astimezone(zone)
    hour, minute = map(int, job["time"].split(":"))
    interval = job.get("every", "1d")
    step = int(interval[:-1])
    hours = sorted({(hour + n) % 24 for n in range(0, 24, step)}) if interval.endswith("h") else [hour]
    for offset in range(-1, 32):
        date = local.date() + timedelta(days=offset)
        if "day" in job and DAYS[date.weekday()] != job["day"]:
            continue
        if interval.endswith("d") and (date.toordinal() - 1) % step:
            continue
        for h in hours:
            wall = datetime(date.year, date.month, date.day, h, minute, tzinfo=zone)
            utc = wall.astimezone(timezone.utc)
            if utc.astimezone(zone) == wall:
                yield utc


def schedule(cfg, now):
    zone = ZoneInfo(cfg["engineering"]["timezone"])
    rows = {}
    for name, job in cfg["schedules"].items():
        last, upcoming = None, None
        for when in occurrences(job, zone, now):
            if when > now:
                upcoming = when
                break
            last = when
        due = last if last and now - last < timedelta(minutes=5) else None
        rows[name] = dict(level=level(cfg, name, now), due=due.isoformat() if due else None,
                          next=upcoming.astimezone(zone).isoformat() if upcoming else None)
    return rows
