# Scrum Team Shared Protocol

This document defines the shared conventions that ALL agents in the scrum team follow.
It is referenced by each agent's instructions but is NOT installed — it's a design reference.

## What Gets Installed

Shared role sources in `agents/` are composed with `shared/coordination.md` and
host adapters by `scripts/build.py`. Install from the generated packages:

- Claude Code uses `.claude/agents/{name}.md` and `.claude/skills/john/` in the selected project by default.
- Codex uses `.codex/agents/ai-scrum-{role}.toml` and `.agents/skills/john/` in the same project.
- ChatGPT: the skills-only plugin at `generated/chatgpt/ai-scrum-team/`.

John runs as the main-session skill. Five specialists are delegated through
native host tools. Installed definitions contain all shared rules; OpenAI skills
bundle role references for hosts without named custom agents. No source-checkout
access is required at runtime. See README for model and destination configuration.

## In-session updates

In a trusted installed package, John runs the following checks automatically.
Use the actual skill path and the main project root. The first command works
before the room exists. The revision belongs to this conversation alone.

```bash
python3 "$skill/scripts/team.py" --project "$root" --as john orient
python3 "$skill/scripts/team.py" --project "$root" --as john --seen "$revision" brief
```

`orient` returns the check directly. John's `brief` puts it first under
`orientation`. An absent revision asks for orientation. A changed one requests
reorientation. Only a verified matching revision returns `current`. Compare
the generated inventory against actual managed files. Inspect `modified` for
local overrides or an interrupted update before acknowledging a revision.
Missing files or an unreadable inventory prevent verification. These hashes
identify changes and do not authenticate an installation.

Pass `--seen "$revision"` before John's write commands to reject a changed
installation before opening the room. Older callers without the option remain
compatible. The token stays out of room events and retry keys. Keep installs
serialized with writers. A check cannot stop an already running worker.

## Shared-state ownership

John is the sole writer of status and bus files. Specialists return their proposed
story transitions and attributed messages; their role still owns the decision.
John rereads state, checks the result belongs to the current assignment, and
applies each result once. Concurrent copies of a role use one memory writer;
other copies return memory changes. Assign disjoint artifact files or isolated
worktrees for concurrent edits. Keep one active orchestrator per project and
finish/stop workers before switching hosts. This is not a filesystem lock.

## Per-Project Directory Structure

On first boot in any project, John creates this structure under the project's working directory.
It lives at the top level, independent of host configuration directories. Host
filesystem permissions still apply:

```
.scrum/
  status.md                  # Single source of truth: epics, stories, states
  bus/
    YYYY-MM-DD.md            # Daily message bus (one file per day, old ones pruned)
  room/                     # Optional ordered JSON records for messages and work
  memory/
    team.md                 # Decisions, preferences and lessons curated by John
    .john.md                # John's project-specific understanding
    .penny.md                # Penny's project-specific understanding
    .aria.md            # Aria's project-specific understanding
    .dave.md                # Dave's project-specific understanding
    .remy.md             # Remy's project-specific understanding
    .tess.md                # Tess's project-specific understanding
  docs/
    architecture.md          # Architecture decisions & system design
    tech-specs/              # Technical specifications per epic
      epic-{N}-spec.md
    test-strategy.md         # Tess's test strategy
```

> **Migration:** Earlier versions stored this tree under `.claude/scrum/`, and named the team
> Fenny/Disha/Parminder/David/Harpreet/Murat. On first boot John detects a legacy `.claude/scrum/`
> and moves it to `.scrum/`, and renames any old-named `.scrum/memory/.{old-name}.md` files to the
> current names — preserving all history. See the First Boot Protocol below.

## Team room

Each John skill bundles `scripts/team.py`. Use a trusted copy with Python 3.9+
and one shared POSIX filesystem supporting directory locks and hard links.
John initializes `.scrum/` first. Read-only queries leave an absent room absent.
For a default project install, run these inspection commands from the main root.

```bash
room="$PWD/.agents/skills/john/scripts/team.py"
python3 "$room" --project "$PWD" --as john overview
python3 "$room" --project "$PWD" --as john overview --open
python3 "$room" --project "$PWD" --as john board --story 1.2
python3 "$room" --project "$PWD" --as john feed --after 0
python3 "$room" --project "$PWD" --as john history --story 1.2
python3 "$room" --project "$PWD" --as john board
```

