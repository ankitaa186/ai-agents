"""Cross-process orchestration with local CLI doubles. No provider login or network."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOUBLE = r'''
import json,sys,time,os
from pathlib import Path
here = Path(__file__)
binary = here.name
base = here.parent
args = sys.argv[1:]
prompt = sys.stdin.read()
request = json.loads(prompt.splitlines()[-1])
assert os.getcwd() != str(base / "project")
assert "private note" not in prompt
actor = request["actor"]
if binary == "claude":
    assert args[args.index("--max-budget-usd")+1] == "0.25"
    assert args[args.index("--tools")+1] == ""
else:
    assert args[args.index("--sandbox")+1] == "read-only"
with (base / "calls").open("a") as stream:
    print(json.dumps([actor,binary,request]),file=stream)
mode = request.get("assignment","")
if mode=="slow":
    time.sleep(4)
if mode=="barrier":
    for _ in range(60):
        if len((base / "calls").read_text().splitlines()) >= 2:
            break
        time.sleep(0.04)
    else:
        sys.exit(13)
if mode=="fail":
    sys.exit("sensitive worker error")
if "question" in request:
    assert "inputs" not in request and "assignment" not in request
    result = dict(type="answer",text="Validate at the API")
elif mode=="ask" and not request["exchanges"]:
    result = dict(type="question",to="aria",text="Where to validate?")
elif mode=="unauthorized":
    result = dict(type="question",to="remy",text="Where to validate?")
else:
    if mode=="ask":
        assert request["exchanges"][0]["answer"]=="Validate at the API"
    if mode=="review":
        assert request["inputs"]=={"parser.txt":"Reviewed output"}
    files={name:"Reviewed output" for name in request["outputs"]}
    if mode=="escape":
        files["../outside"]="bad"
    result=dict(type="result",text="checked "+mode,files=files)
if binary=="codex":
    Path(args[args.index("--output-last-message")+1]).write_text(json.dumps(result))
else:
    print(json.dumps(dict(subtype="success",is_error=False,result=json.dumps(result))))
'''


class Coordinator(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="scrum runner ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.project = self.base / "project"
        (self.project / ".scrum").mkdir(parents=True)
        subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(self.project),
                        "--prefix", str(self.base / "prefix")], check=True, stdout=subprocess.DEVNULL)
        self.hosts = [self.project / ".agents", self.project / ".claude",
                      ROOT / "generated/chatgpt/ai-scrum-team"]
        self.config = dict(name="round1", concurrency=2, max_calls=6, window_seconds=60,
                           timeout_seconds=6, claude_call_cents=25, unpriced_codex=True, routes={})
        self.path = self.base / "plan.json"
        self.calls = self.base / "calls"
        for name in ("codex", "claude"):
            cli = self.base / name
            cli.write_text("#!" + sys.executable + "\n" + DOUBLE)
            cli.chmod(0o700)
        (self.base / "git").symlink_to(shutil.which("git"))
        self.env = {**os.environ, "PATH": str(self.base), "TMPDIR": str(self.base)}
        self.team("john", "send", "penny", "private note")

    def command(self, script, *parts, host=0):
        return [sys.executable, "-B", str(self.hosts[host] / "skills/john/scripts" / script),
                "--project", str(self.project), *map(str, parts)]

    def call(self, *parts, script="coordinator.py", host=0, fails=None):
        p = subprocess.run(self.command(script, *parts, host=host), env=self.env, cwd=self.base,
                           capture_output=True, text=True, timeout=16)
        if fails:
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(fails, p.stderr)
            return
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        return json.loads(p.stdout)

    def team(self, actor, *parts, **kwargs):
        return self.call("--as", actor, *parts, script="team.py", **kwargs)

    def assign(self, name, actor, mode, *extra, via="codex", **options):
        self.team("john", "assign", name, actor, mode, "--story", "7.1", *extra)
        self.config["routes"][name] = dict(via=via, **options)

    def preview(self, **kwargs):
        self.path.write_text(json.dumps(self.config))
        return self.call("preview", self.path, **kwargs)

    def execute(self, token, *extra, **kwargs):
        return self.call("run", self.path, "--approve", token, *extra, **kwargs)

    def wait(self, check):
        until = time.monotonic() + 9
        while time.monotonic() < until:
            if check():
                return
            time.sleep(0.08)
        self.fail(str(self.call("status")))

    def test_real_peer_turn_and_repeat_from_other_installed_host(self):
        self.assign("consult", "dave", "ask", peers={"aria": "claude"})
        before = self.team("john", "overview")
        token = self.preview()["approval"]
        self.assertEqual(self.team("john", "overview"), before)
        self.assertFalse(self.calls.exists())
        status = self.execute(token, host=2)
        self.assertEqual(status["failures"], [])
        self.assertEqual(status["calls"], 3)
        self.assertEqual(status["unpriced_calls"], 2)
        self.assertEqual(status["reserved_cents"], 25)
        history = self.team("john", "history")
        self.assertEqual([(e["actor"],e["kind"]) for e in history[-2:]],
                         [("dave","question"),("aria","answer")])
        self.assertEqual(history[-1]["parent"], history[-2]["id"])
        self.assertEqual(self.team("john", "board")["consult"]["state"], "submitted")
        token2 = self.preview(host=1)["approval"]
        self.assertEqual(token, token2)
        self.execute(token2, host=1)
        self.assertEqual(len(self.calls.read_text().splitlines()), 3)

    def test_reject_changed_inputs_and_protect_holds(self):
        (self.project / "input").write_text("old")
        self.assign("review", "remy", "review", include=["input"])
        token = self.preview()["approval"]
        (self.project / "input").write_text("new")
        self.execute(token, fails="approval")
        token = self.preview()["approval"]
        revision = self.team("john", "board")["review"]["updated"]
        self.team("john", "defer", "review", "Owner asked", "--at", revision)
        self.execute(token, fails="approval")
        self.execute(self.preview()["approval"])
        self.assertFalse(self.calls.exists())
        self.assertEqual(self.team("john", "board")["review"]["state"], "deferred")

    def test_dollar_limit_persists_across_restarts(self):
        self.assign("first", "dave", "budget", via="claude")
        self.assign("other", "tess", "review", via="claude")
        self.config.update(budget_cents=35, concurrency=1)
        token = self.preview()["approval"]
        for _ in range(2):
            result = self.execute(token)
            self.assertEqual(result["state"], "spending limit")
            self.assertEqual(result["calls"], 1)
            self.assertFalse(result["failures"])
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        self.assertEqual(self.team("john", "board")["first"]["state"], "submitted")
        self.config["routes"]["other"]["peers"] = {"aria":"codex"}
        self.preview(fails="other -> aria: Codex has no dollar cap, incompatible with budget_cents")
        self.config["routes"]["other"]["via"] = "codex"
        self.preview(fails="dollar cap")

    def test_parallelism_and_call_limit(self):
        self.assign("one", "remy", "barrier")
        self.assign("two", "tess", "barrier")
        self.assign("three", "dave", "never")
        self.config["max_calls"] = 2
        token = self.preview()["approval"]
        result = self.execute(token)
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["state"], "call limit")
        self.assertEqual(self.execute(token)["calls"], 2)
        self.assertEqual(self.team("john", "board")["three"]["state"], "queued")

    def test_worker_cannot_authorize_peer_or_file_edits(self):
        self.assign("peer", "dave", "unauthorized")
        self.assign("write", "aria", "escape")
        result = self.execute(self.preview()["approval"])
        self.assertEqual(len(result["failures"]), 2)
        self.assertFalse((self.base / "outside").exists())
        self.assertEqual(len(self.team("john", "history")), 1)

    def test_stall_and_abort_do_not_requeue_or_submit(self):
        self.assign("slow", "tess", "slow")
        self.config["timeout_seconds"] = 1
        token = self.preview()["approval"]
        result = self.execute(token)
        self.assertEqual(result["failures"][0]["reason"], "timeout")
        self.assertEqual(self.execute(token)["calls"], 1)
        self.assertEqual(self.team("john", "board")["slow"]["state"], "active")

    def test_background_exclusion_and_stop(self):
        self.assign("slow", "tess", "slow")
        token = self.preview()["approval"]
        start = self.execute(token, "--background")
        self.wait(self.calls.exists)
        self.execute(token, host=1, fails="already running")
        self.call("stop", start["session"]+1, fails="not running")
        self.call("stop", start["session"], host=1)
        self.wait(lambda: not self.call("status")["running"])
        status = self.call("status")
        self.assertEqual(status["state"], "stopped")
        self.assertEqual(status["calls"], 1)
        self.assertEqual(self.team("john", "board")["slow"]["state"], "active")

    def test_uncertain_crash_needs_reconciliation(self):
        self.assign("slow", "tess", "slow")
        token = self.preview()["approval"]
        start = self.execute(token, "--background")
        self.wait(self.calls.exists)
        os.kill(start["pid"], signal.SIGKILL)
        self.wait(lambda: not self.call("status")["running"])
        self.assertEqual(len(self.call("status")["uncertain"]), 1)
        self.execute(token, fails="uncertain call")
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        # The test double may outlive its coordinator. Leave its temporary directory until it exits.
        time.sleep(4.1)

    def test_detached_edits_and_verified_dependency_watch(self):
        def git(*parts):
            return subprocess.check_output(["git", "-C", str(self.project), *parts], text=True).strip()
        git("init", "-q")
        target = self.project / "parser.txt"
        target.write_text("original")
        git("add", "parser.txt")
        git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "base")
        self.assign("build", "dave", "edit", "--files", "parser.txt", base=git("rev-parse","HEAD"),
                    include=["parser.txt"])
        self.assign("check", "remy", "review", "--depends", "build",
                    outputs_from={"parser.txt":"build"}, via="claude")
        token = self.preview()["approval"]
        self.execute(token, "--watch", "--background")
        self.wait(lambda: self.team("john", "board")["build"]["state"] == "submitted")
        task = self.team("john", "board")["build"]
        self.assertEqual(target.read_text(), "original")
        result = Path(task["workspace"]) / "parser.txt"
        self.assertEqual(result.read_text(), "Reviewed output")
        self.team("john", "accept", "build", "unmerged", "--claim", task["claim"], fails="differ")
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        target.write_text(result.read_text())
        self.team("john", "accept", "build", "checked", "--claim", task["claim"])
        self.wait(lambda: not self.call("status")["running"])
        self.assertEqual(self.call("status")["failures"], [])
        review = self.team("john", "board")["check"]
        self.assertEqual(review["state"], "submitted")
        self.assertEqual(review["sha256"], task["sha256"])
        self.assertEqual(self.execute(token)["calls"], 2)

    def test_live_hold_stops_the_worker_and_invalidates_old_grant(self):
        self.assign("slow", "tess", "slow")
        token = self.preview()["approval"]
        self.execute(token, "--background")
        self.wait(self.calls.exists)
        task = self.team("john", "board")["slow"]
        hold = self.team("john", "defer", "slow", "Owner paused", "--claim", task["claim"],
                         "--at", task["updated"])
        self.wait(lambda: not self.call("status")["running"])
        self.assertEqual(self.team("john", "board")["slow"]["state"], "deferred")
        self.assertTrue(self.call("status")["failures"])
        self.team("john", "resume", "slow", "Reapproved", "--approval", "New request", "--at", hold["id"])
        self.execute(token)
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        self.assertEqual(self.team("john", "board")["slow"]["state"], "queued")

    def test_wait_and_resume_after_manual_acceptance(self):
        self.assign("first", "penny", "plan")
        self.assign("second", "aria", "design", "--depends", "first")
        token = self.preview()["approval"]
        result = self.execute(token)
        self.assertEqual(result["state"], "waiting")
        self.assertEqual(result["calls"], 1)
        claim = self.team("john", "board")["first"]["claim"]
        self.team("john", "accept", "first", "Verified", "--claim", claim)
        result = self.execute(token, host=1)
        self.assertEqual(result["calls"], 2)
        self.assertEqual(result["state"], "idle")
        self.assertEqual(self.team("john", "board")["second"]["state"], "submitted")

    def test_provider_failure_requires_review_and_never_leaks_stderr(self):
        self.assign("one", "aria", "fail")
        self.assign("two", "tess", "never")
        self.config["concurrency"] = 1
        token = self.preview()["approval"]
        for _ in range(2):
            result = self.execute(token)
            self.assertEqual(result["state"], "needs review")
            self.assertEqual(result["calls"], 1)
        for event in (self.project / ".scrum/room").glob("*.json"):
            self.assertNotIn("sensitive worker error", event.read_text())

    def test_expiration_and_scope_restrictions(self):
        self.assign("slow", "tess", "slow")
        self.config.update(window_seconds=1)
        token = self.preview()["approval"]
        self.assertEqual(self.execute(token)["state"], "expired")
        self.execute(token, fails="expired")
        self.config["routes"]["slow"]["peers"] = {"john":"claude"}
        self.preview(fails="main session")
        self.config["routes"]["slow"] = {"via":"codex","include":[".scrum/private"]}
        self.preview(fails="shared state")
        self.config["routes"]["slow"] = {"via":"codex","outputs_from":{"x":"another"}}
        self.preview(fails="dependency output")
        self.config["routes"]["slow"] = {"via":"codex","shell":"untrusted"}
        self.preview(fails="unknown route")
        self.config["routes"]["slow"] = {"via":"codex"}
        self.config.pop("unpriced_codex")
        self.preview(fails="dollar cap")
