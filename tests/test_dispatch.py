"""Exercise installed coordinator entrypoints with disposable, offline CLI doubles."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

DOUBLE = r'''
import json, os, sys, time
from pathlib import Path
here = Path(__file__)
prompt = sys.stdin.read()
args = sys.argv[1:]
assert os.getcwd() != os.environ["PROJECT"]
assert "Review the parser" in prompt and "# Remy" in prompt
assert "Review the parser" not in str(args)
assert "unrelated private message" not in prompt
with (here.parent / "calls").open("a") as log:
    print(here.name, file=log)
mode = os.environ.get("MODE")
if mode == "timeout":
    time.sleep(10)
if mode == "fail":
    sys.exit("sensitive provider error")
if mode == "edit":
    (Path(os.environ["PROJECT"]) / "parser.py").write_text("changed")
answer = "--Evidence from " + here.name
if here.name == "codex":
    assert args[0] == "exec" and args[-1] == "-" and "--ephemeral" in args
    assert args[args.index("--sandbox")+1] == "read-only"
    if mode != "empty":
        Path(args[args.index("--output-last-message")+1]).write_text(answer)
    print("irrelevant CLI noise")
else:
    assert "--print" in args and args[args.index("--tools")+1] == ""
    assert "--strict-mcp-config" in args
    print(json.dumps(dict(subtype="success", is_error=mode == "error", result=answer)))
'''


class Consultations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="scrum mixed ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "project"
        (self.root / ".scrum").mkdir(parents=True)
        (self.root / "parser.py").write_text("original")
        subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(self.root),
                        "--prefix", str(self.base / "profile")], check=True, stdout=subprocess.DEVNULL)
        self.skills = [self.root / ".agents/skills/john", self.root / ".claude/skills/john",
                       ROOT / "generated/chatgpt/ai-scrum-team/skills/john"]
        for cli in ("codex", "claude"):
            path = self.base / cli
            path.write_text(f"#!{sys.executable}\n" + DOUBLE)
            path.chmod(0o700)
        self.team("send", "penny", "unrelated private message")
        self.team("assign", "review", "remy-2", "Review the parser", "--story", "4.1")

    def team(self, *args):
        out = subprocess.check_output([sys.executable, str(self.skills[0] / "scripts/team.py"),
                                       "--project", str(self.root), "--as", "john", *args])
        return json.loads(out)

    def dispatch(self, *args, task="review", via="codex", host=0, mode="", error=None):
        result = subprocess.run([sys.executable, str(self.skills[host] / "scripts/dispatch.py"),
                                 "--project", str(self.root), task, "--via", via, *args],
                                env={**os.environ, "PATH": str(self.base), "PROJECT": str(self.root),
                                     "MODE": mode}, cwd=self.base, capture_output=True, text=True)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertNotIn("sensitive provider error", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_mixed_handoff_with_matching_evidence(self):
        self.team("assign", "second", "remy", "Review the parser", "--story", "4.1", "--depends", "review")
        files = ["--include", "parser.py"]
        before = self.team("overview")
        preview = self.dispatch(*files)
        self.assertTrue(preview["preview"])
        self.assertEqual(self.team("overview"), before)
        self.dispatch("--run", task="second", error="not ready")
        self.assertFalse((self.base / "calls").exists())
        first = self.dispatch("--run", *files, host=1)
        self.assertEqual(first["text"], "--Evidence from codex")
        self.assertEqual(first["sha256"], preview["sha256"])
        self.dispatch("--run", error="not ready")
        self.team("accept", "review", "checked", "--claim", str(first["claim"]))
        second = self.dispatch("--run", *files, via="claude", host=2, task="second")
        self.assertEqual(second["text"], "--Evidence from claude")
        self.assertEqual(self.team("board")["second"]["state"], "submitted")
        self.team("accept", "second", "checked", "--claim", str(second["claim"]), "--match", "review")
        self.assertEqual((self.base / "calls").read_text().splitlines(), ["codex", "claude"])
        self.assertEqual(self.team("board")["second"]["provider"], "claude")

    def test_no_automatic_retry_or_false_evidence(self):
        for via, mode, error in [("claude", "error", "failed consultation"), ("codex", "fail", "exited"),
                                 ("codex", "empty", "missing Codex"), ("claude", "timeout", "timed out"),
                                 ("codex", "edit", "inputs changed")]:
            self.dispatch("--include", "parser.py", "--run", "--timeout", "1", via=via,
                          mode=mode, error=error)
            task = self.team("board")["review"]
            self.assertEqual(task["state"], "active")
            self.assertNotIn("evidence", task)
            self.dispatch("--run", error="not ready")
            self.team("release", "review", "checked", "--claim", str(task["claim"]))
        self.assertEqual(len((self.base / "calls").read_text().splitlines()), 5)

    def test_held_work_never_invokes_a_provider(self):
        task = self.team("board")["review"]
        self.team("defer", "review", "Owner paused", "--at", str(task["updated"]))
        for index in range(len(self.skills)):
            self.dispatch("--run", via="claude", host=index, error="not ready")
            self.dispatch(host=index, error="not ready")
        self.assertFalse((self.base / "calls").exists())
        self.assertEqual(self.team("board")["review"]["state"], "deferred")

    def test_preflight_guardrails(self):
        self.team("assign", "self", "john", "Plan", "--story", "4")
        self.team("assign", "edit", "dave", "Build", "--story", "4", "--files", "parser.py")
        self.dispatch("--run", task="self", error="main session")
        self.dispatch("--run", task="edit", error="native workers")
        self.dispatch("--run", "--include", "../codex", error="project-relative")
        self.dispatch("--run", "--include", ".scrum/status.md", error="shared state")
        (self.base / "claude").unlink()
        self.dispatch("--run", via="claude", error="not on PATH")
        self.assertFalse((self.base / "calls").exists())
        self.assertEqual(self.team("board")["review"]["state"], "queued")