The Claude Code copy is at `.claude/skills/john/scripts/team.py`. Pass the
absolute main root to every worker, including workers in other checkouts.
The helper serializes changes and publishes one numbered JSON file per event.
Inboxes and the board are views of that history. Preserve the whole directory
across sessions. Stop and reconcile a damaged or incomplete history.
Participant IDs and edit boundaries rely on cooperation. Anyone with access
can read the records. Keep credentials and private payloads out of messages.

### Optional local coordinator

John can delegate a bounded plan through the [coordinator](docs/coordinator.md).
The coordinator takes a nonblocking exclusive lock on the project state directory
while running. This excludes another coordinator, not native host sessions.
Each new plan pins the assignment revisions and input fingerprints. An ordinary
claim is followed by a durable call reservation before launching a CLI process.
A submission, question, peer answer or failure links back to that reservation.
The assigned role retains authorship of replies. The runner records its own
lifecycle events separately and never accepts work or updates sprint status.

A stopped or expired worker keeps its claim until reconciled. For a hard crash,
a reservation without a result is uncertain. Check the CLI, actual worktree
and billing before recovering. Do not infer that the worker died when its
coordinator did. Keep the full room history on handoff, including runner events.
Move to another host only after stopping the coordinator and outstanding workers.

### Conversations

Use `--as` with the assigned participant ID. For example, Dave can run
`send tess "Can you reproduce on the new revision?" --story 1.2 --channel testing --kind question --key reproduce-12`.
Tess checks `inbox` and uses `reply 5 "Yes, the empty case still fails"` if the
question was event 5. Only the addressed owner can close a question. A copied
teammate can contribute evidence. Use `history --thread 5` for the exchange,
`overview` for pending questions and `inbox` for queued work and incoming messages.
For incremental inbox reads, use `--after N` with the highest processed message
`id` or assignment `updated` value. A release or accepted dependency refreshes
the queued assignment while preserving its original ID.
Supply the same sender, arguments and `--key` on a retry to avoid duplicate events.

John routes actual host notifications or follows up with inactive workers.
Files alone cannot initiate a turn. If the room is unavailable, use native peer
messages or John's relay and keep important decisions in the Markdown record.
In read-only sessions skip all writes, including room updates and bus pruning.

### Ownership and recovery

1. John queues distinct assignments with unique IDs, for example
   `assign fix-12 dave "Fix parser" --story 1.2 --files src/parser.py` and
   `assign review-12 remy "Review combined change" --story 1.2 --depends fix-12`.
   Omit edit paths for read-only deliverables. Declare prerequisites first.
2. The owner checks `inbox` and runs `claim fix-12`. Prerequisites must be
   accepted. Active and submitted tasks reserve their declared paths and
   descendants in the same workspace. For overlapping work, serialize edits
   or have John arrange a separate Git worktree and claim with
   `--worktree /absolute/checkout`. The helper checks membership in the same
   repository. It does not create, integrate or delete worktrees.
3. The owner submits evidence with the exact claim ID, for example
   `submit fix-12 "Diff in src/parser.py, parser tests passed" --claim 7`.
   John verifies the integrated files before running
   `accept fix-12 "Checked combined diff" --claim 7`. This releases dependent
   work. Remy and Tess still own review and testing verdicts.
   For checked files, append `--check-files src/parser.py tests/parser.py` to
   the submit command. The helper records the named files' SHA-256 hashes in
   the claimed checkout and compares them with the main checkout at acceptance.
   A missing or changed file leaves the submission pending. Compare review
   and test fingerprints, inspect any differences and repeat affected checks.
   Append `--match review-12` to the final test acceptance to require exactly the
   same named files and hashes as that accepted review of the same story.
   Hashes cover only named files and do not attest that a test ran.
4. After interruption, check the board, current files and actual workers.
   Once the owner has stopped and partial work has been accounted for,
   John can use `release fix-12 "Worker stopped, patch preserved" --claim 7`
   to requeue that assignment. The next claim has a new ID. Never blindly
   reclaim work on a timer or use a prior submission to finish a later attempt.

### Assignment holds

