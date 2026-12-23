# Repository guidance

This repository distributes an AI scrum team for Claude Code, Codex, and capable
ChatGPT workspaces. There is no application/API runtime.

- Edit shared role sources in `agents/`, state rules in `shared/coordination.md`,
  host instructions in `adapters/`, and model defaults in `adapters/models.json`.
- `scripts/build.py` generates the checked-in `generated/` packages. Never edit
  generated files directly. Installed agent definitions must be self-contained;
  skills may use bundled references, never paths back to this checkout.
- Preserve the `.scrum/` paths, story IDs, Markdown bus/status formats, and legacy
  migration behavior. John alone writes shared status/bus; specialists return
  decisions. Do not run multiple John sessions against one project state tree.
- John is a main-session skill, not a spawned specialist. Host adapters must use
  actual available delegation tools and report missing capabilities honestly.
- Role sources use simple one-line `name`, `description`, and `color` metadata.
  Keep model identifiers and host tool syntax in adapters/configuration.
- Do not install into the user's home to test. Use `install.sh --prefix` with a
  temporary directory and pass a scratch `--project` to isolate memory migration.
  Automatic detection can select project installs even when `--prefix` is set.

Validation after changes:

```bash
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v
bash -n install.sh
```

Python 3.11+ is required for the test suite's standard-library TOML parser.
Distinguish package/install checks from live model acceptance tests documented in
`docs/verification.md`. Do not claim a host session passed unless it actually ran.
