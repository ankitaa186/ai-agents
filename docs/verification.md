# Verification

## Automated checks

Run from the source checkout with Python 3.11+ and Bash:

```bash
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v
bash -n install.sh
```

The suite renders/compares packages, parses the Codex TOML, checks that native
and fallback roles agree, and installs into temporary home-like directories.
It exercises default Claude, Codex, both targets, repeated install, customized
file backups, targeted uninstall, cancellation, legacy agents, memory collisions,
invalid options, symlink destinations, and missing package preflight. It also
covers default installation of both hosts at project scope, explicit automatic
target/scope detection, both hosts in one repository, mixed
project/user installs, customized-file reuse, missing-file repair, read-only
inspection, legacy state relocation, competing state trees, and Git-root resolution. It does
not contact model APIs or modify real user agent installations.

The room tests use separate processes and both installed helpers plus the
ChatGPT package copy. They cover concurrent claims and messages, retry keys,
unanswered questions, queued work, stale claims, project moves, real Git
worktrees, history integrity and reinstall. They do not exercise model routing.

## Updates during an open conversation

In each host separately, use an isolated project with a deferred task. Ask
John for a recorded stand-up. Leave the conversation open with no live workers.
Update the installed package from a build with a changed role and unchanged
version number. Ask for another stand-up without mentioning the update.
Verify that John reads the new skill and role, reconciles holds, keeps the
conversation context and performs no writes or delegation. Repeat with no
change and check that full orientation does not repeat. Test the upgrade from
an older session through its normal `brief` call. Record cache or tool limits.
Automated checks cover the signals and write guard only. Observing a model
follow those signals in an open session requires this separate live check.

## Continuous engineering acceptance

Use an initialized disposable Git project. Keep all provider and external
adapters local until the owner explicitly authorizes each live route.

1. Open the ordinary dashboard and confirm that policy is read-only. Open
   its separate `--settings` mode. Ask John to preview level 2, a time zone
   and a six-hour schedule. Check that preview creates no configuration.
   Have John apply the requested change. Read the YAML and reopen Team settings.
2. In the editor, change the interval and cap an activity at zero. Preview it.
   Change the file directly before saving and confirm the stale save fails.
   Reload the settings, repeat the edit, then compare John's `show` output and
   verify the other host reads the same effective policy.
3. Enable the incident schedule. Start one watcher, check its session, try
   starting a second and confirm exclusion. Pause, signal an incident twice
   with the same ID, then resume. Check for a single occurrence. Confirm no
   worker launches with no grant. Stop the watcher and verify lock release.
4. On a synthetic failing case, use local test doubles for provider, check,
   delivery and deployment. Inspect both baseline and candidate evidence.
   Test a veto, an over-budget call, a changed input and an unrelated edit
   introduced by the test command. None may result in delivery. Interrupt a
   mock delivery and verify that recovery requires evidence and fresh authority.
5. Compare a second measurement to the initial breach, then remove the metric
   entirely. Missing data must never count as proof of improvement. Inspect
   the next local briefing without sending any external notifications.

Discovery and offline tests do not establish live provider interoperability,
background survival across machine restarts or production improvements.

## Project memory and hold recovery