Commands below follow `python3 "$room" --project "$PWD" --as john`. Use
`board` to read the actual `updated` and `claim` IDs. The numbers in examples
are illustrative. Recheck before acting on a stale version. Use `--key` for
identical retries. A retry receipt refers to the original event, so check the
latest board before starting anything.

| Command | Effect | How work resumes |
|---|---|---|
| `block fix "Test fixture missing" --at 8` | Technical obstacle | John records resolution using `resume fix "Fixture restored" --at 9` |
| `defer fix "Owner postponed" --at 8` | Work deliberately set aside | Fresh owner approval |
| `await-owner fix "Select the data contract" --at 8` | Owner decision needed | Fresh owner approval |
| `cancel fix "Removed from scope" --at 8` | Closed without acceptance | Terminal. Replan dependent work explicitly |
| `resume fix "Approved for this release" --at 9 --approval "Owner request, date and reference"` | Requeues a held task | Check prerequisites and take a fresh claim |

John may hold or cancel a queued, active or submitted assignment. For active or
submitted work, verify the worker stopped, reconcile any files, then also supply
`--claim N`. These commands invalidate that claim and its submission. Earlier
events remain available in the log. A blocked task can become deferred or
awaiting-owner. A deferred or awaiting-owner assignment can only be resumed
with approval or cancelled. Accepted and cancelled tasks stay closed. Only
acceptance satisfies a dependency. Ordinary `release` is for immediate retry.

The helper checks participant labels, versions and nonempty approval references.
It cannot authenticate the user, verify consent, or stop a running process.
John must verify the actual owner instruction. Never use a new assignment,
a written memory or an automatic timeout to bypass a hold.

### Knowledge records

The numbered JSON events are the durable sources. No database, background job
or state migration is needed. Keep Markdown summaries and reference the event
IDs in handoffs. A record name is stable and unique across a project. Use a
role prefix for specialist knowledge. All entries are visible to people with
room access. Do not save secrets or sensitive user material.

Example for a disposable room, using the actual event IDs and evidence from
your project when working with real decisions.

```bash
python3 "$room" --project "$PWD" --as john remember csv-encoding "Read UTF-8" \
  --kind decision --why "All samples used UTF-8" --alternative "Detection guessed incorrectly" \
  --dissent "Tess wanted a wider sample" --source "Fixture report in PR 42" \
  --revisit "New data supplier" --review-on 2027-06-01
python3 "$room" --project "$PWD" --as john recall --name csv-encoding
python3 "$room" --project "$PWD" --as tess flag csv-encoding "UTF-16 sample arrived" \
  --source "Fixture B in PR 57" --at 14
python3 "$room" --project "$PWD" --as john recall --name csv-encoding --history
```

- John curates shared `decision`, `preference`, `lesson` and `mistake` records.
  Cite the owner's actual words or a dated reference for a preference. Each
  primary role can store its own lessons and mistakes. John uses `--scope john`
  for personal notes. Numbered copies return notes to their primary writer.
- Supply a summary, `--why`, `--source` and `--revisit`. Repeat `--source`,
  `--alternative` and `--dissent` for multiple items. Decision records require
  alternatives and dissent, including an explicit statement when none was
  recorded. `--source event:12` checks that event 12 exists. Recheck the
  substance of the evidence yourself. Other references are free text.
- A flag from any participant or the start of the UTC `--review-on` day marks
  a record `review-needed`. John and specialists evaluate free-text revisit
  conditions against actual changes. A flag never grants permission to act.
- To correct or reaffirm a record, the author repeats the full `remember`
  command with `--replaces N`, using the latest `updated` ID including flags.
  Scope and kind stay fixed. To withdraw it, use
  `retire csv-encoding "Importer removed" --source "PR 83" --at N`.
  Retired versions remain in history. Restoring one requires an explicit new
  version referencing the retirement. Concurrent stale writes are rejected.
- `brief` returns open assignments, ready and held IDs, pending questions,
  current guidance, review warnings and historical decision message IDs.
  Specialists see their own assignments and relevant questions. John's brief
  covers all assignments. Both include shared and own-role knowledge.
  `--story` restricts work and includes project-wide plus story-local knowledge.
