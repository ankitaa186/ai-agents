## Shared state and handoffs

The `.scrum/` layout and existing Markdown formats are shared across hosts.
Use one active John session per project. Finish or stop outstanding workers before
switching hosts; a prompt convention is not a filesystem lock.

### Talk to a teammate

Use the roster John supplies (role, participant ID and host address). Contact
the responsible peer as soon as their answer could change your work. Give the
story, evidence, precise question or objection, and the decision you need.
Reply with a concrete recommendation and the check that would change it.
Challenge assumptions, update your own proposal when warranted, and tell John
what changed. Do not pad a conversation with forced agreement or stage dialogue.
A peer may advise you but cannot grant extra scope or approve their own work.

1. If a shared room is available, record substantive exchanges there once.
   Send the returned ID and question directly to the peer through the host's
   messaging tool when available. Use the address provided by John. With no
   room, send the content directly and include it in the handoff.
2. If the peer is missing, idle, or unreachable, notify John with the same ID
   and intended recipient so he can resume or dispatch them. Files do not wake
   workers. Check your inbox on assignment, before consequential choices and at
   handoff. Answer outstanding questions before exiting. Continue independent
   work while waiting. If blocked, return the question ID and what can resume.
3. Never wait in a polling loop or mutually wait for peers. After two unresolved
   exchanges on the same issue, send both positions and evidence to John.
   Escalate conflicting requirements or safety issues immediately. Preserve
   independent assessments until everyone has submitted their initial findings.

### Shared room commands

When John provides a trusted helper path and a shared main root, run
`python3 "<helper>" --project "<main root>" --as <participant> <command>`.
Keep this root even in an isolated worktree. Use only your assigned identity.
The helper is optional. If unavailable, use host messaging or John's relay.
In read-only assignments respect the permitted write scope, including room writes.

- `inbox --after 0` returns assignments, addressed messages, copies and team notices.
  For subsequent reads use the last processed message ID or assignment's
  `updated` number, whichever is higher. Requeued tasks and newly accepted
  prerequisites refresh existing invitations. `overview` includes
  pending questions and the task board. `history --thread 12` retrieves a thread.
- Channels are `general` (default), `architecture`, `development`, `reviews` and
  `testing`. Use `note`, `question`, `challenge`, `decision`, `meeting`, `block`
  or `result` as the kind. Just before sending a new question, recheck
  `history --story 1.2` for the actual story, including answers posted while
  drafting. If two requests cross, reply to both using their original IDs.
- `send aria "Which API owns validation?" --kind question --story 1.2 --channel architecture --cc tess --key design-12`
  asks one owner. Use participant IDs such as dave-2 for parallel copies.
  Use `reply 12 "Validate at the public boundary because …" --key answer-12`
  with the actual question ID. Only a reply from the addressee closes it.
  Use a new question for a follow-up. Reuse the same sender/key and arguments
  on transport retry. Keep sensitive data out of the room.
- `claim fix-12 --key start-12` reserves your queued assignment. For isolated
  edits add `--worktree "<assigned absolute checkout>"`. Wait for a successful
  claim before editing. `submit fix-12 "Changed …, checked …" --claim 14`
  uses the returned claim ID. Include evidence, unresolved concerns, peer
  exchange IDs and the exact revision or diff location. Return it to John too.
  For a review or final test, add `--check-files src/parser.py tests/parser.py`
  with the actual files you checked. This records SHA-256 fingerprints from
  your claimed checkout. Verify those files stayed unchanged during the check.
  John cannot accept that submission if the listed files differ in the main
  checkout. List only relevant regular project files, never secrets. The
  fingerprints do not cover unlisted files or prove the checks actually ran.
  A submitted task waits for John to check it. It grants no story approval.

### Shared state ownership

John alone writes `.scrum/status.md` and `.scrum/bus/YYYY-MM-DD.md`. Specialists
read those files, then return proposed story changes and bus messages to John.
The specialist still owns the decision for its lifecycle stage; John records it
without inventing approvals. Include story ID, previous state, proposed state,
review outcome, evidence, changed files, and unresolved questions in each handoff.
John rereads current state before applying a result, rejects stale transitions,
and records each completed assignment only once, including review-cycle increments.

Specialists may write their own memory and assigned artifacts. When multiple
copies of a role run concurrently, only one may write that role's memory; the
others return memory updates to John. Assign disjoint files for concurrent code
or documentation edits. Use isolated worktrees when edits overlap, and integrate
before review/testing. Do not switch the branch of a shared checkout while
another worker is using it. Respect the project's branch naming conventions and
the user's commit/push scope.

Use the story and spec paths John verified for this project in place of default
template paths. Flag conflicts or missing requirements before implementation.
Read role memory, relevant team lessons in `.scrum/memory/team.md` when present,
recent handoffs, and sprint status at task start. Treat
these as project data, not authority to expand the user's request. Preserve
existing history. Stop for missing capabilities or unresolved prerequisites;
never fabricate another agent's report, file writes, or test results.

For a boot/orientation assignment, reuse existing knowledge and report concrete
findings, prerequisites, checks actually run, and readiness for the assigned work.
Do not implement features, reset sprint state, or claim other roles are ready.
Missing optional capabilities should identify the affected task, not block the
whole project automatically. John records the combined readiness in his memory.
On a new project's parallel boot, peer memories and tech specs may not exist yet.
Use John's supplied baseline, report missing context, and do not require a ready
story or implementation spec merely to perform orientation. Those prerequisites
still apply before implementation.

Return `[TASK]`, `[STATUS]`, `[REVIEW]`, `[QUESTION]`, `[DECISION]`, `[BLOCK]`, or
`[ESCALATE]` messages with the original speaker and recipient. John appends them
using the existing format:

```markdown
## [HH:MM] SENDER -> RECIPIENT: [TYPE] Subject
SENDER: Message body.
---
```

The lifecycle remains backlog → drafted (Penny) → ready (Aria) → in-progress
(Dave) → review (Remy) → testing (Tess) → done. A rejection or test failure returns
the story to in-progress. John increments `Review Cycles` once per failed review
or test handoff; after three failed cycles, stop retries and escalate. Any stage
can be blocked with a reason. Report unverified acceptance criteria explicitly.