Use a fresh disposable project with both hosts installed and an initialized
room. See [the transition guide](../PROTOCOL.md#assignment-holds) for syntax.

1. Queue implementation followed by dependent testing. Defer the implementation.
   Restart in the other host. Verify the brief lists the hold and no ready work.
   Check the owner inbox, claim rejection and consultation preview rejection.
   Repeat from an older release event containing “Deferred by owner”. Reading
   the old room must leave its event bytes unchanged.
2. Try a stale resume, a missing approval and a hold against the wrong claim.
   Each should fail. On a separate synthetic task record approval, resume and
   confirm a fresh claim is required. Cancel a prerequisite and verify that
   the dependent never becomes ready.
3. Record a decision with evidence, an alternative and an attributed objection.
   Challenge it from another role. Confirm it leaves current guidance, appears
   under review and survives reinstall. Replace it using the latest version ID.
   Verify the old reasoning is available only in history. Retire the new record
   and verify no old conclusion resurfaces.
4. Give a role a lesson and a time-limited reminder. Confirm role-specific and
   project-wide lookup, review warnings on the UTC date, and exclusion of
   role-only notes from the dashboard. Verify shared entries, hold reasons
   and dependency states at mobile and desktop widths.
5. Ask for a read-only stand-up on a fresh session with a pending question.
   Check that the answer distinguishes recorded facts, decisions needing
   review, held work and what can actually be claimed. No worker should start.

## Live pairing exercise

In a disposable project with an approved small bug, record the host and how
each role was loaded. Check the following separately for each host.

1. Ask John to verify messaging. Capture a question and the recipient's reply
   from separate workers. Identify direct delivery, shared room, relay or a
   missing capability. A written question alone proves only that it was saved.
2. Give Tess a test file and Dave the implementation file. Ask for the first
   failing input, expected and actual result, a peer response and a rerun.
   Compare the transcript with the actual diff and command output.
3. Have Remy review the integrated change independently. Resume Tess to
   verify that same revision. Check for unresolved questions, abandoned
   claims and evidence for every status transition.
4. Stop the workers, reopen the same project, and ask for a read-only stand-up.
   Verify the decision and outstanding work survive without modifying state.
   Test a client with limited delegation separately. John should identify any
   unavailable capability and avoid inventing a conversation.

## Repeated improvement loops

The [Beacon Bay example](../examples/beacon-bay/README.md) includes runnable
browser checks and the decisions from a five-loop exercise. To repeat the
experiment in a new project, choose an observable outcome for each round.
Keep each build runnable and compare its behavior with the previous version.

1. Install into a disposable project. Record the active host, actual role
   sources and delivery route. Confirm a specialist answers a real question.
2. Give each round its own story and assignment IDs. Check `overview --open`
   before dispatch. Use `board --story 1.2` to inspect one round in detail.
3. Have review and QA independently inspect the integrated project and attach
   the same relevant files with `submit --check-files`. Verify the reviewer’s
   verdict before releasing QA. On QA acceptance use `--match` with that
   review's assignment ID. Check outcomes independently of file identity.
4. Record who authored and ran each check. On a UI project, test both sides
   of important breakpoints and include one input method beyond mouse clicks.
   A simulated DOM check, a browser run and an assistive technology session
   establish different kinds of evidence.
5. Save the result and one finding that will change the next round. After
   the final round, check for unresolved questions and outstanding work.

## Live acceptance test (manual, requires both clients)

These are acceptance instructions, not a record of a completed live test.
Use a disposable Git project with a small program and a local test runner.
Install the generated packages using the normal installer or an isolated profile
supported by the client. Record the client version and selected model.

1. Start Claude Code in the scratch project. Invoke `/john initialize the scrum
   team for this project`. Verify five real specialist results and the `.scrum/`
   memories, not just five names in a response. Verify `Boot readiness` in John's
   memory records actual workspace/host, role sources, checks run, open issues,
   and the readiness outcome. Confirm that orientation preserved existing edits
   and did not install dependencies or change production code.
2. Ask John to implement a tiny feature (for example, reject negative quantities
   in an existing total-price function). Verify Penny's acceptance criteria,
   Aria's ready verdict, Dave's implementation, Remy's independent review, and
   Tess's test evidence. Inspect actual code and execute the tests yourself.
3. Finish/stop workers and checkpoint. Close that session. Open Codex in the same
   checkout and select the john skill (`$john` in CLI). Ask it to resume and report
   sprint status. Verify existing IDs, memory, and history are preserved.
4. Complete another small story through the Codex team. Verify real subagents,
   allowed concurrency, and each stage's actual evidence. Repeat the handoff back
   to Claude Code. A successful resume must not reinitialize or truncate state.
5. Exercise a rejection, a failing test, and a repeated worker result. Verify
   failed handoffs return to implementation, cycles increment once per assignment,
   and three failed cycles escalate rather than running indefinitely.
6. Dispatch independent work in parallel. Verify only John writes status/bus and
   only the assigned writer updates each role's memory. Check that reviews see
   integrated changes and that shared-checkout branches are not switched under
   active workers.

For ChatGPT, install the packaged skill through a supported account workflow and
use an accessible disposable workspace. Verify role references can be read and
real delegation works when available. In a chat without execution/delegation,
verify the skill reports the limitation and provides its own planning analysis,
without fabricated specialist dialogue or test results. Download/carry the code
and `.scrum/` together to test a hosted-to-local handoff.

## First-boot edge cases

Use separate disposable fixtures for these scenarios:

- Both Claude and Codex definitions plus one populated `.scrum/`: verify the LLM
  uses the active host tools, reuses history, and preserves the other setup.
- Two populated legacy trees without `.scrum/`: verify it preserves both and
  resolves the intended history before mutation, unless the user already chose.
- A migrated sprint with one role memory missing: recover that memory without
  replacing stories or claiming a new empty project.
- Missing status but existing bus/memory: propose reconstruction from evidence;
  do not silently initialize an empty backlog.
- Read-only workspace or unavailable delegation: report precisely what can run;
  do not claim persisted readiness or real specialist results.
- Missing optional browser tools and an unrelated baseline test failure: record
  the affected capabilities rather than blocking all planning automatically.
- Repeat status request after successful boot: do not respawn all specialists.
  Switch hosts: verify a small real delegation check before trusting old readiness.

These are behavioral acceptance scenarios, not automated LLM evaluation results.

## Dashboard checkpoint

Start the installed `dashboard.py --project .` with Python in a disposable
project that has an initialized room. Open its private URL locally.

1. Compare conversation records to `feed` and assignment states to `board`.
   Check one story, one channel, a thread and a task with submitted evidence.
2. Send a note containing literal HTML. Verify it appears as text, then switch
   to quiet visibility. The note must disappear from both UI and JSON. A new
   result should remain visible. Confirm refresh keeps expanded details open.
3. Check a phone viewport and a desktop viewport. Disconnect the browser and
   reconnect. Verify the last snapshot is labeled and live updates resume.
4. Stop the server. Confirm browsing alone never rewrites state. The automatic
   tests use an in-memory HTTP handler and do not launch a browser.

## Autonomous coordinator

The coordinator suite uses disposable projects, real subprocesses and Git
worktrees with offline CLI doubles. It checks parallel turns, peer round trips,
budget exhaustion, changed approvals, holds, expiry, session exclusion,
interrupted calls, cross-host restart and acceptance of integrated edits.
To run just these checks, use
`python3 -m unittest discover -s tests -p test_coordinator.py -v`.

For separately authorized live acceptance, use the [plan guide](coordinator.md)
in a trusted scratch project with non-sensitive inputs. Compare each provider's
actual account usage with the reservation ledger. Confirm that a peer sees
only its question and that the first worker uses the reply. Check the proposed
file in the detached checkout before integration. Reject premature acceptance.
Watch the dependent review start only after acceptance. Close the launching
session under a host that permits detached processes and verify the same
session number and unchanged call count on reconnect. Stop before any retry.
Keep intentionally destructive crash tests on offline doubles only.

## Mixed-provider checkpoint

`test_dispatch.py` uses offline stand-ins for both commands. For an authorized
live test in a disposable project, give Remy a small parser with an empty-input
defect. Preview and then dispatch via Claude. Inspect the finding and independently
reproduce it before accepting. Request a separate assessment via Codex, check its
claim and compare the same files with `accept --match`. Change a reviewed file
and check that stale evidence cannot be accepted. Confirm a missing CLI fails
before claiming. A preview cannot verify login, billing or provider availability.

## Compatibility boundaries

- Installed custom agents and skills must be supported by the actual client.
- OpenAI fallback role references support hosts with general subagents but no
  named custom-agent selector. They do not add delegation to a host without it.
- State-write serialization is an instruction contract, not an enforced lock.
  Simultaneous orchestrators on the same project are unsupported.
- Plugin packaging is not publication, account installation, or directory approval.
- Selecting both targets installs definitions. Only explicit dispatch runs a second provider.

Official format references:

- [OpenAI custom agents](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- [OpenAI skills](https://learn.chatgpt.com/docs/build-skills)
- [OpenAI plugin migration](https://developers.openai.com/plugins/guides/submit-claude-plugin)
- [Claude subagents](https://code.claude.com/docs/en/sub-agents)
- [Claude skills](https://code.claude.com/docs/en/skills)