- `recall` searches all roles by default. Combine `--role` (also includes team),
  `--story`, `--name`, `--kind` and `--query`. Versions are resolved before
  filtering. `--history` includes superseded and retired records. `--legacy`
  also returns ordinary decision messages tagged `unverified`. Validate them
  against current facts before adding any as structured guidance.

## Message Bus Protocol

### Format

Each daily bus file (`bus/YYYY-MM-DD.md`) uses this format:

```markdown
# Scrum Bus — YYYY-MM-DD

## [HH:MM] SENDER -> RECIPIENT(S): Subject
SENDER: Message body here. Can be multiple lines.
Keep it concise but complete.

---

## [HH:MM] SENDER -> RECIPIENT(S): Subject
SENDER: Another message.

---
```

### Rules
- RECIPIENT can be: a specific agent name, `team` (broadcast), or `user` (escalation)
- Messages are append-only within a day
- Agents read the full day's bus on each invocation to catch up
- John prunes bus files older than 7 days on each boot
- Keep messages actionable — no filler

### Message Types (use as Subject prefixes)
- `[TASK]` — Assigning work
- `[STATUS]` — Progress update
- `[REVIEW]` — Review request or feedback
- `[QUESTION]` — Needs input from recipient
- `[DECISION]` — Recording a decision
- `[BLOCK]` — Something is blocked
- `[ESCALATE]` — Escalating to user

## Status File Format

Single file `.scrum/status.md`:

```markdown
# Sprint Status
Last Updated: YYYY-MM-DD HH:MM by {agent-name}

## Project
- Name: {project name}
- Tech Stack: {discovered tech stack}
- Test Command: {discovered test command}
- Build Command: {discovered build command}

## Epic {N}: {Title}
- Status: backlog | planning | in-progress | review | done
- Priority: P0 | P1 | P2
- Created: YYYY-MM-DD
- Owner: Penny

### Story {N}.{M}: {Title}
- Status: backlog | drafted | ready | in-progress | review | testing | done | blocked
- Assigned: {agent-name or unassigned}
- Priority: P0 | P1 | P2
- Dependencies: [story IDs]
- Review Cycles: 0
- Acceptance Criteria:
  - [ ] AC1
  - [ ] AC2
- Notes: {any relevant notes}
```

## First Boot Protocol

### Orientation before execution

John verifies the actual project root, applicable instructions, active host,
available tools, loaded role definitions, shared state, and outstanding work.
The presence of both host directories is valid and does not identify the active
runtime. First use and instruction upgrades require real orientation assignments
for all five specialists. Host switches use a small real delegation check and
focused revalidation; ordinary resumes reuse findings and recheck current state.

Penny checks product/backlog context; Aria checks architecture/specs; Dave checks
source layout and build prerequisites; Remy checks conventions and existing work;
Tess discovers tests and runs a proportionate local smoke check when available.
Reports distinguish commands discovered, checks actually run, and unverified
prerequisites. Orientation does not authorize feature changes or blanket installs.

John records `## Boot readiness` in his existing memory: workspace/host,
definition sources, state selection, real role results, checks, repairs, unresolved
issues, and `ready`, `limited`, or `blocked` for the requested work. He appends a
bus status without changing story schemas. No file access means no claim of
persistence; no delegation means planning assistance rather than simulated agents.
A successful boot continues already-authorized work without another approval.

### Phase 0: Legacy Migration

**0a — Directory relocation.**
1. Reuse existing `.scrum/`; preserve/report any separate legacy trees.
2. If shared state is absent and exactly one of `.claude/scrum/` or `.codex/scrum/`
   exists, move that tree to `.scrum/` without changing host configuration.
3. If both legacy trees exist without shared state, preserve them and resolve the
   intended source with the user (honor an already-explicit choice). Never merge
   histories or create a fresh empty sprint over them.
4. Missing runtime directories and role memory can be recovered. Missing status
   with existing history needs evidence-based reconstruction, not an empty backlog.

