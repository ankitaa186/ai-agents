"""Versioned project knowledge, projected from the same locked log as assignments."""
from datetime import date, datetime, timezone
import re

KINDS = ("decision", "lesson", "mistake", "preference")
WRITES = ("remember", "flag", "retire")


def nonempty(value):
    if not value.strip():
        raise ValueError("provide nonempty text")
    return value


def configure(subs, roles, identifier):
    read = subs.add_parser("recall", help="find current knowledge and review warnings")
    read.add_argument("--story", type=identifier, help="include project-wide knowledge too")
    read.add_argument("--role", choices=roles, help="team plus this role")
    read.add_argument("--kind", choices=KINDS)
    read.add_argument("--name", type=identifier)
    read.add_argument("--query", type=nonempty, help="case-insensitive text search")
    read.add_argument("--history", action="store_true", help="include replaced and retired versions")
    read.add_argument("--legacy", action="store_true", help="also include unverified decision messages")
    for action in WRITES:
        cmd = subs.add_parser(action)
        cmd.add_argument("name", type=identifier, help="stable project-wide record name")
        cmd.add_argument("text", type=nonempty, help="finding or reason for the change")
        cmd.add_argument("--key", type=identifier)
        cmd.add_argument("--source", action="append", required=True, type=nonempty,
                         help="repeat for evidence, e.g. event:42 or commit and test name")
        if action != "remember":
            cmd.add_argument("--at", type=int, required=True, help="latest record update ID")
            continue
        cmd.add_argument("--scope", choices=("team", *roles), help="default team for John, own role otherwise")
        cmd.add_argument("--kind", required=True, choices=KINDS)
        cmd.add_argument("--story", type=identifier)
        cmd.add_argument("--why", type=nonempty, required=True)
        cmd.add_argument("--revisit", type=nonempty, required=True, help="what would change the conclusion")
        cmd.add_argument("--review-on", help="UTC date YYYY-MM-DD when review becomes due")
        cmd.add_argument("--alternative", action="append", type=nonempty, default=[])
        cmd.add_argument("--dissent", action="append", type=nonempty, default=[])
        cmd.add_argument("--replaces", type=int, help="latest update ID of the previous version")


def records(events, today=None):
    """Resolve versions before applying any filter, including story and search."""
    today = today or datetime.now(timezone.utc).date().isoformat()
    versions, heads = [], {}
    for e in events:
        if e["action"] not in WRITES:
            continue
        name = e["name"]
        previous = heads.get(name)
        if e["action"] == "remember":
            if previous:
                previous.update(status="superseded", superseded_by=e["id"])
            status = "review-needed" if e["review_on"] and e["review_on"] <= today else "current"
            record = {**e, "updated": e["id"], "status": status, "flags": []}
            versions.append(record)
            heads[name] = record
        else:
            note = {k: e[k] for k in ("id", "time", "actor", "text", "source")}
            previous["updated"] = e["id"]
            if e["action"] == "flag":
                previous["flags"].append(note)
                previous["status"] = "review-needed"
            else:
                previous.update(status="retired", retirement=note)
    return versions


def validate(event, events):
    """Check authorship and compare-and-swap the most recent revision under the room lock."""
    action, actor = event["action"], event["actor"]
    for source in event["source"]:
        if source.startswith("event:"):
            if not re.fullmatch(r"event:[1-9][0-9]*", source) or int(source[6:]) > len(events):
                raise ValueError("source must reference an existing room event")
    versions = records(events)
    old = next((v for v in reversed(versions) if v["name"] == event["name"]), None)
    if action == "remember":
        scope = event["scope"]
        if scope != actor and not (actor == "john" and scope == "team"):
            raise ValueError("John curates team knowledge, each primary role owns its own records")
        if event["kind"] in ("preference", "decision") and scope != "team":
            raise ValueError("John records shared decisions and owner preferences")
        if event["kind"] == "decision" and not (event["alternative"] and event["dissent"]):
            raise ValueError("document alternatives and dissent, including when none was recorded")
        if event["review_on"] is not None:
            day = date.fromisoformat(event["review_on"])
            if day.isoformat() != event["review_on"]:
                raise ValueError("use YYYY-MM-DD for review date")
        if old and (old["scope"], old["kind"]) != (scope, event["kind"]):
            raise ValueError("keep the existing scope and kind")
        if not old and event["replaces"] is None:
            return
    elif old and action == "retire" and actor != old["actor"]:
        raise ValueError("only the record author can retire it")
    expected = event["replaces"] if action == "remember" else event["at"]
    if not old or expected != old["updated"]:
        raise ValueError("missing or stale record version, check recall --history")
    if old["status"] == "retired" and action != "remember":
        raise ValueError("record already retired")


def recall(events, *, story=None, role=None, kind=None, name=None, query=None, history=False, legacy=False):
    entries = records(events)
    if legacy:
        entries.extend({**e, "status": "unverified", "scope": "team", "updated": e["id"]}
                       for e in events if e["action"] == "send" and e["kind"] == "decision")
    matched = []
    for entry in entries:
        if not history and entry["status"] in ("superseded", "retired"):
            continue
        if story and entry["story"] not in (None, story):
            continue
        if role and entry["scope"] not in ("team", role):
            continue
        if (name and entry.get("name") != name) or (kind and entry["kind"] != kind):
            continue
        if query and query.casefold() not in " ".join(map(str, entry.values())).casefold():
            continue
        matched.append(entry)
    return sorted(matched, key=lambda entry: entry["updated"], reverse=True)
