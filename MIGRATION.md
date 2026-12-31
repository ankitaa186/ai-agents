# Migrating to the Renamed Agents

## Coordinator upgrades

Check coordinator status and stop any running session before replacing its
helpers. Reconcile calls, open claims and retained worktrees first. Update
both installations together. Updated roles can change approval fingerprints,
so review the plan again instead of reusing an incompatible approval. Old
rooms need no conversion. No coordinator starts automatically.

## Assignment holds and project memory

Stop outstanding workers and update all helpers that can write to the same
room. Run `./install.sh --project /dev/asdas --target all --scope project --update`
with your project path. Use the refreshed package for other clients too.
`--reuse` can retain an old helper that interprets held work as queued. Do not
mix old and new writers or roll back a room with new holds to an older helper.

Run `brief` and compare it with the owner's latest instructions and the existing
status and bus. A legacy release beginning with “Deferred by owner” or containing
“do not resume automatically” becomes a deferred assignment on read. Its original
event stays intact. Other free-form instructions need manual review. Use
`defer` or `await-owner` before dispatch if necessary. Use `recall --legacy`
to inspect prior decisions. Existing Markdown stays in place and is never
automatically treated as verified guidance.

## Multi-host packages (unreleased)

Follow the [installation guide](README.md#installation) for a new setup. The
no-argument default is now `--target all --scope project`: both hosts in the
selected repository. User-level installations are left untouched. Invoke `/john` in Claude's main conversation
or select the john skill in Codex (`$john` in CLI). Do not select John as a worker
from `/agents`. His legacy agent file remains a persona reference.

Source `agents/*.md` files are now host-neutral inputs; install generated files,
not those raw inputs. Updates back up modified installed files as `*.bak.*`.
Review backups and carry desired customizations into shared sources before
regenerating. Per-role models can still be customized in installed definitions.

Keep your existing `.scrum/` tree. Status IDs, messages, and memory formats are
unchanged. John now records specialist decisions centrally rather than having
parallel specialists edit status/bus themselves. Stop old workers before upgrading
or switching hosts. The installer reuses `.scrum/` or migrates one legacy
`.claude/scrum/` or `.codex/scrum/` tree. If both legacy trees exist without shared
state, it stops before writes; select `--state-source claude|codex` to migrate one
and preserve the other. It never merges histories or overwrites colliding memory.

Use `./install.sh --project /dev/asdas --status` to inspect detected project/user installations and
state migration without writing. Opt into `--target auto --scope auto` to
maintain detected hosts in their existing locations. `--scope auto` reuses each
host’s project install before its user install; `--scope user` selects user installs. `--reuse` preserves customized definitions and installs missing
files. The project defaults to the Git root, or current directory outside Git;
`--project /path/to/repo` selects a different repository.


The agents have been renamed twice. In **v0.3.0** the six agents moved from real-person names to neutral
names. In **v0.4.0** the Developer was renamed once more, from **Dev** to **Dave** (because "Dev" collided
with the generic word for the role — "put a dev on it" could mean the agent or any developer). The roles,
workflows, message bus, and `.scrum/` data format are all unchanged — only the names moved. This guide gets
you to the current names.

| Role | Original name | Current name | Original file | Current file |
|------|---------------|--------------|---------------|--------------|
| Scrum Master / Orchestrator | Fenny | **John** | `fenny.md` | `john.md` |
| Product Manager | Disha | **Penny** | `disha.md` | `penny.md` |
| Architect | Parminder | **Aria** | `parminder.md` | `aria.md` |
| Developer | David | **Dave** | `david.md` | `dave.md` |
| Code Reviewer | Harpreet | **Remy** | `harpreet.md` | `remy.md` |
| Tester | Murat | **Tess** | `murat.md` | `tess.md` |

> The Developer went **David → Dev → Dave**: real name in v0.1.x, "Dev" in v0.3.x, "Dave" from v0.4.0.
> Migration handles every hop — a `.scrum/memory/.david.md` *or* `.dev.md` is moved to `.dave.md`.

## 1. Update the installed agents

Stop active workers. From the `ai-agents` checkout, replace `/dev/asdas` with
your existing project root. Run the preview first and review the planned paths.

```bash
git pull --ff-only
./install.sh --project /dev/asdas --status
```

For both project-local packages, use the following commands.

```bash
./install.sh --project /dev/asdas --update
./install.sh --project /dev/asdas --status
```

Expect matching files under the project's `.claude/`, `.codex/` and
`.agents/skills/john/` directories. Old Claude agent definitions are backed up
and retired in the selected scope. To update only a legacy user-level Claude
installation under `~/.claude/`, use the following command **instead**.
The project path still selects the state to inspect and migrate.

```bash
./install.sh --project /dev/asdas --target claude --scope user --update
```

Keep the main conversation open. The next John turn using the updated skill
or its installed `brief` picks up the change. A client still using only the old
files may need a reload. See [in-session updates](README.md#updates-in-an-open-conversation).

## 2. Migrate per-project runtime data (automatic)

Each project where you used the team has a `.scrum/` directory with per-agent memory keyed by an **old**
name (`.scrum/memory/.fenny.md`, `.scrum/memory/.dev.md`, etc.). You do **not** need to touch these by hand —
there are two ways they get migrated, and both are idempotent:

- **`./install.sh`** migrates the selected project’s `.scrum/` (Git root by default,
  or `--project`). It can first relocate a single legacy host state directory.
- **Invoking John** migrates the project he boots in. The first time you invoke **John** in a project, he
  detects old-named memory files and renames them, preserving each agent's accumulated memory:

```
.scrum/memory/.fenny.md     → .scrum/memory/.john.md
.scrum/memory/.disha.md     → .scrum/memory/.penny.md
.scrum/memory/.parminder.md → .scrum/memory/.aria.md
.scrum/memory/.david.md     → .scrum/memory/.dave.md
.scrum/memory/.dev.md       → .scrum/memory/.dave.md
.scrum/memory/.harpreet.md  → .scrum/memory/.remy.md
.scrum/memory/.murat.md     → .scrum/memory/.tess.md
```

He posts a `[STATUS]` to the bus noting the migration. Until John has run, the specialists will refuse to
bootstrap fresh on a pre-rename project (which would orphan the old memory) and will ask you to invoke John
first.

```
> john, pick up where we left off
```

### Already on v0.3.x? (Dev → Dave only)

If you already migrated to the neutral names in v0.3.0, the only change in v0.4.0 is the Developer:
`.scrum/memory/.dev.md` becomes `.dave.md`, and the installed `dev.md` becomes `dave.md`. Both happen
automatically through the same install / John-boot migration above — nothing extra to do.

If both the old and new memory files exist, inspect both before merging
anything. The installer preserves both copies and reports the collision.

## 3. Existing status / bus / docs (no action needed)

`.scrum/status.md`, the bus history, and the docs may still mention old names (e.g. `Assigned: David`,
`Owner: Disha`, or `→ Dev`). This is harmless — it's historical content, and the renamed agents read and
operate on it normally. New entries use the current names. Search-and-replace if you want full consistency,
but it isn't required.

## Rolling back

Stop workers and preserve a copy of the project's `.scrum/` tree before
returning to a previous release. Restore its agent definitions in the same
scope and use the memory names expected by that release. For example, v0.3.x
uses `.dev.md` for Dave. Check for an existing destination before renaming a
file so that you preserve both histories.
