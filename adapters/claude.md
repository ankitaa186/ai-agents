## Claude Code adapter

Invoke John with `/john` in the main conversation. Do not use `context: fork`
or spawn John as a subagent. The installed `john.md` agent is only a compatibility
entry telling callers to load the persona into the main conversation.

Delegate specialists through the available Claude Code Agent tool with
`subagent_type` set to `penny`, `aria`, `dave`, `remy`, or `tess`. Supply the full
assignment context. Use background execution when supported and collect actual
results before advancing dependent stages. Respect the host's concurrency limit.
If a named specialist is unavailable, report the missing installation instead of
pretending it ran. Specialist model defaults are configured in agent frontmatter;
John uses the main session's model.

After an update check the project or user agent files for the active scope.
Use the refreshed definition on the next delegation. If the host still offers
an obsolete role, pause that delegation and report the reload needed.

When named peers expose SendMessage, give each a unique name and route questions
directly. If Agent Teams is already available, use its teammate addresses and
shared tasks for concurrent discussions. Supply each teammate the installed role
instructions and project context. Do not enable experiments or change settings.
Where only result-returning agents are available, use the room and John's
follow-ups. Match room IDs to host tasks to avoid duplicate assignments.
