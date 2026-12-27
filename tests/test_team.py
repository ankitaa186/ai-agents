"""Exercise installed helpers from separate processes in disposable projects."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TeamRoom(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="team room ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "project"
        self.state = self.root / ".scrum"
        self.state.mkdir(parents=True)
        self.status = self.state / "status.md"
        self.status.write_text("Existing sprint\n")
        self.install()
        self.helpers = [
            self.root / ".agents/skills/john/scripts/team.py",
            self.root / ".claude/skills/john/scripts/team.py",
            ROOT / "generated/chatgpt/ai-scrum-team/skills/john/scripts/team.py",
        ]

    def install(self, *args):
        subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(self.root),
                        "--prefix", str(self.base / "profile"), *args], check=True,
                       stdout=subprocess.DEVNULL, cwd=self.root)

    def call(self, actor, *args, host=0, fails=None):
        result = subprocess.run([sys.executable, "-B", str(self.helpers[host]),
                                 "--project", str(self.root), "--as", actor, *map(str, args)],
                                cwd=self.base, capture_output=True, text=True)
        if fails:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(fails, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

    def test_cross_host_question_copy_reply_and_replay(self):
        self.assertEqual(self.call("john", "overview")["visibility"], "team-room")
        self.assertFalse((self.state / "room").exists())
        question = ("send", "aria", "Where should validation live?", "--cc", "tess",
                    "--kind", "question", "--story", "4.1", "--channel", "architecture",
                    "--key", "design-41")
        sent = self.call("dave", *question)
        self.assertEqual(self.call("dave", *question, host=1), sent)
        self.call("dave", "send", "aria", "Changed request", "--key", "design-41", fails="retry key")
        self.assertEqual(self.call("aria", "inbox", host=1), [sent])
        self.assertEqual(self.call("tess", "inbox"), [sent])
        self.assertEqual(self.call("penny", "inbox"), [])
        self.call("penny", "reply", sent["id"], "not addressed", fails="recipient")
        copy = self.call("tess", "reply", sent["id"], "Test at the boundary")
        self.assertEqual(self.call("john", "overview")["pending"], [sent])
        answer = self.call("aria", "reply", sent["id"], "Public API boundary", host=1)
        self.assertEqual(self.call("john", "overview", host=2)["pending"], [])
        self.assertEqual(self.call("dave", "inbox", "--after", copy["id"]), [answer])
        self.assertEqual(self.call("tess", "history", "--thread", sent["id"],
                                   "--story", "4.1", "--channel", "architecture"), [sent, copy, answer])
        self.assertEqual(self.status.read_text(), "Existing sprint\n")
        self.assertFalse((self.state / "bus").exists())

    def test_visibility_preserves_history_and_survives_reinstall(self):
        notes = [self.call("aria", "send", "team", k, "--kind", k)
                 for k in ("note", "challenge", "decision", "meeting", "block", "result")]
        for host in range(len(self.helpers)):
            self.assertEqual(self.call("john", "feed", host=host), notes)
        self.call("john", "visibility", "collaborative", host=1)
        self.assertEqual(self.call("john", "overview", host=2)["visibility"], "collaborative")
        self.assertEqual(self.call("john", "feed"), notes[1:])
        self.call("dave", "visibility", "quiet", fails="John")
        self.call("john", "visibility", "quiet")
        self.assertEqual(self.call("john", "feed"), [notes[2], *notes[4:]])
        self.assertEqual(self.call("tess", "inbox"), notes)
        self.install("--uninstall", "--yes")
        for helper in self.helpers[:2]:
            self.assertFalse(helper.exists())
        self.install()
        self.assertEqual(self.call("john", "overview")["visibility"], "quiet")
        self.call("john", "visibility", "team-room")
        self.assertEqual(self.call("john", "feed", host=1), notes)

    def test_parallel_messages_and_duplicate_retries(self):
        def send(number):
            return self.call("dave", "send", "tess", f"check {number}", "--key", f"message-{number}",
                             host=number % 2)
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(send, [*range(10), 1, 1, 2]))
        self.assertEqual(results[1], results[10])
        inbox = self.call("tess", "inbox")
        self.assertEqual([m["id"] for m in inbox], list(range(1, 11)))
        self.assertEqual({m["text"] for m in inbox}, {f"check {i}" for i in range(10)})

    def assign(self, name, role, *args):
        self.call("john", "assign", name, role, "Handle assignment", "--story", "1.2", *args)

    def test_concurrent_claim_exclusion_and_release(self):
        self.assign("a", "dave", "--files", "src")
        self.assign("b", "dave-2", "--files", "src/main.py")
        self.assign("c", "tess", "--files", "tests")
        def try_claim(pair):
            actor, task = pair
            try:
                return self.call(actor, "claim", task)
            except AssertionError as exc:
                self.assertIn("overlaps", str(exc))
                return None
        with ThreadPoolExecutor(max_workers=3) as pool:
            first, second, third = pool.map(try_claim, [("dave", "a"), ("dave-2", "b"), ("tess", "c")])
        self.assertIsNotNone(third)
        self.assertEqual(sum(bool(x) for x in (first, second)), 1)
        winner = first or second
        released = self.call("john", "release", winner["task"], "Verified worker stopped", "--claim", winner["id"])
        requeued, = self.call(winner["actor"], "inbox", "--after", winner["id"])
        self.assertEqual(requeued["updated"], released["id"])
        replacement = self.call(winner["actor"], "claim", winner["task"])
        self.assertNotEqual(replacement["id"], winner["id"])
        self.call(winner["actor"], "submit", winner["task"], "old evidence",
                  "--claim", winner["id"], fails="stale")
        self.assertEqual(self.call("john", "board")[winner["task"]]["claim"], replacement["id"])

    def test_dependency_requires_verified_submission(self):
        self.assign("fix", "dave", "--files", "src/math.py")
        self.assign("audit", "remy", "--depends", "fix")
        invitation, = self.call("remy", "inbox", host=1)
        self.assertEqual(invitation["task"], "audit")
        self.assertEqual(invitation["waiting_for"], ["fix"])
        self.call("tess", "claim", "fix", fails="owner")
        claim = self.call("dave", "claim", "fix", "--key", "start")["id"]
        self.call("john", "accept", "fix", "premature", "--claim", claim, fails="submitted")
        self.call("dave", "submit", "fix", "tests green", "--claim", claim)
        self.call("dave", "claim", "fix", "--key", "start", fails="expired claim")
        self.call("remy", "claim", "audit", fails="dependencies")
        self.call("dave", "accept", "fix", "self approval", "--claim", claim, fails="John")
        accepted = self.call("john", "accept", "fix", "integrated diff verified", "--claim", claim)
        ready, = self.call("remy", "inbox", "--after", invitation["id"])
        self.assertEqual(ready["waiting_for"], [])
        self.assertEqual(ready["updated"], accepted["id"])
        self.assertEqual(self.call("remy", "inbox", "--after", ready["updated"]), [])
        self.call("remy", "claim", "audit")
        self.assertEqual(self.call("remy", "inbox"), [])
        self.assertEqual(self.call("john", "board")["audit"]["state"], "active")
        self.assertEqual(self.status.read_text(), "Existing sprint\n")

    def test_moved_project_requires_reconciling_old_workers(self):
        self.assign("one", "dave", "--files", "src/")
        self.assign("two", "dave-2", "--files", "src/test.py")
        claim = self.call("dave", "claim", "one")
        self.root = self.root.rename(self.base / "moved")
        self.call("dave-2", "claim", "two", host=2, fails="another project root")
        self.call("john", "release", "one", "old session stopped", "--claim", claim["id"], host=2)
        self.call("dave-2", "claim", "two", host=2)

    def test_standup_preserves_cross_story_dependencies_and_pending_questions(self):
        self.assign("base", "aria")
        self.call("john", "assign", "next", "dave", "Build", "--story", "1.3", "--depends", "base")
        question = self.call("dave", "send", "aria", "Approved?", "--story", "1.3", "--kind", "question")
        self.assertEqual(self.call("john", "board", "--story", "1.3")["next"]["waiting_for"], ["base"])
        claim = self.call("aria", "claim", "base")["id"]
        self.call("aria", "submit", "base", "Draft completed", "--claim", claim)
        self.call("john", "accept", "base", "Checked draft", "--claim", claim)
        open_work = self.call("john", "overview", "--open", host=1)
        self.assertEqual(list(open_work["tasks"]), ["next"])
        self.assertEqual(open_work["tasks"]["next"]["waiting_for"], [])
        self.assertEqual(open_work["pending"], [question])
        self.assertEqual(self.call("john", "overview", "--story", "1.2")["pending"], [])
        self.assertEqual(len(self.call("john", "board")), 2)

    def test_overlapping_edits_require_real_separate_worktree(self):
        git = ["git", "-C", str(self.root)]
        for args in (["init", "-q"], ["-c", "user.name=Test", "-c", "user.email=test@example.org",
                                      "commit", "-qm", "base", "--allow-empty"]):
            subprocess.run(git + args, check=True)
        other = self.base / "isolated"
        subprocess.run(git + ["worktree", "add", "-q", "--detach", str(other), "HEAD"], check=True)
        self.assign("first", "dave", "--files", "logic.py")
        self.assign("second", "dave-2", "--files", "logic.py")
        self.call("dave", "claim", "first")
        self.call("dave-2", "claim", "second", fails="overlaps")
        self.call("dave-2", "claim", "second", "--worktree", self.base, fails="same Git")
        second = self.call("dave-2", "claim", "second", "--worktree", other)
        self.assertEqual(Path(second["workspace"]), other.resolve())
        self.assertFalse((other / ".scrum").exists())
        (other / "logic.py").write_text("tested")
        self.call("dave-2", "submit", "second", "Checked", "--claim", second["id"],
                  "--check-files", "logic.py")
        accept = ("accept", "second", "Integrated", "--claim", second["id"])
        self.call("john", *accept, fails="missing evidence file")
        (self.root / "logic.py").write_text("different")
        self.call("john", *accept, fails="differ in main checkout")
        (self.root / "logic.py").write_text("tested")
        self.call("john", *accept, host=1)

    def test_changed_review_evidence_blocks_acceptance_until_rechecked(self):
        self.assign("review", "remy")
        claim = self.call("remy", "claim", "review")["id"]
        source = self.root / "main.js"
        source.write_text("original")
        submit = ("submit", "review", "Checks passed", "--claim", claim, "--check-files")
        self.call("remy", *submit, ".scrum/status.md", fails="shared state")
        evidence = self.call("remy", *submit, "main.js", "--key", "first")
        source.write_text("modified")
        self.assertEqual(self.call("remy", *submit, "main.js", "--key", "first"), evidence)
        self.call("john", "accept", "review", "done", "--claim", claim, fails="main.js")
        self.assertEqual(self.call("john", "board")["review"]["state"], "submitted")
        self.call("john", "release", "review", "Redo review", "--claim", claim)
        self.assertNotIn("sha256", self.call("john", "board")["review"])

    def test_match_requires_same_reviewed_and_tested_files(self):
        path = self.root / "game.js"
        path.write_text("reviewed")
        for name, role in (("review", "remy"), ("verify", "tess"), ("later", "tess")):
            self.assign(name, role)
            claim = self.call(role, "claim", name)["id"]
            self.call(role, "submit", name, "Passed", "--claim", claim, "--check-files", "game.js")
            accept = ("accept", name, "Verified", "--claim", claim)
            if name == "review":
                self.call("john", *accept)
            elif name == "verify":
                self.call("john", *accept, "--match", "review", host=1)
                path.write_text("unreviewed change")
            else:
                self.call("john", *accept, "--match", "review", fails="do not match")
        self.assertEqual(self.call("john", "board")["later"]["state"], "submitted")

    def test_refuse_unsafe_paths_and_broken_history(self):
        for name in ("../other", ".scrum/status.md", ".git/config", "/tmp/outside"):
            self.call("john", "assign", "bad", "dave", "edit", "--story", "1.1",
                      "--files", name, fails="project")
        self.call("penny", "send", "team", "hello")
        room = self.state / "room"
        (room / "0000000001.json").rename(room / "0000000002.json")
        self.call("penny", "send", "team", "later", fails="incomplete room")
        self.assertEqual(len(list(room.iterdir())), 1)

    def test_refuse_symlinked_room(self):
        (self.state / "room").symlink_to(self.base, target_is_directory=True)
        self.call("penny", "send", "team", "hello", fails="symlink")
        self.assertFalse(list(self.base.glob("*.json")))
