# Continuous engineering

Use one trusted main checkout, one scheduler, Python 3.9+ with IANA zone data
and a local POSIX filesystem. The project must already have a real `.scrum`
directory. Installation and ordinary John turns never start a scheduler.
Settings live in `.scrum/config.yaml`. Local run history, grants, adapter
receipts and specialist answers live in `.scrum/engineering/history.sqlite3`.
Keep this directory private. It can contain project information.

## Three ways to set policy

**Ask John.** For example, “John, enable level 2 in America/Los_Angeles.
Check health every six hours, review daily at 6 AM and brief me at 8 AM.
Limit investigations to five a day. Keep finance manual. Show the schedule.”
John inspects the existing settings, previews a patch and applies the exact
authorized changes using the revision he read. A request for a preview stays
read-only. Starting a watcher and authorizing provider work are separate actions.

**Team Settings.** From the target project, choose the scripts bundled with
the active installation. Use `.claude/skills/john/scripts` for Claude Code.

```bash
tools=.agents/skills/john/scripts
python3 "$tools/dashboard.py" --project . --settings
```

Open the printed private URL, choose **Team settings**, edit the controls,
preview the effective levels and times, then save. Anyone with this private
link can change policy while this server runs. Never forward the port.
Without `--settings` the dashboard is read-only. Conflicting edits require
reloading. The dashboard cannot start jobs or authorize adapters.

**YAML.** Edit the project file atomically, then check with `show`. For example:

```yaml
engineering:
  enabled: true
  autonomy_level: 2
  timezone: America/Los_Angeles
schedules:
  health_check:
    every: 6h
  daily_review:
    time: "06:00"
  morning_briefing:
    time: "08:00"
  architecture_review:
    enabled: true
    day: sunday
    time: "04:00"
activity_levels:
  finance: 0
  database_migrations: 1
limits:
  daily_model_calls: 30
  concurrent_agents: 3
  investigation_minutes: 30
  daily_investigations: 5
  improvement_iterations: 3
permissions:
  inspect_logs: true
  run_offline_tests: true
```

Use two-space nested YAML mappings with strings, integers and lowercase
booleans, or a JSON object. Lists, anchors, tags and multiline scalars are
unsupported in settings. Saving normalizes the file and removes comments.
Omitted fields inherit defaults. Unknown or duplicate keys fail validation.
The project starts disabled, at Observe if enabled. The health check, daily
review and morning briefing schedules default on. All permissions default
off and model call and spending allowances default to zero.

## Commands for John

```bash
python3 "$tools/engineering.py" --project . show
patch='{"engineering":{"enabled":true,"autonomy_level":2},"schedules":{"health_check":{"every":"6h"}}}'
python3 "$tools/engineering.py" --project . preview --patch "$patch"
python3 "$tools/engineering.py" --project . apply --if-match REVISION_FROM_PREVIEW --patch "$patch"
python3 "$tools/engineering.py" --project . pause
python3 "$tools/engineering.py" --project . resume
```

Use the literal revision `new` only for a missing file. Supply JSON or YAML via
`--patch -` on stdin. Merge only requested keys. A schedule takes one cadence
field. Setting one replaces the old cadence. Use `every` with 1, 2, 3, 4, 6,
8, 12 or 24 hours (e.g. `6h`), or `1d` through `30d` anchored to calendar
day one. Use `day` with a lowercase weekday, or `event` with `deployment` or
`incident`. The local `time` sets the hour and minute for calendar work and
the phase for hourly intervals. Spring-forward gaps are skipped. The first
occurrence wins in a repeated hour. Slots more than five minutes old expire.
A timed pause uses `pause --until 2027-03-01T09:00:00-08:00`. A paused project,
disabled schedule or level zero cannot dispatch. Manual work is unaffected.

## Operation and recovery

```bash
python3 "$tools/engineering.py" --project . tick
python3 "$tools/engineering.py" --project . watch --background
python3 "$tools/engineering.py" --project . notify deployment release-42
python3 "$tools/engineering.py" --project . notify incident case-17
python3 "$tools/engineering.py" --project . inspect 1
python3 "$tools/engineering.py" --project . stop SESSION_FROM_WATCH
```

Choose one watcher or a trusted external timer calling `tick` every minute.
Foreground `watch` runs until interrupted. The detached form needs the machine
and process to remain alive. There is no automatic reboot service. The watcher
checks approximately every 15 seconds between jobs. It serializes occurrences,
so keep windows short and stagger tasks. Event IDs are deduplicated and
expire after 24 hours. Only send notifications for real events. Settings
changes take effect on the next check. Stop before upgrades. Inspect actual
processes if a heartbeat is stale. Pause and stop prevent new work at the next
boundary and cannot retract an in-flight operation. Reconcile interrupted jobs,
provider billing, worktrees and external actions before `resolve RUN --reason
"evidence"`. Never replay an uncertain action. Inspect the saved receipts even
after successful adapter exit. Recheck the job profile after policy changes.

