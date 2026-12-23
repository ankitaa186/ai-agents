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