**0b — Agent-name relocation.** The team was renamed in two waves — the original
Fenny/Disha/Parminder/David/Harpreet/Murat to neutral names, then the Developer from Dev to Dave — and is
now John/Penny/Aria/Dave/Remy/Tess. For each rename, move the old memory file to the new name when the old
exists and the new does not (`.fenny.md`→`.john.md`, `.disha.md`→`.penny.md`, `.parminder.md`→`.aria.md`,
`.david.md`→`.dave.md`, `.dev.md`→`.dave.md`, `.harpreet.md`→`.remy.md`, `.murat.md`→`.tess.md`) and note
the migration on the bus. Idempotent; runs on every boot, not just first boot.

### Phase 1: John Bootstraps
1. Check if `.scrum/` exists in the project
2. If NOT: Create the full directory structure
3. Read the codebase at a high level (README, package.json/Cargo.toml/pyproject.toml, directory structure, CLAUDE.md if present)
4. Write his understanding to `.scrum/memory/.john.md`
5. Initialize `.scrum/status.md` with project metadata

### Phase 2: John Spawns Team for First Boot
John delegates each specialist (via native host tools) with instructions to:
1. Read the codebase from their role's perspective
2. Read John's memory for baseline context
3. Write their own memory file to `.scrum/memory/.{name}.md`
4. Return a `[STATUS]` message to John confirming boot complete

> **Specialists never migrate.** Migration is John's job alone (Phase 0). If a specialist is invoked
> directly (not via John) and finds a legacy layout — no `.scrum/` but a legacy
> `.claude/scrum/` or `.codex/scrum/`, or
> a `.scrum/` whose memory files still use the old agent names — it must NOT bootstrap fresh, since that
> would orphan the legacy data. It stops and asks the user to invoke John first.

### Phase 3: Subsequent Invocations
On every subsequent invocation, each agent:
1. Reads their own memory file (`.scrum/memory/.{name}.md`)
2. Reads the current day's bus file for new messages
3. Reads `status.md` for current sprint state
4. Checks team lessons, outstanding questions and assignments before working
5. Performs the task and updates memory if understanding changed and writes are allowed
6. Returns relevant messages to John for the bus

## Agent Memory File Format

```markdown
# {Agent Name}'s Project Understanding
Last Updated: YYYY-MM-DD HH:MM

## Project Overview
{High-level what this project is and does}

## Tech Stack
{Languages, frameworks, databases, etc.}

## Directory Structure
{Key directories and what they contain}

## {Role-Specific Sections}
{Each agent adds sections relevant to their role}

## Key Decisions Log
{Important decisions made during this project}

## Lessons Learned
{What worked, what didn't, patterns to follow/avoid}
```

## Agent Spawning Protocol

When John delegates a specialist through the host’s tools, he MUST include:
1. The agent's memory file content (read it first)
2. Today's bus messages (read the bus file)
3. Current status.md content
4. The specific task/instruction
5. The project working directory path
6. Assignment label, allowed files, and designated memory writer
7. Participant IDs, available host addresses, main project root and trusted room helper when available

This ensures each sub-agent has full context despite running in a separate context window.

## Conflict Resolution Protocol

1. Ask the responsible specialist directly with the story, evidence and specific question. Use John's relay when necessary.
2. After two unresolved exchanges, give John both positions. Escalate conflicting requirements and safety issues immediately.
3. John mediates with the role who owns the decision and asks the user about unresolved trade-offs.
4. John records the decision, material dissent, evidence and next owner on the bus and keeps durable lessons in team memory.

## Story Lifecycle

```
backlog → drafted (Penny writes story + ACs)
        → ready (Aria approves technical approach)
        → in-progress (Dave implements)
        → review (Remy reviews code)
        → testing (Tess tests)
        → done (all checks pass)
        → blocked (at any stage, with reason)
```

## Review Cycle Protocol

1. Dave completes implementation → John records `review`
2. Remy reviews → either approves (→ `testing`) or sends back with feedback
3. If sent back: Dave fixes, re-submits for review
4. John increments Review Cycles once per failed review or test handoff; after 3 failed cycles he escalates to the user
5. John appends Remy’s attributed feedback to the bus so the team learns

## Testing Protocol

1. Tess reviews story specs BEFORE Dave implements (shift-left)
2. Tess writes test strategy and test cases
3. After Dave implements: Tess runs all tests
4. For UI work: Tess uses available browser automation and reports any unverified paths
5. Tess reports: pass/fail, coverage, edge cases found
6. Tess can block a story from `done` if quality is insufficient