## Evidence and decisions

Every scheduled observation counts held tasks, unanswered questions and
submissions awaiting review. With `inspect_logs`, a project-specific exporter
can atomically provide `.scrum/engineering/metrics/health_check.json` (replace
the basename with the schedule name). Supply sanitized, nonnegative numeric
values only, for example:

```json
{"voice_interruptions":{"value":4,"threshold":1,"impact":5}}
```

Use an impact from 1 through 5. Higher values represent worse outcomes.
The dashboard groups breaches by job and metric, ranks excess relative to
threshold and impact, and compares the first breach with the latest sample.
A missing metric is unknown. A reduced count alone does not prove causation.
The local morning briefing lists the top outstanding findings. View it in
John's next brief or the dashboard. There is no automatic external messaging.

## Authority and specialist jobs

The lowest project, schedule and activity level applies. The activity category
is owner-selected. Review the declared area and every output path. Categories
do not classify files automatically. The morning briefing is always local.

| Level | Maximum scheduled behavior |
|---|---|
| 0 Manual | No scheduled work |
| 1 Observe | Counts, measurements and local briefings |
| 2 Investigate | Triage, approved specialist assessments and offline checks |
| 3 Improve | Isolated proposals with offline tests and independent review |
| 4 Deliver | Hand a verified candidate to a pinned delivery adapter |
| 5 Operate | Run a separately declared deployment adapter after delivery |

Without a job profile work stays local. To approve a bounded investigation,
first configure the schedule, limits and permissions. Save an owner-controlled
JSON file outside the room log. Choose a future expiry within 31 days and
review actual files and data sharing. This example uses Claude and requires
a positive `daily_budget_cents` in addition to the call allowance.

```json
{
  "goal": "Investigate recurring interruptions and propose a reproduction",
  "story": "voice-42",
  "via": "claude",
  "roles": ["penny", "aria", "tess"],
  "include": ["docs/voice.md"],
  "claude_call_cents": 25,
  "expires": "2027-01-05T12:00:00Z"
}
```

```bash
python3 "$tools/engineering.py" --project . preview-job daily_review profile.json
python3 "$tools/engineering.py" --project . approve-job daily_review profile.json --approve DIGEST
python3 "$tools/engineering.py" --project . revoke daily_review
```

A digest binds inputs, project, policy, role definitions, route and adapters.
It does not confer permission. All listed specialists receive selected inputs,
the goal and current numeric measurements. Calls use the existing bounded CLI
adapter. Account settings still apply. Reservations are conservative and never
refunded. Codex requires explicit `allow_unpriced_codex` and a zero dollar
budget because the adapter cannot enforce a dollar cap. Limits apply to this
project's scheduled work, independently of manual Phase 7 plans.
Use a distinct story. Active claims and conflicting or held story work prevent
dispatch. The scheduler never updates story status, bus, role memories or holds.

For offline checks add a full current Git `base` and an absolute executable
`check` path. Set `run_offline_tests`. For improvements add `outputs` (exact
project paths), set roles to `["dave"]` and enable `modify_code`. Include source
files explicitly. Only project metric breaches trigger edit proposals. Room
counts alone cannot trigger edits. Dave receives
review feedback on bounded retries. Remy and Tess receive the proposed files
and test result independently. The check must reproduce a failure on the pinned
baseline and pass on the candidate. A successful improvement consumes its
grant. An uncertain or interrupted job also loses its grant and needs manual
reconciliation. Retained detached worktrees need manual
inspection. For delivery set `commit` and `push` permissions and supply
`deliver`. Deployment additionally needs `deploy` and `production_writes`
permissions and a `deploy` executable. No delivery or deployment adapter is
provided or enabled by default.

Adapters are trusted executable files pinned by absolute path and SHA-256.
They receive one argument (`baseline`, `candidate`, `deliver` or `deploy`)
and run in the isolated checkout. Exit zero means success. For test checks
exit one means a reproduced failure. Other codes indicate execution errors.
The owner must
provide isolation for tests of untrusted code, control credentials, verify
exact permitted files and targets, and enforce idempotence for external work.
Git worktrees alone are not security sandboxes. Never use a model-generated
script as an adapter. Inspect local evidence separately from production results.
