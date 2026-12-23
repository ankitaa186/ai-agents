# Claude Code repository guidance

Read `AGENTS.md` for the shared source layout, compatibility contract, and checks.

Claude installations come from `generated/claude/`, not directly from `agents/`.
`./install.sh` defaults to both hosts in the selected project (`--target all
--scope project`). Use explicit `--target auto --scope auto` for detection-based
selection, or `--scope user` for a user-level installation. Invoke `/john` in the main conversation. Do not spawn John through
`/agents`; the legacy John agent file is retained only as a persona reference.
