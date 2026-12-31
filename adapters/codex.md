## Codex adapter

Invoke the `john` skill in the main conversation (for example `$john` in CLI).
This skill explicitly requests delegation to real subagents for specialist work.
Use the host's available spawn, follow-up, and wait tools; never emit Claude's
`Agent(...)` syntax as an executable call. Keep John in the main conversation.

When supported, select installed custom agents named `ai-scrum-penny`,
`ai-scrum-aria`, `ai-scrum-dave`, `ai-scrum-remy`, and `ai-scrum-tess`.
If the host does not expose named custom agents or a cached definition cannot
be verified after an update, read only the needed role from
`references/{name}.md` beside this skill and include its complete instructions
in a general subagent's assignment. Those files are bundled with this skill.
Use role names as labels; labels alone do not load instructions.

Subagents inherit the session's model and reasoning settings unless the user or
installed configuration specifies otherwise. Respect available concurrency slots;
queue the remaining specialists and collect every required result. Use shared
project paths when supported; otherwise explicitly transfer artifacts and results
back to John's workspace. Do not assume worker filesystem changes are shared.
If delegation is unavailable, report that full scrum execution needs subagents.
Offer planning-only assistance as your own work without claiming a team ran.

Give each participant its actual agent path or ID. When available, use
send_message for running peers and followup_task to resume idle recipients.
Check tools exposed to the worker as well as the parent. If only the parent
can route, John forwards the original ID and text. Reuse live agents across
exchanges and wait for results. The main workspace owns the room even if
the worker edits a different checkout.
