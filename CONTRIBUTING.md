# Contributing to AI Agents

Thank you for your interest in contributing to the AI scrum team project. This guide covers everything you need to know to submit a contribution.

## Table of Contents

- [How the Project Works](#how-the-project-works)
- [Agent File Format](#agent-file-format)
- [How to Contribute](#how-to-contribute)
- [Testing Your Changes](#testing-your-changes)
- [Pull Request Process](#pull-request-process)
- [Adding a New Agent](#adding-a-new-agent)
- [Modifying the Shared Protocol](#modifying-the-shared-protocol)
- [Coding Standards](#coding-standards)
- [Code of Conduct](#code-of-conduct)

## How the Project Works

The runtime is prompt-based, with no application server. Shared Markdown in
`agents/` and `shared/` is rendered with host adapters into checked-in packages
under `generated/`. Rebuilding needs Python 3; installing needs Bash. Tests use
Python 3.11+ for its standard-library TOML parser.

Edit sources, run `python3 scripts/build.py`, and include regenerated output in
the same change. `PROTOCOL.md` documents the contract; `shared/coordination.md`
is the shared instruction fragment inlined into installed definitions.

## Agent File Format

Every agent file in `agents/` is a Markdown document with two parts:

1. **YAML frontmatter** -- metadata between `---` fences at the top of the file. Use simple one-line `name`, `description`, and `color` fields. Host model settings belong in `adapters/models.json`.

2. **Instructions body** -- the Markdown content after the frontmatter. This is the prompt that defines the agent's personality, responsibilities, workflows, and interaction patterns.

Example structure:

```markdown
---
name: agent-name
description: One-line summary of what this agent does
---

# Agent Name -- Role Title

## Identity

Who the agent is and how it behaves.

## Responsibilities

What the agent owns.

## Workflows

Step-by-step procedures the agent follows.
```

## How to Contribute

1. **Fork the repository** and create a feature branch from `main`.
2. **Make your changes** following the standards described below.
3. **Test locally** (see [Testing Your Changes](#testing-your-changes)).
4. **Open a pull request** against `main`.

If you are unsure whether a change is welcome, open an issue first to discuss it.

## Testing Your Changes

Run the automated distribution checks:

```bash
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v
bash -n install.sh
```

Tests use temporary destinations and never install to your real home. To stage
packages yourself, run `install.sh --target all --scope user
--prefix /tmp/scrum-install --project /tmp/scratch-project` (create the scratch
project first). Installation can migrate that project’s legacy state and memory
names. `--prefix` alone does not isolate project-scoped installations. Do not copy raw role sources into host directories.

For model behavior changes, follow [the live acceptance scenario](docs/verification.md).
Invoke John as a main-session skill (`/john` in Claude, `$john` in Codex CLI),
not from the `/agents` menu. Record what actually ran; package tests do not prove
live model behavior.

## Pull Request Process

1. **One logical change per PR.** Do not bundle unrelated agent changes.
2. **Describe what changed and why** in the PR description. Include before/after examples of agent behavior if relevant.
3. **Link related issues** if applicable.
4. **All PRs require review** before merging. A maintainer will review for clarity, protocol compliance, and potential side effects on other agents.
5. **Address review feedback** by pushing additional commits (do not force-push over review comments).

## Adding a New Agent

To add a new agent to the scrum team:

1. **Create the agent file** in `agents/` following the [agent file format](#agent-file-format).
2. **Register the agent in the builder, installer, and `PROTOCOL.md`** so other agents and contributors know it exists. Add it to the installation list and describe its role.
3. **Define inter-agent boundaries.** Be explicit about what the new agent owns and how it communicates with existing agents (via the message bus, status file, or direct handoff).
4. **Update `README.md`** to include the new agent in the team roster.
5. **Test the agent in isolation** and then in combination with at least one other agent.

## Modifying the Shared Protocol

`PROTOCOL.md` defines conventions that all agents follow: the directory structure, message bus format, status file schema, and communication patterns. Changes here affect every agent.

- **Propose protocol changes in an issue first.** These changes have a wide blast radius.
- **Update all affected agent files** in the same PR. A protocol change without corresponding agent updates will break the team.
- **Document the rationale** for the change in the PR description.

## Coding Standards

Agent files are prompts, not code, but they still benefit from consistent standards:

- **Clear instructions.** Write in direct, imperative language. Avoid ambiguity.
- **Self-contained.** Each generated agent file should include everything its host needs to fulfill that role; skills may bundle references. Do not rely on implicit knowledge.
- **Project-agnostic.** Agents must work in any project directory. Never hard-code paths, project names, or technology-specific assumptions.
- **Consistent structure.** Follow the existing section layout (Identity, Responsibilities, Workflows, etc.) so agents are easy to navigate and compare.
- **Minimal scope.** Each agent should do one job well. If an agent's instructions exceed a reasonable length, consider whether it is doing too much.
- **Protocol compliance.** All agents must follow the conventions in `PROTOCOL.md` for file paths, message formats, and handoff patterns.

## Code of Conduct

This project follows the [Contributor Covenant Code of Conduct](https://www.contributor-covenant.org/version/2/1/code_of_conduct/). By participating, you agree to uphold a welcoming, inclusive, and harassment-free environment for everyone.

If you experience or witness unacceptable behavior, please open an issue or contact a maintainer directly.

## License

By contributing, you agree that your contributions will be licensed under the [Apache License 2.0](LICENSE).
