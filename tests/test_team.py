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

    def test_in_session_refresh_is_local_read_only_and_guarded(self):
        initial = self.call("john", "brief")["orientation"]
        self.assertEqual(initial["action"], "orient")
        self.assertIn("SKILL.md", initial["instruction"])
        seen = ("--seen", initial["revision"])
        self.assertEqual(self.call("john", *seen, "orient")["action"], "current")
        self.assertNotIn("orientation", self.call("tess", "brief"))
        self.call("tess", *seen, "orient", fails="only John")
        self.assertFalse((self.state / "room").exists())
        sent = self.call("john", *seen, "send", "team", "Existing decision", "--key", "original")
        self.assertNotIn("seen", sent)
        task = self.call("john", "assign", "hold", "dave", "Wait", "--story", "1.1")
        self.call("john", "defer", "hold", "Owner postponed", "--at", task["id"])
        def snapshot():
            return {file: (file.read_bytes(), file.stat().st_mtime_ns)
                    for file in self.state.rglob("*") if file.is_file()}
        original = snapshot()
        skill = self.helpers[0].parents[1]
        (skill / "SKILL.md.bak.1234").write_text("unrelated backup")
        (skill / "SKILL.md").touch()
        self.install("--update")
        self.assertEqual(self.call("john", *seen, "brief")["orientation"]["action"], "current")
        native = self.root / ".codex/agents/ai-scrum-dave.toml"
        native.write_text(native.read_text() + "# customization\n")
        self.install("--reuse")
        after = self.call("john", *seen, "brief")
        self.assertEqual(after["held"], ["hold"])
        self.assertEqual(after["ready"], [])
        refresh = after["orientation"]
        self.assertEqual(refresh["action"], "reorient")
        self.assertEqual(refresh["modified"], ["agents/" + native.name])
        self.assertNotEqual(refresh["revision"], seen[1])
        self.call("john", *seen, "send", "team", "stale", fails="reorient")
        new = ("--seen", refresh["revision"])
        self.assertEqual(self.call("john", *new, "orient")["action"], "current")
        self.assertEqual(self.call("john", *seen, "orient")["action"], "reorient")
        self.install("--update")
        self.assertEqual(self.call("john", *new, "orient")["action"], "reorient")
        self.assertEqual(self.call("john", *seen, "orient")["action"], "current")
        self.assertEqual(self.call("john", *seen, "send", "team", "Existing decision",
                                   "--key", "original"), sent)
        self.assertEqual(snapshot(), original)

    def test_orientation_is_per_host_and_works_before_boot(self):
        self.status.unlink()
        self.state.rmdir()
        versions = []
        for host, name in enumerate(("codex", "claude", "chatgpt")):
            result = self.call("john", "orient", host=host)
            self.assertEqual(result["host"], name)
            self.assertEqual(result["modified"], [])
            self.assertEqual(result["action"], "orient")
            versions.append(result["revision"])
        self.assertEqual(len(set(versions)), 3)
        native = self.root / ".claude/agents/tess.md"
        native.write_text(native.read_text() + "New guidance\n")
        self.assertEqual(self.call("john", "--seen", versions[0], "orient")["action"], "current")
        self.assertEqual(self.call("john", "--seen", versions[1], "orient", host=1)["action"],
                         "reorient")
        self.assertFalse(self.state.exists())

    def test_unreadable_install_preserves_brief_and_stops_guarded_writes(self):
        seen = ("--seen", self.call("john", "orient")["revision"])
        skill = self.helpers[0].parents[1]
        role = skill / "references/penny.md"
        role.unlink()
        role.symlink_to(self.status)
        result = self.call("john", *seen, "brief")
        self.assertEqual(result["orientation"]["action"], "incomplete")
        self.assertEqual(result["orientation"]["missing"], ["skills/john/references/penny.md"])
        self.assertEqual(result["latest"], 0)
        (skill / "references/package.json").write_text("invalid json")
        self.assertEqual(self.call("john", *seen, "orient")["action"], "unavailable")
        (skill / "scripts/orientation.py").unlink()
        self.assertEqual(self.call("john", "brief")["orientation"]["action"], "unavailable")
        self.call("john", *seen, "visibility", "quiet", fails="reorient")
        self.assertFalse((self.state / "room").exists())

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

    def test_owner_hold_and_approval_survive_reinstall(self):
        self.assign("fix", "dave")
        self.assign("test", "tess", "--depends", "fix")
        self.call("dave", "defer", "fix", "Later", "--at", 1, fails="John")
        deferred = self.call("john", "defer", "fix", "Owner paused", "--at", 1, "--key", "pause")
        self.install("--update")
        self.assertEqual(self.call("dave", "inbox", host=1), [])
        summary = self.call("john", "brief", host=2)
        self.assertEqual(summary["held"], ["fix"])
        self.assertEqual(summary["ready"], [])
        self.assertFalse(summary["tasks"]["test"]["ready"])
        self.call("dave", "claim", "fix", fails="held")
        self.call("john", "block", "fix", "Bypass", "--at", deferred["id"], fails="hold")
        self.call("john", "resume", "fix", "Retry", "--at", deferred["id"], fails="approval")
        self.call("john", "resume", "fix", "Retry", "--at", 1, "--approval", "old", fails="stale")
        self.call("john", "resume", "fix", "Requested", "--at", deferred["id"],
                  "--approval", "owner request 23", host=1)
        self.assertEqual(self.call("dave", "brief")["ready"], ["fix"])
        self.assertEqual(self.call("john", "defer", "fix", "Owner paused", "--at", 1, "--key", "pause"),
                         deferred)
        self.assertEqual(self.call("dave", "inbox", "--after", deferred["id"])[0]["approval"], "owner request 23")
        self.call("tess", "claim", "test", fails="dependencies")

    def test_interrupted_claim_and_cancelled_dependency(self):
        self.assign("fix", "dave")
        self.assign("review", "remy", "--depends", "fix")
        claim = self.call("dave", "claim", "fix", "--key", "worker")["id"]
        self.call("john", "block", "fix", "Wait", "--at", claim, fails="claim")
        submitted = self.call("dave", "submit", "fix", "local evidence", "--claim", claim)
        self.call("john", "block", "fix", "Wait", "--at", claim, "--claim", claim, fails="stale")
        hold = self.call("john", "block", "fix", "Wait", "--at", submitted["id"], "--claim", claim)
        self.call("john", "accept", "fix", "Old", "--claim", claim, fails="stale")
        self.call("dave", "claim", "fix", "--key", "worker", fails="expired claim")
        self.assertNotIn("evidence", self.call("john", "board")["fix"])
        self.call("john", "resume", "fix", "Resolved", "--at", hold["id"])
        fresh = self.call("dave", "claim", "fix")["id"]
        self.call("dave", "submit", "fix", "Stale", "--claim", claim, fails="stale")
        wait = self.call("john", "await-owner", "fix", "Need approval", "--at", fresh, "--claim", fresh)
        self.call("john", "resume", "fix", "No approval", "--at", wait["id"], fails="approval")
        stop = self.call("john", "cancel", "fix", "Abandoned", "--at", wait["id"])
        self.call("john", "resume", "fix", "Try", "--at", stop["id"], "--approval", "new", fails="closed")
        self.call("remy", "claim", "review", fails="dependencies")
        self.assertEqual(list(self.call("john", "board", "--open")), ["review"])
        self.assertEqual(self.call("john", "brief")["ready"], [])

    def test_legacy_owner_release_is_read_only_and_held(self):
        self.assign("x", "tess")
        claim = self.call("tess", "claim", "x")["id"]
        reason = "Deferred by owner. Experimental patch set aside, do not resume automatically."
        self.call("john", "release", "x", reason, "--claim", claim, fails="defer")
        path = self.state / "room/0000000003.json"
        old = json.dumps(dict(actor="john", action="release", task="x", id=3, claim=claim, text=reason))
        path.write_text(old)
        task = self.call("john", "board")["x"]
        self.assertTrue(task["legacy_hold"])
        self.assertEqual(task["state"], "deferred")
        self.call("tess", "claim", "x", fails="held")
        self.assertFalse(self.call("tess", "inbox"))
        self.assertEqual(path.read_text(), old)

    def test_decision_challenge_revision_and_retirement(self):
        self.assertEqual(self.call("john", "recall"), [])
        self.assertFalse((self.state / "room").exists())
        self.call("aria", "send", "team", "Keep the cache", "--kind", "decision")
        args = ["--kind", "decision", "--source", "event:1", "--why", "Cold starts",
                "--revisit", "When workload changes", "--story", "1.2"]
        self.call("john", "remember", "cache", "Keep", *args, fails="alternatives")
        args += ["--alternative", "No cache increased latency", "--dissent", "Tess found stale reads"]
        saved = self.call("john", "remember", "cache", "Keep", *args, "--key", "keep")
        self.assertEqual(self.call("john", "remember", "cache", "Keep", *args, "--key", "keep", host=1), saved)
        self.assertEqual(len(self.call("john", "recall", "--legacy")), 2)
        self.assertEqual(self.call("tess", "brief", "--story", "1.2")["decision_messages"], [1])
        self.assertEqual(self.call("john", "recall", "--story", "1.3"), [])
        self.assertEqual(self.call("aria", "recall", "--query", "STALE")[0]["status"], "current")
        flag = self.call("tess", "flag", "cache", "Stale reads", "--source", "test_cache", "--at", saved["id"])
        brief = self.call("john", "brief", host=2)
        self.assertEqual(brief["knowledge"], [])
        self.assertEqual(brief["review_needed"][0]["flags"][0]["actor"], "tess")
        self.call("john", "remember", "cache", "Disable", *args, "--replaces", saved["id"], fails="stale")
        new = self.call("john", "remember", "cache", "Disable", *args, "--replaces", flag["id"],
                        "--source", "event:3", host=1)
        self.assertEqual(self.call("john", "recall", "--name", "cache")[0]["text"], "Disable")
        self.call("aria", "retire", "cache", "Removed", "--at", new["id"], "--source", "PR 7", fails="author")
        self.call("john", "retire", "cache", "Removed", "--at", new["id"], "--source", "PR 7")
        self.install("--update")
        self.assertEqual(self.call("john", "recall"), [])
        history = self.call("john", "recall", "--history", "--name", "cache")
        self.assertEqual([r["status"] for r in history], ["retired", "superseded"])
        self.assertEqual(history[1]["superseded_by"], new["id"])
        self.assertEqual(history[0]["retirement"]["source"], ["PR 7"])
        self.assertEqual(self.status.read_text(), "Existing sprint\n")
        self.assertFalse((self.state / "bus").exists())

    def test_role_scoping_and_due_reviews(self):
        args = ["--why", "Empty cases", "--revisit", "Next design", "--source", "test_case"]
        self.call("remy", "remember", "lint", "Lint", "--kind", "lesson", *args, "--scope", "team", fails="John")
        self.call("tess-2", "remember", "lint", "Lint", "--kind", "lesson", *args, fails="primary role")
        self.call("tess", "remember", "lint", "Lint", "--kind", "preference", *args, fails="John")
        self.call("tess", "remember", "lint", "Lint", "--kind", "lesson", *args, "--source", "event:5", fails="source")
        self.call("tess", "remember", "lint", "Lint", "--kind", "mistake", *args, "--review-on", "2000-01-01")
        self.call("john", "remember", "compact", "Small reports", "--kind", "preference", *args,
                  "--review-on", "2999-01-01")
        self.call("john", "remember", "standup", "Verify", "--scope", "john", "--kind", "lesson", *args)
        self.assertEqual(len(self.call("john", "brief")["knowledge"]), 2)
        self.assertEqual(self.call("aria", "brief")["review_needed"], [])
        self.assertEqual(self.call("tess-2", "brief", "--story", "1.9")["review_needed"][0]["name"], "lint")
        self.assertEqual([r["name"] for r in self.call("dave", "recall", "--role", "dave")], ["compact"])
        self.assertEqual(self.call("john", "recall", "--kind", "mistake")[0]["status"], "review-needed")
        self.assertFalse(self.call("john", "feed"))

    def test_knowledge_update_race_keeps_one_head(self):
        args = ["--kind", "lesson", "--why", "Test failed", "--revisit", "Next build",
                "--source", "test_empty"]
        initial = self.call("john", "remember", "retry", "once", *args)

        def replace(value):
            try:
                return self.call("john", "remember", "retry", value, *args, "--replaces", initial["id"])
            except AssertionError as error:
                self.assertIn("stale record", str(error))
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            winners = list(filter(None, pool.map(replace, ("twice", "never"))))
        self.assertEqual(len(winners), 1)
        current, = self.call("john", "recall")
        self.assertEqual(current["text"], winners[0]["text"])
        self.assertEqual(self.call("john", "recall", "--query", "once"), [])
