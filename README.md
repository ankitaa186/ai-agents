# AI Agents

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Claude Code](https://img.shields.io/badge/Built_for-Claude_Code-blueviolet)](https://claude.ai/claude-code)
[![Agents](https://img.shields.io/badge/Agents-6-green)]()

**An AI-powered scrum team for Claude Code, OpenAI Codex, and capable ChatGPT workspaces.**

Start with **John**, the scrum master. He brings in the specialists your task
needs. They can question each other, work on separate files, challenge a design
and review the combined result. John keeps the sprint record and reports who
said what, which checks ran, and where you need to decide.

Plan [autonomous work](#run-an-approved-plan), follow the [live team room](#watch-the-team-room) or [ask a second provider for a review](#ask-a-second-provider-for-a-review).

Already have this checkout? Run the following from `ai-agents`, replacing
`/dev/asdas` with your existing project. For a first install, follow the
[installation guide](#installation). For ChatGPT, use the [plugin package](#chatgpt-package-and-capability-limits).

```bash
./install.sh --project /dev/asdas
```

Open the target project. In Codex, try the following prompts
one at a time. Use `/john` in Claude Code or select the John skill where available.

```text
$john Initialize the team. Check whether two specialists can exchange a question and answer.
$john Have Penny and Aria challenge the next story before we build it.
$john Pair Dave and Tess on the approved fix. Have Remy review the combined diff and Tess rerun the tests.
$john Run a stand-up. Who is blocked, what changed and what needs my decision?
```

**What pairing looks like.** In a disposable project, Tess reported eight failures
and asked Dave to fix the formatter. Dave asked for a case above 59 minutes.
Tess confirmed that 3,600 seconds should display as `60:00`.
Dave fixed the code and asked Tess to rerun her tests. Remy reviewed the combined
change independently. Tess then verified all three test methods passed.

That exercise used separate workers with installed role instructions. First boot
checks the capabilities of your own client. Installing the files needs Bash.
The optional shared room uses Python 3.9+ and a shared POSIX filesystem.

See [Beacon Bay](examples/beacon-bay/README.md) for a playable offline game
developed over five loops, with the product decisions and checks from each round.

---

## Table of Contents

- [The Team](#the-team)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Installation](#installation)
- [Usage](#usage)
- [Per-Project Structure](#per-project-structure)
- [Message Bus](#message-bus)
- [Memory System](#memory-system)
- [Story Lifecycle](#story-lifecycle)
- [Configuration](#configuration)
- [Contributing](#contributing)
- [License](#license)

---

## The Team

| Agent | Role | Color | Personality |
|-------|------|-------|-------------|
| **John** | Scrum Master & Orchestrator | `green` | Warm but efficient. Never writes code. Spawns and coordinates all agents. |
| **Penny** | Product Manager | `blue` | User-focused. Breaks goals into epics and stories with precise acceptance criteria. |
| **Aria** | Architect | `cyan` | Deep technical thinker. Owns system design, tech specs, and feasibility review. |
| **Dave** | Developer | `yellow` | Methodical implementer. Follows conventions, writes clean production code. |
| **Remy** | Code Reviewer | `red` | Quality gatekeeper. Thorough but fair. Will block bad code without hesitation. |
| **Tess** | Tester | `magenta` | Quality obsessive. Writes all test types. Performs live UI testing when needed. |

John is the only agent you need to invoke directly. He spawns the rest as
subagents through the host’s delegation tools, passing each one project context.
John runs in the main conversation through the `john` skill, not as a subagent.

---

## How It Works

1. **You describe what you want.** Talk to John naturally -- a feature, a fix, an entire project.
2. **John spawns Penny** to write the epic and break it into stories with acceptance criteria.
3. **Aria reviews** each story for technical feasibility, writes a tech spec, and marks stories as "ready."
4. **Dave implements** ready stories, one at a time or in parallel when they touch different files.
5. **Remy reviews** Dave's code -- approves or rejects with specific, actionable feedback.
6. **Tess tests** approved stories against the acceptance criteria and edge cases.
7. **John tracks it all**, updates status, mediates conflicts, and reports progress to you.

## Architecture

The team works inside a host session. No server or background service is required.

- **Peer conversations.** Workers contact each other through available host tools.
  John can resume an idle recipient or relay a message. If delegation is missing,
  John reports the limitation and can help with planning.
- **Shared room.** Each substantively different message or assignment becomes a
  numbered event under `.scrum/room/`. Workers can inspect their inbox, reply
  to a question, and claim a task when its prerequisites are accepted.
  Saving a message cannot wake a worker.
- **Parallel edits.** The board checks for overlapping file and directory claims
  in one checkout. John can serialize work or arrange separate Git worktrees.
  Review and final testing operate on the integrated change.
- **Continuity.** One active John owns sprint status, the daily bus and shared
  lessons. He checks unfinished work against actual files and workers on resume.
  Another host can take over after the first session has stopped.

John shows all recorded exchanges in **team-room** mode by default. Existing
projects keep their saved preference. Ask John for **quiet** to see decisions,
blockers and results, or **collaborative** to include questions, answers,
challenges and meeting outcomes. These choices filter John's updates.
They do not hide records or change the host interface. See the
[room commands and recovery rules](PROTOCOL.md#team-room).

---

## Installation

### 1. Choose your project

Use Bash and an existing project directory. You need Git to clone this repository.
The install script copies prebuilt team definitions. Install your chosen coding
client separately. For the optional shared room, use Python 3.9+ on shared POSIX
storage. Without it, the team can use available host messaging or John's relay.

Clone this repository once, outside the project where you want the agents.
If you already have a checkout, open it and skip the clone.

```bash
git clone https://github.com/ankitaa186/ai-agents.git
cd ai-agents
```

In the examples below, replace `/dev/asdas` with the absolute path of your project.
Keep running the installer from the `ai-agents` checkout. Without `--project`,
it targets the current Git root, which here would be `ai-agents` itself.

### 2. Preview and install

```bash
./install.sh --project /dev/asdas --status
```

Check that the output says `Project state root: /dev/asdas`. The preview is
read-only. On a fresh install, `Missing` entries are expected. For an existing
setup, review any `Different` files and planned state migration before continuing.
Stop any active John sessions and workers in that project before upgrading.

```bash
./install.sh --project /dev/asdas
./install.sh --project /dev/asdas --status
```

The defaults are `--target all --scope project`. Both Claude Code and Codex
get project-local definitions. Existing user installations are left alone.
After installation, expect `Matching` for each selected file. A fresh project
gets its `.scrum/` state when you initialize John.

| Client | Installed under `/dev/asdas` |
|--------|-------------------------------|
| Claude Code | `.claude/agents/{name}.md` and `.claude/skills/john/` |
| Codex | `.codex/agents/ai-scrum-{role}.toml` and `.agents/skills/john/` |
| ChatGPT | Use the [separate ChatGPT plugin](#chatgpt-package-and-capability-limits) |

### 3. Start John and verify the team

Open **the target project** in a fresh client session. For a CLI, run
`cd /dev/asdas` before starting the client. Enter one of these prompts in the
main conversation, outside the shell.

**Codex** — select the `john` skill or use this CLI prompt.

```text
$john Initialize the team. Verify each role and test peer messaging. Report readiness without starting a sprint.
```

**Claude Code** — invoke the skill in the main session. The `john.md` entry
under `/agents` is a compatibility reference.

```text
/john Initialize the team. Verify each role and test peer messaging. Report readiness without starting a sprint.
```

Look for `ready`, `limited` or `blocked` and the evidence in
`.scrum/memory/.john.md` under `Boot readiness`. Ask which two workers
exchanged a question and answer and whether John had to relay it. A file
match checks installation only. If John is missing, check the project path
and scope with `--status`, then reopen the client in that project. If a client
can load John but lacks delegation, use planning assistance until you have a
workspace with the required tools. See [verification](docs/verification.md).

### Update, reuse or uninstall

From your existing `ai-agents` checkout on `main`, get the latest version
and inspect the target again.

```bash
git pull --ff-only
./install.sh --project /dev/asdas --status
```

Choose **one** action. Finish or stop workers and the coordinator before
replacing their files. You can keep the main conversation open.

| Goal | Command |
|------|---------|
| Update both project packages and back up changed files | `./install.sh --project /dev/asdas --update` |
| Preserve customizations and fill missing files | `./install.sh --project /dev/asdas --reuse` |
| Install only Claude Code definitions | `./install.sh --project /dev/asdas --target claude` |
| Install only Codex definitions | `./install.sh --project /dev/asdas --target codex` |
| Maintain existing installations in their detected scopes | `./install.sh --project /dev/asdas --target auto --scope auto` |
| Install both packages for your user across projects | `./install.sh --project /dev/asdas --scope user` |
| Remove just the project Codex package | `./install.sh --project /dev/asdas --target codex --uninstall` |
| Remove both project packages and keep project history | `./install.sh --project /dev/asdas --uninstall` |

### Updates in an open conversation

Continue speaking to John normally. On each John turn, before dispatch and at
handoff, John checks the active installation against the revision last verified
in this conversation. A change prompts him to reread the skill, check roles
and tools, reconcile the team brief and continue within the original request.
This check preserves holds and runs without starting workers or writing memory.
It works even if the release number stays the same. Backups are ignored.

The first upgrade reaches older conversations through their next installed
`brief` call or when the host loads the new skill. An idle conversation cannot
be interrupted. A host still using cached instructions that never reads the
updated files may need a skill reload or a new session. With no trusted Python
or file access John reports what he can verify. This checks local files only.
It never fetches a release or changes host settings.

### Existing installations and repository scope

The installer detects this team's agent/skill files separately for Claude and
Codex, at both user and project scope. An unrelated `.claude/` or `.codex/`
directory alone is not treated as a scrum installation. The default scope is
`project`. With explicit `--scope auto`, reuse each host's project installation
if present, otherwise its user installation. If both scopes exist for one host, the project copy is selected and
the user copy is left untouched. When adding a new host to an existing project
installation, it joins that project; otherwise new installations use user scope.
With no detected installation, `--target auto` falls back to Claude Code for
installation. Use the defaults for a new dual-host project. Even with
`--scope user`, migration applies to the project selected by `--project`.

Project installs use `.claude/agents/`, `.claude/skills/john/`, `.codex/agents/`,
and `.agents/skills/john/` under the project root. Both setups can coexist and
share **one `.scrum/` tree**. By default, project resolution uses the current Git
root, so running from a nested directory does not create a second state tree.
Outside Git, it uses the current directory. `--project /path/to/repo` overrides
that choice. Host settings and unrelated agents are left alone.

Matching files are reused without rewriting them. Changed files are backed up
as `*.bak.*` before updating. `--reuse` also retains differing files and legacy
agent definitions; use `--update` when ready to retire the old names. Reuse does
not certify that custom instructions follow the latest protocol.

State handling is independent of which host definitions are installed:

- Existing `.scrum/`: reuse it; leave any legacy trees untouched and report them.
- Only `.claude/scrum/` or `.codex/scrum/`: move it to `.scrum/`, preserving contents.
- Both legacy trees without `.scrum/`: stop before changing anything. Select the
  intended history with `--state-source claude` or `--state-source codex`; the
  other tree is preserved. Histories are never automatically merged.
- Legacy memory names are renamed only if the destination does not exist.
  Colliding memories are preserved and reported.

`--status` never writes, and returns a nonzero exit code for a migration conflict.
Stop active workers before migrating; concurrent installers/orchestrators are
unsupported. Uninstall never migrates or removes project state. Add `--yes` to
skip its confirmation. When project and user installs coexist, uninstalling the
project copy leaves the user copy available; select `--scope user` to remove it.

For user installs, `CODEX_HOME` changes the Codex agent destination; skills use
`~/.agents/skills/`. `--prefix /temporary/directory` stages user installs under a
home-like root and ignores `CODEX_HOME`; it does not change the project path.
For isolated testing, supply a scratch `--project` as well.

### ChatGPT package and capability limits

The repository includes a skills-only OpenAI plugin, with a manifest and all
five role references plus the optional room tools. To prepare an upload archive (requires `zip`):

```bash
mkdir -p dist
(cd generated/chatgpt/ai-scrum-team && zip -r ../../../dist/ai-scrum-team.zip .)
```

This creates a package; it does **not** publish it or install it in your account.
If your workspace supports plugin upload, provide the ZIP through its plugin
installation flow. Select the `john` skill in a conversation with access to
your project and ask it to verify the workspace, role loading, command execution
and delegation before starting work. If the workspace has no plugin install
flow, use the Codex or Claude Code instructions above for a local checkout. A local
Codex install does not automatically install a ChatGPT plugin. See OpenAI's
[plugin migration guide](https://developers.openai.com/plugins/guides/submit-claude-plugin).

Full execution requires accessible project files, editing, command execution,
and real subagents. When those capabilities are unavailable, the skill provides
planning/review assistance and clearly reports the limitation. It never simulates
specialist reports or claims tests ran. Hosted workspaces need the code and
`.scrum/` tree transferred together when switching to another host.

To resume between Claude Code and Codex, finish or stop existing workers, open
the **same checkout**, and invoke John with “resume this sprint.” Parallel sessions
must not coordinate the same `.scrum/` tree.

### Run an approved plan

John can start an optional local coordinator for a finite set of assignments.
It can wake ready specialists, send a question to an approved peer, return
the reply to the original worker, and prepare edits in a separate Git worktree.
John still verifies each handoff before dependent work can proceed.

```text
John, preview a plan for the approved CSV stories. Show who gets which files,
the call limits and what needs my approval. Do not start workers yet.
```

[Prepare a plan and check the recovery rules](docs/coordinator.md). From an
initialized project with a plan, use the installed helper to inspect it.

```bash
tools=.agents/skills/john/scripts
python3 "$tools/coordinator.py" --project . preview plan.json
python3 "$tools/coordinator.py" --project . status
```

Use `.claude/skills/john/scripts` for Claude-only installations. A run needs
the exact preview digest and authorization to use the selected local accounts.
Claude-only plans support a dollar reservation limit. Codex requires explicit
consent to unpriced calls and cannot participate in a dollar-capped plan.
The call and time limits apply to both. A detached process can continue after
a chat closes when the host permits. No service starts on install.

### Configure schedules and autonomy

Continuous engineering is opt-in for each project. Pick any of these options.
They all read and update the same `.scrum/config.yaml`.

1. **Ask John** in the project. For example, “John, enable level 2 in
   America/Los_Angeles. Check health every six hours, review daily at
   6 AM and brief me at 8 AM. Keep finance manual. Show the effective schedule.”
2. **Use Team settings** in the private dashboard. Run
   `python3 .agents/skills/john/scripts/dashboard.py --project . --settings`,
   choose **Team settings**, preview the changes, then save.
3. **Edit the YAML file** using the [configuration example](docs/engineering.md).
   Check it with `python3 .agents/skills/john/scripts/engineering.py --project . show`.

Substitute `.claude/skills/john/scripts` for a Claude-only installation.
Levels range from 0 (manual) through observe, investigate, improve and deliver
to 5 (operate). The lowest applicable cap wins. A saved schedule needs an
explicitly started watcher or external timer. No model, edit or deployment
is authorized by selecting a level. The [operating guide](docs/engineering.md)
covers starting and stopping, numeric evidence, provider approvals, independent
checks, adapter contracts, spending limits and interrupted work.

### Watch the team room

Ask John to open the local dashboard or start it from an initialized project
on a POSIX machine with Python 3.9 or newer.

```bash
python3 .agents/skills/john/scripts/dashboard.py --project .
# For a Claude-only install use .claude/skills/john/scripts/dashboard.py instead.
```

Open the private loopback URL printed by the command. Choose a story, filter
conversations by channel or thread, and expand assignments for dependencies,
provider, evidence and acceptance. The page refreshes every 2.5 seconds. A
disconnected browser labels its last snapshot and retries. Role counts reflect
open assignments or messages sent in the selected story. They cannot establish
whether a worker is online.

By default the dashboard reads the room without starting agents or changing state.
It honors saved feed visibility. Task descriptions and evidence remain visible
in all modes. Keep the link private, avoid forwarding the port, and press
Ctrl+C to stop. The installer never starts a server.

### Ask a second provider for a review

One John can keep Dave in Codex and ask Claude Code for Remy’s independent
review, or do the reverse. This is optional. Installing both hosts never starts
a model. Use a trusted local checkout with Python 3.9+, a shared POSIX room,
and the selected provider’s authenticated CLI on PATH. A hosted ChatGPT workspace
without these capabilities cannot dispatch local CLIs.

After John has initialized the project, ask him to preview a consultation or
run these commands from the target project. For Claude’s install, set
`tools=.claude/skills/john/scripts`.

```bash
tools=.agents/skills/john/scripts
python3 "$tools/team.py" --project . --as john assign review-12 remy \
  "Check the parser for empty input and report limits" --story 1.2
python3 "$tools/dispatch.py" --project . review-12 --via claude --include src/parser.py
```

The preview lists the assignment, CLI, input hashes and timeout. Check the role
and file contents before adding `--run` to the last command. That sends the
installed role, task brief and explicitly included UTF-8 files (128 KiB total)
to the chosen CLI. Use `--via codex` for Codex. Never include secrets.
Each run can cost money under that CLI’s account. There is one call per run,
no automatic retry, and a 180-second default timeout (`--timeout 1` to `900`).
A timeout cannot guarantee remote cancellation or a spending cap.

Consultations use a fresh temporary working directory, Codex’s read-only
sandbox or Claude’s disabled tool set. Use trusted CLI settings and credentials.
This limits the intended review scope without providing OS isolation from all
local files. Prior messages, memory and dependency results are not forwarded
automatically. John relays any questions in a new assignment. Use native workers
for edits and independent test execution.

Read `board` to inspect the provider, claim and returned evidence. John checks
the result and uses the usual `accept` command. Changes to included files
invalidate the review. On a failed call the claim stays active. Check the CLI
and billing before John runs `release` with the claim number and reason.

---

## Usage

### First Boot -- Initializing a New Project

Navigate to any project and invoke John:

```
> john, initialize the scrum team for this project
```

John will:
1. Resolve the project root and read its instructions, purpose, and build/test setup.
2. Verify the active host, available tools, loaded roles, and existing work.
3. Reuse or safely migrate `.scrum/`; preserve both host setups and all history.
4. Give each specialist a real orientation assignment, within the host’s limits.
5. Record evidence, repairs, and remaining issues under `Boot readiness` in his
   memory, then report `ready`, `limited`, or `blocked` for the requested work.

Boot checks include a proportionate local smoke test where available. They do
not imply that the entire test suite passed. Missing tools or conflicting state
are reported precisely; the team is never simulated. Missing runtime directories
or memories can be recovered without resetting the backlog.

On later boots, John reuses the orientation and checks current state. Switching
hosts triggers a real delegation check and focused revalidation; instruction
upgrades trigger full orientation. Successful orientation continues work already
authorized by the user without another confirmation.

```
Scrum team initialized for my-web-app.
  Penny (PM): Ready -- identified 3 existing features and 5 product gaps
  Aria (Architect): Ready -- mapped architecture and tech debt
  Dave (Developer): Ready -- cataloged code patterns and build system
  Remy (Reviewer): Ready -- assessed code quality and standards
  Tess (Tester): Ready -- evaluated test coverage and frameworks

Awaiting your direction. What would you like us to build?
```

### Creating an Epic

```
> john, build a user authentication system with email/password login,
  registration, password reset, and session management
```

John spawns Penny, who drafts the epic and stories. Then Aria reviews for
technical feasibility. You get a plan to approve before any code is written.

### Running a Sprint

```
> john, start implementing the approved stories
```

John identifies dependency waves and begins spawning Dave for independent stories
in parallel. As each story completes, Remy reviews and Tess tests.

### Checking Status

```
> john, what's the sprint status?
```

```
Sprint Progress:

Epic 1: User Authentication [in-progress]
  Story 1.1: Set up auth database schema       [done]
  Story 1.2: Implement registration endpoint    [review -> Remy]  (cycle 1/3)
  Story 1.3: Implement login endpoint           [in-progress -> Dave]
  Story 1.4: Add password reset flow            [ready]
  Story 1.5: Add session management             [ready, depends on 1.2]

Next actions:
- Waiting for Remy's review of 1.2
- Dave is implementing 1.3
- 1.4 can begin once Dave is free

Blockers: None
```

### Talking to a Specific Agent

Within a John session, address any specialist by name and John routes the request:

```
> penny, reprioritize the backlog -- password reset is more urgent than sessions
> aria, should we use JWT or session cookies?
> remy, what patterns have you seen in this codebase?
```

You can also explicitly ask John to relay the message and context:

```
> john, ask Aria about the database indexing strategy
```

---

## Per-Project Structure

On first boot, John creates this structure inside your project:

```
.scrum/                         # Shared runtime data; host permissions still apply
  status.md                     # Single source of truth for sprint state
  bus/
    2026-04-15.md               # Today's message bus (one file per day)
  room/                         # Numbered JSON events, created on first room write
  memory/
    team.md                     # Shared decisions and lessons curated by John
    .john.md                    # John's project understanding
    .penny.md                   # Penny's product analysis
    .aria.md                    # Aria's architecture notes
    .dave.md                    # Dave's implementation knowledge
    .remy.md                    # Remy's code quality observations
    .tess.md                    # Tess's test strategy and findings
  docs/
    architecture.md             # Architecture decisions and system design
    tech-specs/
      epic-1-spec.md            # Technical specification per epic
    test-strategy.md            # Tess's test strategy document
```

The sprint documents are Markdown. Keep room events intact and in order.
Review project records for sensitive content before sharing or committing them.

---

## Message Bus

Specialists return messages to John, who appends them to a daily message bus file at `.scrum/bus/YYYY-MM-DD.md`.
Messages are append-only within a day. Files older than 7 days are pruned on boot.

### Format

```markdown
# Scrum Bus -- 2026-04-15

## [14:32] John -> team: [STATUS] Sprint started
John: Beginning implementation of Epic 1. Dave is picking up Story 1.1.

---

## [14:35] Dave -> team: [STATUS] Story 1.1 complete
Dave: Implemented auth database schema. Files changed: src/db/schema.sql,
src/models/user.ts. All existing tests passing. Ready for review.

---

## [14:38] Remy -> Dave: [REVIEW] Story 1.1 approved
Remy: Schema looks clean. Good use of foreign keys and indexes. One
suggestion: consider adding a created_at default. Moving to testing.

---

## [14:42] Tess -> team: [STATUS] Story 1.1 tests passing
Tess: 12 tests written, all passing. Coverage: schema validation, constraint
enforcement, migration rollback. Story 1.1 is done.

---
```

### Message Types

| Prefix | Purpose |
|--------|---------|
| `[TASK]` | Assigning work to an agent |
| `[STATUS]` | Progress update or completion report |
| `[REVIEW]` | Code review feedback (approve or reject) |
| `[QUESTION]` | Requesting input from another agent |
| `[DECISION]` | Recording a team decision |
| `[BLOCK]` | Flagging a blocker |
| `[ESCALATE]` | Escalating to the user for input |

---

## Memory System

### Picking up work after a break

Ask John for a recorded stand-up in a fresh session.

```text
John, what can we safely pick up, what did I put on hold, and which decisions need review?
John, why did we choose this parser? Show the alternatives, objections and evidence.
John, remember the regression Tess found so we check for it on the next change.
```

The team stores decisions, preferences, lessons and mistakes as ordered events
in the project's existing `.scrum/room/`. The same records follow the project
between hosts. A new decision includes its rationale, alternatives, dissent,
evidence and reconsideration conditions. New evidence or a review date can
move a record out of the current guidance until its author reviews it.
The dashboard shows shared knowledge and assignment holds. Role-specific notes
remain available through the helper.

From an initialized project, inspect the record without starting any workers.

```bash
room=.agents/skills/john/scripts/team.py
python3 "$room" --project . --as john brief
python3 "$room" --project . --as john recall --kind decision --query parser --history --legacy
python3 "$room" --project . --as tess brief --story 1.2
```

For Claude-only installations use `.claude/skills/john/scripts/team.py`.
John can block, defer, await an owner decision or cancel work. A deferred
assignment stays out of worker inboxes and dispatch until John records fresh
owner approval. Cancelling a prerequisite cannot unlock its dependents.
See the [command guide](PROTOCOL.md#assignment-holds) for transitions and
[knowledge records](PROTOCOL.md#knowledge-records) for updating or correcting memory.

**Upgrading an existing team** — finish or stop workers, then run
`./install.sh --project /dev/asdas --target all --scope project --update` from
the source checkout, substituting your project. Ensure the active client reads
the updated `brief` before resuming. [Older helpers](MIGRATION.md#assignment-holds-and-project-memory)
cannot enforce the new holds.

### Existing Markdown memory

Each agent maintains a per-project memory file at `.scrum/memory/.{name}.md`.
Memory is written on first boot and updated whenever an agent's understanding of the
project changes.

### What Each Agent Remembers

| Agent | Focus Areas |
|-------|-------------|
| **John** | Project metadata, team coordination notes, key decisions, build/test commands |
| **Penny** | User personas, product gaps, feature inventory, prioritization rationale |
| **Aria** | Architecture patterns, tech debt, dependency graph, scalability concerns |
| **Dave** | Code patterns, build system, development workflow, file conventions |
| **Remy** | Code quality standards, security posture, review patterns, common issues |
| **Tess** | Test infrastructure, coverage gaps, test frameworks, testing patterns |

### How Memory Works

1. On **first boot**, each agent reads the codebase from their role's perspective
   and writes their initial memory file.
2. On **subsequent invocations**, each agent reads their memory file first to
   restore context before doing any work.
3. After **completing a task**, agents update their memory if their understanding
   changed. Concurrent copies of a role return updates to the designated memory writer.

This means agents build institutional knowledge over time. Remy learns your
codebase's patterns. Tess knows your test framework quirks. Dave remembers which
conventions to follow.

---

## Story Lifecycle

Every story follows a strict lifecycle with clear ownership at each stage:

```
  backlog                   Penny drafts stories with ACs
     |
     v
  drafted  --------->  Aria reviews feasibility
     |
     v
  ready    --------->  Dave picks up implementation
     |
     v
  in-progress ------->  Dave writes code
     |
     v
  review   --------->  Remy reviews code quality
     |                    |
     |        (reject) <--+
     |           |
     |           v
     |     back to in-progress (max 3 cycles)
     |
     v
  testing  --------->  Tess runs tests
     |                    |
     |        (fail)  <---+
     |           |
     |           v
     |     back to in-progress
     |
     v
   done
```

- Only the designated specialist approves its stage; John records the transition.
- Remy and Tess can send stories back for rework.
- After 3 failed review/test cycles, John escalates to the user.
- Any story can be marked `blocked` at any stage, with a documented reason.

---

## Configuration

To customize the team, edit the shared sources and rebuild the packages.
Replace `/dev/asdas` with the project that should receive the update.

```bash
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v  # Python 3.11+ for TOML validation
bash -n install.sh
./install.sh --project /dev/asdas --update
```

| What | Source |
|------|--------|
| Personalities and role responsibilities | `agents/{name}.md` |
| Shared state ownership and handoffs | `shared/coordination.md` |
| Room, inboxes and assignment checks | `scripts/team.py` |
| In-session installation checks | `scripts/orientation.py` |
| Project and role knowledge | `scripts/knowledge.py` |
| Coordinator and plan validation | `scripts/coordinator.py` and `scripts/plan.py` |
| Scheduling, autonomy and approved investigations | `scripts/engineering.py`, `scripts/policy.py`, `scripts/investigation.py` |
| Optional consultations | `adapters/dispatch.py` |
| Local room dashboard | `scripts/dashboard.py` and `scripts/dashboard.html` |
| Host invocation and delegation | `adapters/{claude,codex,chatgpt}.md` |
| Specialist model defaults | `adapters/models.json` (`null` means inherit) |
| Generated installation artifacts | `generated/` — rebuild rather than edit |

Installed specialist definitions are self-contained. Skills bundle any supporting
role references; nothing reads the source checkout at runtime. Customizations made
only to installed files are backed up on update but are not merged into sources.
For per-role model settings, edit the installed Claude frontmatter or Codex TOML;
John follows the model selected in the main session. Model identifiers must be
available in the relevant client/account.

See [the verification guide](docs/verification.md) for package checks and the live
cross-host acceptance scenario. Automated checks validate packaging and installer
behavior; they do not establish live model behavior or account eligibility.

---

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

Areas where help is most needed:

- Agent skill files for additional roles (DevOps, Security, Designer)
- Better parallelism strategies for multi-story sprints
- Integration with external project management tools
- Test coverage for the agents themselves
- Documentation improvements

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for release history.

Upgrading from a release that used the old agent names (Fenny, Disha, Parminder,
David, Harpreet, Murat — or the Developer's interim name Dev)? See [MIGRATION.md](MIGRATION.md).

### Current Status

This project is in active early development. The six roles have shared source definitions and generated Claude Code, Codex,
and ChatGPT packages. Live host compatibility must be checked with the client
versions and capabilities in use; see the verification guide.

---

## License

Licensed under the [Apache License 2.0](LICENSE).

```
Copyright 2026 Ankit Agarwal

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0
```
