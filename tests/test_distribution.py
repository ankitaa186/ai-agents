"""Package and installer integration checks; never install into the real home."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build", ROOT / "scripts/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ai-scrum-test-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.prefix = self.base / "home with spaces"
        self.project = self.base / "project"
        self.project.mkdir()

    def install(self, *args, root=ROOT, ok=True, input=None, use_defaults=False):
        # Existing detection tests explicitly exercise opt-in auto mode.
        selection = [] if use_defaults else ["--target", "auto", "--scope", "auto"]
        result = subprocess.run(
            ["bash", str(root / "install.sh"), "--prefix", str(self.prefix), *selection, *args],
            cwd=self.project, text=True, capture_output=True, input=input,
            env={**os.environ, "CODEX_HOME": str(self.base / "must-not-use")},
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.base / "must-not-use").exists())
        return result

    def test_generated_output_is_current_and_complete(self):
        expected = build.render()
        actual = {str(p.relative_to(ROOT / "generated")): p.read_text()
                  for p in (ROOT / "generated").rglob("*") if p.is_file()}
        self.assertEqual(actual, expected)

    def test_native_definitions_and_bundled_roles_match(self):
        for role in build.ROLES:
            with (ROOT / f"generated/codex/agents/ai-scrum-{role}.toml").open("rb") as stream:
                agent = tomllib.load(stream)
            self.assertEqual(agent["name"], f"ai-scrum-{role}")
            self.assertNotIn("model", agent)  # inherit the selected session model
            body = (ROOT / f"generated/codex/skills/john/references/{role}.md").read_text()
            self.assertEqual(agent["developer_instructions"], body)
            claude = (ROOT / f"generated/claude/agents/{role}.md").read_text()
            self.assertIn('model: "opus"', claude)
            self.assertTrue(claude.endswith(body))
        plugin = ROOT / "generated/chatgpt/ai-scrum-team"
        manifest = json.loads((plugin / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(manifest["name"], plugin.name)
        self.assertTrue((plugin / manifest["skills"] / "john/SKILL.md").is_file())
        for role in build.ROLES:
            self.assertTrue((plugin / f"skills/john/references/{role}.md").is_file())

    def test_auto_claude_fallback_and_idempotence(self):
        self.install()
        agents = self.prefix / ".claude/agents"
        self.assertEqual({p.stem for p in agents.glob("*.md")}, {"john", *build.ROLES})
        self.assertTrue((self.prefix / ".claude/skills/john/SKILL.md").exists())
        self.assertFalse((self.prefix / ".codex").exists())
        before = {p: p.stat().st_mtime_ns for p in self.prefix.rglob("*") if p.is_file()}
        self.install("--update")
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in before})
        self.assertFalse(list(self.prefix.rglob("*.bak.*")))

    def test_codex_install_has_all_fallback_roles(self):
        self.install("--target", "codex")
        self.assertFalse((self.prefix / ".claude").exists())
        for role in build.ROLES:
            self.assertTrue((self.prefix / f".codex/agents/ai-scrum-{role}.toml").exists())
            self.assertTrue((self.prefix / f".agents/skills/john/references/{role}.md").exists())

    def test_open_conversation_detects_same_version_package_update(self):
        self.install(use_defaults=True)
        (self.project / ".scrum").mkdir()
        helpers = [self.project / folder / "skills/john/scripts/team.py"
                   for folder in (".agents", ".claude")]

        def brief(helper, *args):
            output = subprocess.check_output(
                [sys.executable, "-B", str(helper), "--project", str(self.project),
                 "--as", "john", *args, "brief"], cwd=self.base)
            return json.loads(output)["orientation"]

        before = [brief(helper) for helper in helpers]
        source = self.base / "next release"
        for directory in ("agents", "shared", "adapters", "scripts", "docs"):
            shutil.copytree(ROOT / directory, source / directory)
        for name in ("install.sh", "VERSION", "LICENSE"):
            shutil.copy(ROOT / name, source)
        with (source / "agents/aria.md").open("a") as stream:
            stream.write("\nUpdated architecture guidance.\n")
        subprocess.run([sys.executable, str(source / "scripts/build.py")], check=True,
                       capture_output=True)
        self.install("--update", root=source, use_defaults=True)
        for helper, last in zip(helpers, before):
            current = brief(helper, "--seen", last["revision"])
            self.assertEqual(current["action"], "reorient")
            self.assertEqual(current["version"], last["version"])
            self.assertEqual(current["modified"], [])
            self.assertEqual(brief(helper, "--seen", current["revision"])["action"], "current")
            self.assertEqual(brief(helper)["action"], "orient")
        self.assertEqual(list((self.project / ".scrum").iterdir()), [])

    def test_update_preserves_customizations_and_other_agents(self):
        self.install("--target", "all")
        custom = self.prefix / ".codex/agents/ai-scrum-dave.toml"
        custom.write_text("user customization\n")
        unrelated = custom.with_name("unrelated.toml")
        unrelated.write_text("keep me")
        self.install("--target", "all", "--update")
        backups = list(custom.parent.glob(custom.name + ".bak.*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(), "user customization\n")
        self.assertEqual(unrelated.read_text(), "keep me")
        self.assertNotEqual(custom.read_text(), "user customization\n")

    def test_uninstall_is_targeted_and_preserves_changed_files(self):
        self.install("--target", "all")
        skill = self.prefix / ".agents/skills/john/SKILL.md"
        skill.write_text("custom skill")
        extra = skill.with_name("personal-notes.md")
        extra.write_text("keep")
        self.install("--target", "codex", "--uninstall", "--yes")
        self.assertFalse(skill.exists())
        self.assertEqual(next(skill.parent.glob("SKILL.md.bak.*")).read_text(), "custom skill")
        self.assertEqual(extra.read_text(), "keep")
        self.assertTrue((self.prefix / ".claude/agents/john.md").exists())
        self.assertFalse(list((self.prefix / ".codex/agents").glob("*.toml")))
        self.install("--target", "all", "--uninstall", "--yes")
        self.assertFalse(list((self.prefix / ".claude/agents").glob("*.md")))

    def test_uninstall_cancel(self):
        self.install()
        self.install("--uninstall", input="n\n")
        self.assertTrue((self.prefix / ".claude/agents/john.md").exists())

    def test_migration_preserves_state_and_colliding_memories(self):
        memory = self.project / ".scrum/memory"
        memory.mkdir(parents=True)
        (memory / ".fenny.md").write_text("old John")
        (memory / ".david.md").write_text("old Dave")
        (memory / ".dave.md").write_text("current Dave")
        status = self.project / ".scrum/status.md"
        status.write_text("Existing story 4.1 in review")
        bus = self.project / ".scrum/bus/2026-01-01.md"
        bus.parent.mkdir()
        bus.write_text("existing history")
        self.install("--target", "all")
        self.assertEqual((memory / ".john.md").read_text(), "old John")
        self.assertFalse((memory / ".fenny.md").exists())
        self.assertEqual((memory / ".david.md").read_text(), "old Dave")
        self.assertEqual((memory / ".dave.md").read_text(), "current Dave")
        self.assertEqual(status.read_text(), "Existing story 4.1 in review")
        self.assertEqual(bus.read_text(), "existing history")
        self.install("--target", "codex", "--update")
        self.assertEqual(status.read_text(), "Existing story 4.1 in review")

    def test_legacy_agents_are_backed_up(self):
        old = self.prefix / ".claude/agents/fenny.md"
        old.parent.mkdir(parents=True)
        old.write_text("legacy custom agent")
        self.install()
        self.assertFalse(old.exists())
        self.assertEqual(next(old.parent.glob("fenny.md.bak.*")).read_text(), "legacy custom agent")

    def test_invalid_options_do_not_write(self):
        for args in (("--target", "invalid"), ("--target",), ("--prefix",), ("--wat",)):
            self.install(*args, ok=False)
            self.assertFalse(self.prefix.exists())

    def test_missing_package_fails_before_partial_install(self):
        source = self.base / "source"
        source.mkdir()
        shutil.copy(ROOT / "install.sh", source / "install.sh")
        shutil.copytree(ROOT / "generated", source / "generated")
        (source / "generated/codex/skills/john/references/tess.md").unlink()
        self.install("--target", "all", root=source, ok=False)
        self.assertFalse(self.prefix.exists())

    def test_symlink_destination_is_not_overwritten(self):
        target = self.base / "personal-file"
        target.write_text("untouched")
        dest = self.prefix / ".claude/agents/john.md"
        dest.parent.mkdir(parents=True)
        dest.symlink_to(target)
        self.install(ok=False)
        self.assertEqual(target.read_text(), "untouched")

    def test_check_detects_stale_generation(self):
        output = self.base / "rendered"
        command = [sys.executable, str(ROOT / "scripts/build.py"), "--output", str(output)]
        subprocess.run(command, check=True, capture_output=True)
        (output / "claude/agents/penny.md").write_text("stale")
        result = subprocess.run(command + ["--check"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((output / "claude/agents/penny.md").read_text(), "stale")

    def test_auto_target_reuses_both_user_installations(self):
        self.install("--target", "all")
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns)
                  for p in self.prefix.rglob("*") if p.is_file()}
        result = self.install()
        self.assertIn("install claude (user scope)", result.stdout)
        self.assertIn("install codex (user scope)", result.stdout)
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before})

    def test_auto_target_does_not_add_claude_to_codex_install(self):
        self.install("--target", "codex")
        self.install()
        self.assertFalse((self.prefix / ".claude").exists())

    def test_project_install_keeps_both_hosts_and_shared_state(self):
        state = self.project / ".scrum/status.md"
        state.parent.mkdir()
        state.write_text("shared sprint")
        self.install("--target", "all", "--scope", "project")
        self.assertFalse(self.prefix.exists())
        self.assertTrue((self.project / ".claude/agents/dave.md").is_file())
        self.assertTrue((self.project / ".codex/agents/ai-scrum-dave.toml").is_file())
        self.assertTrue((self.project / ".agents/skills/john/SKILL.md").is_file())
        result = self.install()
        self.assertIn("install claude (project scope)", result.stdout)
        self.assertIn("install codex (project scope)", result.stdout)
        self.assertFalse(self.prefix.exists())
        self.assertEqual(state.read_text(), "shared sprint")
        self.install("--target", "claude", "--uninstall", "--yes")
        self.assertFalse((self.project / ".claude/agents/dave.md").exists())
        self.assertTrue((self.project / ".codex/agents/ai-scrum-dave.toml").exists())
        self.assertEqual(state.read_text(), "shared sprint")

    def test_auto_scope_preserves_mixed_project_and_user_installs(self):
        self.install("--target", "claude", "--scope", "project")
        self.install("--target", "codex", "--scope", "user")
        result = self.install()
        self.assertIn("install claude (project scope)", result.stdout)
        self.assertIn("install codex (user scope)", result.stdout)
        self.assertFalse((self.prefix / ".claude").exists())
        self.assertFalse((self.project / ".codex").exists())

    def test_project_install_wins_without_rewriting_user_install(self):
        self.install("--target", "codex", "--scope", "user")
        user_agent = self.prefix / ".codex/agents/ai-scrum-dave.toml"
        user_agent.write_text("personal settings")
        self.install("--target", "codex", "--scope", "project")
        result = self.install("--update")
        self.assertIn("user installation remains untouched", result.stdout)
        self.assertEqual(user_agent.read_text(), "personal settings")

    def test_new_second_host_joins_existing_project_install(self):
        self.install("--scope", "project", "--target", "claude")
        self.install("--target", "all")
        self.assertFalse(self.prefix.exists())
        self.assertTrue((self.project / ".codex/agents/ai-scrum-dave.toml").is_file())

    def test_reuse_keeps_customizations_and_repairs_missing_files(self):
        self.install("--target", "all")
        custom = self.prefix / ".claude/agents/dave.md"
        custom.write_text("my model and instructions")
        missing = self.prefix / ".agents/skills/john/references/tess.md"
        missing.unlink()
        self.install("--reuse")
        self.assertEqual(custom.read_text(), "my model and instructions")
        self.assertTrue(missing.is_file())
        self.assertFalse(list(self.prefix.rglob("*.bak.*")))

    def test_status_is_read_only_even_with_legacy_state(self):
        legacy = self.project / ".claude/scrum/status.md"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("legacy sprint")
        result = self.install("--target", "all", "--status")
        self.assertIn("State migration:", result.stdout)
        self.assertFalse(self.prefix.exists())
        self.assertFalse((self.project / ".scrum").exists())
        self.assertEqual(legacy.read_text(), "legacy sprint")

    def test_each_single_legacy_tree_migrates_without_touching_host_config(self):
        for host in ("claude", "codex"):
            with self.subTest(host=host):
                project = self.base / f"legacy-{host}"
                memory = project / f".{host}/scrum/memory"
                memory.mkdir(parents=True)
                (memory / ".fenny.md").write_text("remember this")
                status = memory.parent / "status.md"
                status.write_text("story history")
                settings = project / f".{host}/settings.json"
                settings.write_text("host settings")
                self.install("--project", str(project), "--target", "all")
                self.assertFalse(memory.parent.exists())
                self.assertEqual((project / ".scrum/status.md").read_text(), "story history")
                self.assertEqual((project / ".scrum/memory/.john.md").read_text(), "remember this")
                self.assertEqual(settings.read_text(), "host settings")

    def test_competing_legacy_trees_require_selection_before_any_install(self):
        for host in ("claude", "codex"):
            state = self.project / f".{host}/scrum/status.md"
            state.parent.mkdir(parents=True)
            state.write_text(f"{host} sprint")
        result = self.install("--target", "all", ok=False)
        self.assertIn("Both legacy state trees exist", result.stderr)
        self.assertFalse(self.prefix.exists())
        self.assertFalse((self.project / ".scrum").exists())
        self.install("--target", "all", "--state-source", "codex")
        self.assertEqual((self.project / ".scrum/status.md").read_text(), "codex sprint")
        self.assertEqual((self.project / ".claude/scrum/status.md").read_text(), "claude sprint")
        self.install("--target", "all")  # canonical state now wins; no second migration
        self.assertEqual((self.project / ".scrum/status.md").read_text(), "codex sprint")
        self.assertEqual((self.project / ".claude/scrum/status.md").read_text(), "claude sprint")

    def test_existing_shared_state_and_both_legacy_trees_are_preserved(self):
        files = []
        for directory in (".scrum", ".claude/scrum", ".codex/scrum"):
            path = self.project / directory / "status.md"
            path.parent.mkdir(parents=True)
            path.write_text(directory)
            files.append(path)
        before = {p: p.read_bytes() for p in files}
        self.install("--target", "all")
        self.assertEqual(before, {p: p.read_bytes() for p in files})
        self.install("--target", "all", "--uninstall", "--yes")
        self.assertEqual(before, {p: p.read_bytes() for p in files})

    def test_run_from_git_subdirectory_uses_repo_root(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        root = self.project
        self.project = root / "nested"
        self.project.mkdir()
        state = root / ".claude/scrum/status.md"
        state.parent.mkdir(parents=True)
        state.write_text("root state")
        self.install("--scope", "project", "--target", "all")
        self.assertTrue((root / ".codex/agents/ai-scrum-dave.toml").is_file())
        self.assertEqual((root / ".scrum/status.md").read_text(), "root state")
        self.assertFalse((self.project / ".scrum").exists())
        self.assertFalse((self.project / ".claude").exists())

    def test_unrelated_tool_directories_do_not_trigger_install_detection(self):
        (self.project / ".codex").mkdir()
        (self.project / ".claude").mkdir()
        (self.project / ".codex/config.toml").write_text("unrelated settings")
        self.install()
        self.assertTrue((self.prefix / ".claude/agents/john.md").exists())
        self.assertFalse((self.prefix / ".codex").exists())
        self.assertFalse((self.project / ".claude/agents").exists())

    def test_invalid_state_path_fails_before_install(self):
        (self.project / ".scrum").write_text("not a directory")
        self.install("--target", "all", ok=False)
        self.assertFalse(self.prefix.exists())

    def test_reuse_preserves_legacy_custom_agent(self):
        legacy = self.prefix / ".claude/agents/fenny.md"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("custom orchestrator")
        self.install("--reuse")
        self.assertEqual(legacy.read_text(), "custom orchestrator")

    def test_defaults_install_both_in_project_without_changing_user_install(self):
        self.install("--target", "all", "--scope", "user")
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns)
                  for p in self.prefix.rglob("*") if p.is_file()}
        result = self.install(use_defaults=True)
        self.assertIn("install claude (project scope)", result.stdout)
        self.assertIn("install codex (project scope)", result.stdout)
        self.assertTrue((self.project / ".claude/skills/john/SKILL.md").is_file())
        self.assertTrue((self.project / ".agents/skills/john/SKILL.md").is_file())
        self.assertTrue((self.project / ".codex/agents/ai-scrum-dave.toml").is_file())
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before})

    def test_defaults_fresh_install_and_repeat_stay_project_scoped(self):
        self.install(use_defaults=True)
        self.assertFalse(self.prefix.exists())
        before = {p: p.stat().st_mtime_ns for p in self.project.rglob("*") if p.is_file()}
        self.install(use_defaults=True)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in before})
        self.assertFalse(self.prefix.exists())

    def test_default_target_and_scope_can_be_overridden_independently(self):
        self.install("--target", "codex", use_defaults=True)
        self.assertFalse((self.project / ".claude").exists())
        self.assertTrue((self.project / ".codex/agents/ai-scrum-dave.toml").is_file())
        self.install("--scope", "user", use_defaults=True)
        self.assertTrue((self.prefix / ".claude/agents/john.md").is_file())
        self.assertTrue((self.prefix / ".codex/agents/ai-scrum-dave.toml").is_file())


if __name__ == "__main__":
    unittest.main()
