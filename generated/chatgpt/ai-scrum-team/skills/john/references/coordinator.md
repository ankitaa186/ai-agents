# Running approved work across sessions

A single optional Python process watches a project room and invokes bounded
specialist turns through locally authenticated Codex and Claude Code CLIs.
John remains the only lead. Use a trusted local checkout, Python 3.9+ and a
shared POSIX filesystem. Nothing starts during installation, startup or a
status request. A hosted workspace needs these same capabilities to use it.

## Prepare a plan

Check `brief`, actual files and running workers first. Use only assignments
already authorized and recorded by John. Never run competing plans or manually
dispatch the same work. In a disposable initialized project these commands
create two example assignments. Substitute the installed Claude directory
`.claude/skills/john/scripts` when appropriate.

```bash
tools=.agents/skills/john/scripts
python3 "$tools/team.py" --project . --as john assign outline penny \
  "Outline acceptance cases for an empty CSV" --story 7.1
python3 "$tools/team.py" --project . --as john assign design aria \
  "Propose an empty CSV policy" --story 7.1 --depends outline
```

Keep the plan in an owner-controlled file outside the room's numbered JSON
log. For example, save this as `plan.json` in the project.

```json
{
  "name": "csv-01",
  "concurrency": 2,
  "max_calls": 5,
  "window_seconds": 1800,
  "timeout_seconds": 120,
  "claude_call_cents": 25,
  "unpriced_codex": true,
  "routes": {
    "outline": {"via": "codex", "peers": {"tess": "claude"}},
    "design": {"via": "claude"}
  }
}
```

```bash
python3 "$tools/coordinator.py" --project . preview plan.json
```

Preview is read-only. Check each assignment, recipient, provider, role source,
input file contents, output paths, parent directory for worktrees and all limits.
The preview digest binds the project, plan, route order, assignment revisions,
role content, CLI paths and current file fingerprints. It proves agreement
between inputs, not who approved them. Obtain authorization for the actual
calls, costs, data sharing, edits and any background operation. Use only the
approved digest. Never regenerate consent after a mismatch.

## Limits and sharing

- One plan names 1–100 existing tasks. Concurrency is 1–8 local worker turns.
  Set it within host capacity. Each task, question recipient and continuation
  uses a call. A plan allows 1–500 calls, 1–900 seconds each, within 1–86,400
  seconds from first run. Limits persist across restarts of the same plan.
- Every Claude route, including a peer, requires positive integer
  `claude_call_cents`. The adapter passes the equivalent `--max-budget-usd`.
  For a total spending limit, use only Claude routes, remove `unpriced_codex`
  and add `"budget_cents": 100` for a one-dollar example. The coordinator
  reserves the full call allowance **before** launch and never refunds it.
  The reservation ledger does not measure actual charges. The CLI and account
  control billing. Never promise that termination cancels remote work.
- Codex has no supported dollar cap in this adapter. It requires explicit
  `unpriced_codex: true` and is refused in plans with `budget_cents`. Mixed
  plans still enforce call, concurrency, duration and Claude per-call limits.
  These limits cover this plan only. Never create new plans to evade them.
- The owner gets the role, story, assignment and explicitly selected inputs.
  Add `"include": ["src/parser.py"]` to send named UTF-8 files. The combined
  input limit is 128 KiB. The output limit is 128 KiB per turn. No automatic
  forwarding of room history, memory or other workers' submissions.
- A worker can address up to two questions to peers listed on its route.
  A named peer gets its role, story, sender and question. The answer returns
  in the original worker's next prompt. Questions may quote input material.
  Approve all potential recipients before running. Both messages persist in
  the shared room. Never include private payloads or secrets.
- Workers get a fresh temporary CLI session. Codex uses its read-only sandbox
  and Claude has tools disabled. Use trusted executables and account settings.
  A CLI sandbox does not guarantee full filesystem or network isolation.
  Worker output cannot select arbitrary commands, providers or files.

## Optional isolated edits

For a task assigned with `--files src/parser.py`, list individual editable
files, never directories. Set its route's `base` to the full commit ID printed
by `git rev-parse HEAD`. Include source files explicitly when the model should
read them. The main checkout must be the Git root. Output files must match
the pinned base or be absent in both places. Use a trusted repository with
trusted Git hooks and filters. The checkout's parent must be writable.

A worker proposes the full UTF-8 contents of every assigned output. The
coordinator checks the exact paths, claim, inputs and detached Git worktree
before writing. It retains the sibling worktree for inspection and records
the path on the board. There is no automatic deletion, integration, commit,
test execution, approval or deployment. Inspect failed worktrees with
`git worktree list` too. Interrupted file writes can leave partial work there.

To review a future edit, declare the review task with `--depends build` and
use a route such as
`{"via":"claude","outputs_from":{"src/parser.py":"build"}}`. This explicitly
authorizes sharing that future file with the reviewer. Its contents must match
the integrated file fingerprint accepted for that prerequisite. Do not also
list the path in `include`. Dependencies alone only control scheduling.

## Start, inspect and stop

After authorization, replace the digest placeholder with the preview value.

```bash
python3 "$tools/coordinator.py" --project . run plan.json --approve APPROVED_DIGEST
python3 "$tools/coordinator.py" --project . status
python3 "$tools/team.py" --project . --as john brief
```

By default the runner drains ready work then exits. Add `--watch` to wait for
prerequisite acceptance while the window remains open. Add `--background`
for a detached process and save its returned session number. Continued work
requires the host to keep this process alive. It cannot wake a sleeping
computer or restart itself after reboot. To stop, use the current session ID,
for example `python3 "$tools/coordinator.py" --project . stop 42`. Recheck
status and reconcile active claims. Stop before changing hosts, upgrading
the helpers or uninstalling them.

John must verify the actual artifacts, integrate approved edits, run the
relevant checks and accept each submitted assignment. A proposal never counts
as a test run. Only then can dependent work start. Status and the dashboard
distinguish reservations from billing and submitted work from acceptance.

## Recovery

- Restart the same plan with its original digest within its window. It reuses
  the original ledger, picks up completed exchanges and skips submitted or
  accepted work. Changes to assignment control state invalidate that route.
  A resumed or released task needs a freshly authorized plan with a new name.
- A timeout, invalid result, file mismatch or provider failure stops new
  dispatches and records a failure for review. Inspect current claims, room
  events, local processes, Git worktrees and provider billing. A killed
  supervisor can leave a provider process running. An unresolved call with
  a live claim blocks another run. Never automatically retry uncertain work.
- After confirming the worker stopped and reconciling artifacts, John can
  hold the task or `release` its specific claim for an authorized retry.
  Deferred and awaiting-owner tasks require fresh owner approval to resume.
  Never clear the ledger, delete history, or use a timer to steal a claim.
