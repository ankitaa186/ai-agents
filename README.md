# AI Agents

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Claude Code](https://img.shields.io/badge/Built_for-Claude_Code-blueviolet)](https://claude.ai/claude-code)
[![Agents](https://img.shields.io/badge/Agents-6-green)]()

**An AI-powered scrum team for Claude Code, OpenAI Codex, and capable ChatGPT workspaces.**

Six specialized agents collaborate to plan, architect, implement, review, and test
software projects autonomously. Shared Markdown instructions generate native Claude Code agents, Codex agents and
skills, and a ChatGPT skill plugin. There is no application server or API runtime.
Installing the checked-in packages needs Bash; rebuilding them needs Python 3.

You talk to one agent — **John**, the scrum master. He plans the work, pulls in the right
specialists, and they keep each other honest.

**When something breaks, they find the root cause — not just the symptom:**

```
Ankit: Annie spiraled last night — something let her act as the wrong user.
     Strip user_id from the tool schemas everywhere, and prove the server
     still injects it.

John (Scrum Master): Security boundary, not a quick patch — I'm not letting
     Dave near it until Aria signs off on where the strip belongs.

Aria (Architect): Strip it in the server's tool-list handler, NOT the client
     — the autonomous path proxies the server directly and bypasses the
     client. Both doors converge there; recipient IDs (person_id) stay
     untouched. The real bug: "user_id" is duplicated across the injector,
     the stripper, and 17 tool schemas — that silent drift is what caused
     the spiral. Extract one INJECTED_ACTOR_PARAM constant; key both sides
     off it. Rejecting the bigger per-tool refactor — over-engineering for
     a single injected param.

John: Clean. Dave — build exactly to Aria's conditions. Working tree only,
     run the suite, no commits.

Dave (Developer): Done. Stripped at the boundary, both paths verified,
     constant folded into the injector and stripper. 14 tests green;
     recipient routing unaffected.

Remy (Reviewer): Read the whole diff. The constant kills the drift class at
     the source, not just this one instance. Injection holds on every path.
     Approved.

John: Boundary closed, root cause gone, one-file blast radius. The diff's
     ready for your review.
```

**…and they'll stop you from over-building:**

```
Ankit: While you're in there, make the notifier pluggable — abstract it so we
     can drop in Slack or SMS later.

John (Scrum Master): That doesn't look like a good tangent, Ankit — we've got
     one notifier and nothing asking for a second. Let me check with Penny and
     Aria before we touch it.

Penny (PM): Nobody's asked for Slack or SMS. "Might be useful later" isn't a
     requirement — it's a guess we'd start paying interest on today.

Aria (Architect): And technically it's premature. A plugin layer for a single
     implementation is just indirection to maintain. One function, one config
     flag — when a real second channel shows up, we generalize then, in about
     an hour, because the call site stays clean.

John: Unanimous. We ship the simple version, and I'm parking "pluggable
     notifiers" — if a user actually asks, it becomes a real story with a spec.

Ankit: ...fine. Ship the simple one.
```

*Both are condensed from real sessions building a 200k-line production system — not scripted
demos (a few specifics simplified for readability). You bring the ideas; the team scopes them,
challenges them, builds them, and reviews them.*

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

Every action is logged on a shared message bus. Every agent maintains per-project
memory. Sprint state lives in a single status file. The entire system is resumable --
you can close your terminal, come back tomorrow, and John picks up exactly where
he left off.

---

## Architecture

```
                          +-----------+
                          |    You    |
                          +-----+-----+
                                |
                                v
                    +-----------+-----------+
                    |       John            |
                    |  (Scrum Master)       |
                    |  Orchestrates all     |
                    |  via host tools       |
                    +-+---+---+---+---+----+
                      |   |   |   |   |
          +-----------+   |   |   |   +------------+
          |               |   |   |                |
          v               v   |   v                v
    +----------+  +---------+ | +-----------+ +----------+
    |  Penny   |  |  Aria   | | |   Remy    | |   Tess   |
    |   (PM)   |  |  (Arch) | | | (Reviewer)| | (Tester) |
    +----------+  +---------+ | +-----------+ +----------+
                              v
                        +----------+
                        |   Dave   |
                        |  (Dev)   |
                        +----------+

    Shared project state (John writes status/bus):
    ===================================================
    |              Message Bus                        |
    |  .scrum/bus/YYYY-MM-DD.md                       |
    ===================================================
    |              Status File                        |
    |  .scrum/status.md                               |
    ===================================================
    |              Per-Agent Memory                   |
    |  .scrum/memory/.{agent}.md                      |
    ===================================================
```

Key design decisions:

- **No server, no daemon.** Everything is file-based, living inside the project.
- **Stateless agents.** Each agent boots from files (memory + bus + status), does its
  work, writes results back. No long-running processes.
- **John is the single orchestrator and shared-state writer.** Specialists return
  decisions; John records status and appends attributed bus messages. Keep one
  active John session per project; this convention is not a filesystem lock.
- **Append-only bus.** Messages are never edited or deleted within a day. Old daily
  files are pruned after 7 days.

---

## Installation

```bash
git clone https://github.com/ankitaa186/ai-agents.git
cd ai-agents
./install.sh --target all
```

The default is `--target all --scope project`: install both Claude Code and
Codex into the selected repository. User-level installations are left untouched.
Use `--target claude` or `--target codex` for one host, or `--scope user` for
installation across projects. Opt into existing-installation selection with
`--target auto --scope auto`.

| Target | Installed files | Invocation |
|--------|-----------------|------------|
| Claude Code | `~/.claude/agents/{name}.md` and `~/.claude/skills/john/SKILL.md` | `/john initialize the scrum team for this project` |
| Codex | `~/.codex/agents/ai-scrum-{role}.toml` and `~/.agents/skills/john/` | Select the john skill; CLI: `$john initialize the scrum team for this project` |
| ChatGPT | Packaged plugin at `generated/chatgpt/ai-scrum-team/` | Once installed through an available plugin flow, select the john skill |

**Invoke John in the main conversation. Do not select John from Claude's
`/agents` menu.** Its legacy `john.md` remains as a compatibility reference.
Codex specialists inherit the current model by default; Claude specialists retain
`opus`. Codex clients without named custom-agent support can use the role files
bundled with the skill and their general subagent tool. Restart the session if
new definitions are not discovered.

### Existing installations and repository scope

Start with a read-only inspection:

```bash
./install.sh --status
```

The installer detects this team's agent/skill files separately for Claude and
Codex, at both user and project scope. An unrelated `.claude/` or `.codex/`
directory alone is not treated as a scrum installation. The default scope is
`project`. With explicit `--scope auto`, reuse each host's project installation
if present, otherwise its user installation. If both scopes exist for one host, the project copy is selected and
the user copy is left untouched. When adding a new host to an existing project
installation, it joins that project; otherwise new installations use user scope.
Use `--scope user` or `--scope project` to select a scope explicitly.

```bash
./install.sh                                 # both hosts in this project; reuse/update existing files
./install.sh --reuse                          # keep customized files; fill missing package files
./install.sh --target auto --scope auto       # maintain detected installs in their existing scopes
./install.sh --target all --update            # back up and update changed files
./install.sh --target codex --uninstall       # remove the selected Codex setup only; confirms first
```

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
five role references. To prepare an upload archive (requires `zip`):

```bash
mkdir -p dist
(cd generated/chatgpt/ai-scrum-team && zip -r ../../../dist/ai-scrum-team.zip .)
```

This creates a package; it does **not** publish it or install it in your account.
Use the plugin installation/submission flow available to your account. A local
Codex install does not automatically install a ChatGPT plugin. See OpenAI's
[plugin migration guide](https://developers.openai.com/plugins/guides/submit-claude-plugin).

Full execution requires accessible project files, editing, command execution,
and real subagents. When those capabilities are unavailable, the skill provides
planning/review assistance and clearly reports the limitation. It never simulates
specialist reports or claims tests ran. Hosted workspaces need the code and
`.scrum/` tree transferred together when switching to another host.

To resume between Claude Code and Codex, finish or stop existing workers, open
the **same checkout**, and invoke John with “resume this sprint.” Parallel sessions
must not coordinate the same `.scrum/` tree. Mixed OpenAI/Claude workers within a
single session are not implemented.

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
  memory/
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

All files are Markdown. All files are human-readable. You can inspect, edit, or
version-control them alongside your project code.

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

Edit the shared sources and regenerate both targets:

```bash
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v  # Python 3.11+ for TOML validation
bash -n install.sh
./install.sh --target all --update
```

| What | Source |
|------|--------|
| Personalities and role responsibilities | `agents/{name}.md` |
| Shared state ownership and handoffs | `shared/coordination.md` |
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
