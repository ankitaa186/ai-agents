"""Scheduled work in disposable projects, with fake providers and local-only delivery adapters."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import dashboard
import engineering as eng
import policy
sys.path.pop(0)

NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)


class Scheduled(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="scrum schedule ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "project"
        self.state = self.root / ".scrum"
        self.state.mkdir(parents=True)
        self.file = self.state / "config.yaml"

    def set(self, **patch):
        policy.save(self.root, patch, policy.load(self.root)[1])

    def cycle(self, now=NOW):
        with eng.database(self.root, True) as db, eng.exclusive(eng.directory(self.root)):
            return eng.cycle(self.root, db, now)["runs"]

    def metric(self, job, value):
        file = self.state / "engineering/metrics" / (job + ".json")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"latency": {"value": value, "threshold": 2, "impact": 4}}))

    def test_yaml_compatibility_and_optimistic_updates(self):
        self.assertEqual(eng.report(self.root)["revision"], "new")
        self.assertEqual(list(self.state.iterdir()), [])
        self.file.write_text('engineering:\n  enabled: true\n  autonomy_level: 3\n'
                             '  timezone: America/Los_Angeles\nschedules:\n'
                             '  health_check:\n    day: monday\n    time: "09:30" # local\n')
        cfg, rev = policy.load(self.root)
        self.assertNotIn("every", cfg["schedules"]["health_check"])
        self.assertEqual(policy.parse(policy.dump(cfg)), cfg)
        self.set(schedules={"health_check": {"every": "4h"}})
        self.assertNotIn("day", policy.load(self.root)[0]["schedules"]["health_check"])
        with self.assertRaisesRegex(ValueError, "changed"):
            policy.save(self.root, {"engineering": {"enabled": False}}, rev)
        self.assertTrue(policy.load(self.root)[0]["engineering"]["enabled"])

    def test_malformed_and_symlink_safety(self):
        for value in ['enabled: true', 'engineering:\n  enabled: yes', 'engineering:\n  autonomy_level: true',
                      'engineering:\n  enabled: true\n  enabled: false', 'engineering:\n  timezone: Nowhere',
                      'limits:\n  concurrent_agents: 0', 'schedules:\n  daily_review:\n    every: 0h',
                      'schedules:\n  daily_review:\n    time: 25:00', '{"limits":{},"limits":{}}',
                      'permissions:\n  push: "true"', 'engineering: !!custom xyz']:
            self.file.write_text(value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                policy.load(self.root)
        self.file.unlink()
        self.file.symlink_to(self.home/"private")
        with self.assertRaises(ValueError):
            policy.load(self.root)
        (self.state / "engineering").symlink_to(self.home)
        with self.assertRaises(ValueError):
            self.cycle()
        self.assertFalse((self.home / "history.sqlite3").exists())

    def test_policy_caps_pause_and_timing(self):
        self.set(engineering={"enabled": True, "autonomy_level": 5},
                 activity_levels={"log_analysis": 2}, schedules={"health_check": {"level": 3}})
        self.assertEqual(self.cycle(NOW - timedelta(minutes=1)), [])
        self.assertEqual(self.cycle(NOW + timedelta(minutes=5)), [])
        self.assertEqual(self.cycle()[0]["status"], "investigated")
        self.assertEqual(eng.report(self.root, NOW)["runs"][0]["level"], 2)
        self.assertEqual(self.cycle(), [])
        self.set(engineering={"paused_until": (NOW + timedelta(hours=7)).isoformat()})
        self.assertEqual(self.cycle(NOW + timedelta(hours=6)), [])
        self.assertTrue(self.cycle(NOW + timedelta(hours=12)))
        for patch in ({"paused": True}, {"paused": False, "autonomy_level": 0}, {"enabled": False}):
            self.set(engineering=patch)
            self.assertEqual(self.cycle(NOW + timedelta(days=1)), [])

    def test_dst_gap_folds_calendar_and_clock_rollback(self):
        cfg = policy.validate({"engineering": {"timezone": "America/Los_Angeles", "enabled": True},
                               "schedules": {"daily_review": {"time": "01:30"}}})
        def due(iso):
            return policy.schedule(cfg, datetime.fromisoformat(iso))["daily_review"]["due"]
        self.assertTrue(due("2026-11-01T08:31:00+00:00"))
        self.assertIsNone(due("2026-11-01T09:31:00+00:00"))
        cfg["schedules"]["daily_review"]["time"] = "02:30"
        self.assertIsNone(due("2026-03-08T10:30:00+00:00"))
        self.set(engineering={"enabled": True})
        self.cycle()
        self.cycle(NOW + timedelta(days=1))
        self.assertEqual(self.cycle(), [])

    def test_health_outcomes_and_deduplication(self):
        self.set(engineering={"enabled": True}, permissions={"inspect_logs": True})
        for i, value in enumerate((9, 4, 1)):
            self.metric("health_check", value)
            self.cycle(NOW + timedelta(days=i))
        finding, = eng.report(self.root)["findings"]
        self.assertEqual((finding["baseline"], finding["hits"], finding["value"], finding["score"]),
                         (9, 2, 1, 0))
        report = self.cycle(NOW.replace(hour=8) + timedelta(days=3))[0]
        self.assertEqual(report["job"], "morning_briefing")
        self.assertIn("none recorded", report["detail"])

    def test_events_limits_pause_stale_and_restart(self):
        self.set(engineering={"enabled": True, "autonomy_level": 2}, limits={"daily_investigations": 1},
                 schedules={"incident_review": {"enabled": True}})
        with eng.database(self.root, True) as db, db:
            for k, age in [("a", 0), ("b", 3), ("c", 86401)]:
                db.execute("INSERT INTO signals VALUES('incident',?,?)", (k, NOW.timestamp() - age))
        when = NOW + timedelta(minutes=12)
        self.assertEqual([r["status"] for r in self.cycle(when)], ["investigated", "limited"])
        self.assertEqual(self.cycle(when), [])
        with eng.database(self.root, True) as db, db:
            db.execute("UPDATE runs SET status='external' WHERE id=1")
        self.assertEqual(self.cycle(NOW + timedelta(days=1)), [])
        self.assertEqual(eng.report(self.root)["review"][0]["status"], "uncertain")
        with eng.exclusive(eng.directory(self.root)), self.assertRaisesRegex(ValueError, "already running|running"):
            self.cycle()

    def post(self, body, editor=True, origin="http://127.0.0.1:9000"):
        h = dashboard.Handler.__new__(dashboard.Handler)
        h.server = SimpleNamespace(root=self.root, settings=editor, prefix="/private/", authority="127.0.0.1:9000")
        h.path = "/private/engineering"
        data = json.dumps(body).encode()
        h.headers = {"Origin": origin, "Host": h.server.authority, "Content-Length": str(len(data)),
                     "Content-Type": "application/json", "X-Team-Settings": "1"}
        h.request_version = "HTTP/1.1"
        h.requestline = "POST /private/engineering HTTP/1.1"
        h.rfile, h.wfile = BytesIO(data), BytesIO()
        h.do_POST()
        return h.wfile.getvalue().split(b"\r\n\r\n")

    def test_owner_view_and_conflicts(self):
        body = dict(action="preview", config={"engineering": {"enabled": True}}, revision="new")
        self.assertIn(b"403", self.post(body, editor=False)[0])
        self.assertIn(b"403", self.post(body, origin="https://other.invalid")[0])
        self.assertIn(b"200", self.post(body)[0])
        self.assertFalse(self.file.exists())
        body["action"] = "save"
        self.assertIn(b"200", self.post(body)[0])
        self.assertIn(b"409", self.post(body)[0])
        self.assertTrue(policy.load(self.root)[0]["engineering"]["enabled"])
        self.assertFalse(eng.directory(self.root).exists())


class Installed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="phase8 job ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "project"
        self.state = self.root / ".scrum"
        self.state.mkdir(parents=True)
        subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(self.root),
                        "--prefix", str(self.home / "fakehome")], check=True, stdout=subprocess.DEVNULL)
        self.tools = self.root / ".agents/skills/john/scripts"
        self.env = dict(os.environ, PATH=str(self.home) + os.pathsep + os.environ["PATH"])
        self.cli = self.home / "claude"
        self.cli.write_text("#!" + sys.executable + """
import json,sys
request=json.loads(sys.stdin.read().splitlines()[-1])
files={f:"fixed" for f in request.get("outputs",[])}
out={"text":"checked","approved":True,"files":files}
print(json.dumps({"subtype":"success","is_error":False,"result":json.dumps(out)}))
""")
        self.cli.chmod(0o700)
        self.profile = dict(via="claude", roles=["aria"], goal="Investigate latency", story="case1",
                            claude_call_cents=10, expires=(eng.utc()+timedelta(hours=2)).isoformat())
        self.patch = dict(engineering=dict(enabled=True, autonomy_level=2),
                          limits=dict(daily_model_calls=5, daily_budget_cents=60, concurrent_agents=2),
                          schedules={name: dict(enabled=name=="incident_review") for name in policy.JOBS})

    def call(self, *args, script="engineering.py", tools=None, fails=False):
        result = subprocess.run([sys.executable, "-B", str((tools or self.tools) / script), "--project",
                                 str(self.root), *map(str, args)], env=self.env, text=True,
                                capture_output=True, timeout=15)
        if fails:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def configure(self):
        patch = json.dumps(self.patch)
        preview = self.call("preview", "--patch", patch)
        self.assertFalse((self.state / "config.yaml").exists())
        self.call("apply", "--if-match", preview["revision"], "--patch", patch)
        return self.call("show", tools=self.root / ".claude/skills/john/scripts")

    def approve(self):
        file = self.home / "test.json"
        file.write_text(json.dumps(self.profile))
        args = ("incident_review", file)
        digest = self.call("preview-job", *args)["approval"]
        self.call("approve-job", *args, "--approve", digest)

    def trigger(self, name="test"):
        self.call("notify", "incident", name)
        return self.call("tick")["runs"]

    def test_watch_stop_and_shared_config(self):
        self.assertEqual(self.configure()["config"]["engineering"]["autonomy_level"], 2)
        self.call("pause")
        self.assertEqual(self.trigger(), [])
        self.call("resume")
        watcher = self.call("watch", "--background")
        try:
            self.assertIn("running", self.call("tick", fails=True))
            self.assertTrue(self.call("show")["watcher"]["recent"])
        finally:
            self.call("stop", watcher["session"])
        for _ in range(30):
            time.sleep(.1)
            if self.call("show")["watcher"] is None:
                break
        self.assertEqual(len(self.call("show")["runs"]), 1)

    def test_recurring_specialists_limits_and_host_brief(self):
        self.profile["roles"] = ["penny", "aria"]
        self.patch["limits"]["daily_budget_cents"] = 30
        self.configure()
        self.approve()
        self.call("apply", "--if-match", self.call("show")["revision"], "--patch",
                  '{"engineering":{"paused_until":"2020-01-01T01:00:00Z"}}')
        self.assertEqual(self.trigger()[0]["status"], "investigated")
        self.assertEqual(self.trigger(), [])
        self.assertEqual(self.trigger("second")[0]["status"], "review")
        data = self.call("--as", "john", "brief", script="team.py")["engineering"]
        self.assertEqual(data["usage"]["reserved_cents"], 20)
        self.assertEqual(len(self.call("inspect", 1)["calls"]), 2)
        self.call("revoke", "incident_review")
        self.assertFalse(self.call("show")["grants"])

    def test_changed_inputs_and_holds_block_dispatch(self):
        file = self.root / "docs.txt"
        file.write_text("approved")
        self.profile["include"] = ["docs.txt"]
        self.configure()
        self.approve()
        file.write_text("changed")
        self.assertEqual(self.trigger()[0]["status"], "review")
        file.write_text("approved")
        task = self.call("--as", "john", "assign", "old", "dave", "Postpone", "--story", "case1", script="team.py")
        self.call("--as", "john", "defer", "old", "Wait", "--at", task["id"], script="team.py")
        self.assertEqual(self.trigger("hold")[0]["status"], "review")
        self.assertEqual(self.call("show")["usage"]["calls"], 0)

    def test_failure_consumes_reservation_and_requires_reconciliation(self):
        self.configure()
        self.cli.write_text("#!/bin/sh\nexit 9\n")
        self.approve()
        self.assertEqual(self.trigger()[0]["status"], "uncertain")
        self.assertEqual(self.trigger("another"), [])
        report = self.call("show")
        self.assertEqual(report["usage"]["reserved_cents"], 10)
        self.assertEqual(report["grants"], [])
        self.call("resolve", 1, "--reason", "Confirmed local test process exit")
        self.assertEqual(self.call("tick")["runs"][0]["status"], "investigated")
        self.assertEqual(self.call("show")["usage"]["calls"], 1)

    def test_wrong_digest_and_level_never_run(self):
        self.patch["engineering"]["autonomy_level"] = 1
        self.configure()
        file = self.home / "profile.json"
        file.write_text(json.dumps(self.profile))
        args = ("incident_review", file)
        self.assertIn("permission level", self.call("preview-job", *args, fails=True))
        self.call("apply", "--if-match", self.call("show")["revision"],
                  "--patch", '{"engineering":{"autonomy_level":2}}')
        self.assertIn("differs", self.call("approve-job", *args, "--approve", "wrong", fails=True))
        self.assertFalse(self.call("show")["grants"])

    def prepare_delivery(self):
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()
        git("init", "-q")
        (self.root / "app.txt").write_text("bad")
        git("add", "app.txt")
        git("-c", "user.name=Example", "-c", "user.email=test@example.org", "commit", "-qm", "base")
        adapter = self.home / "test-adapter"
        adapter.write_text('#!/bin/sh\ncase "$1" in\nbaseline|candidate) grep -q fixed app.txt;;\n'
                           '*) echo "$1" >> "$(dirname "$0")/receipts";;\nesac\n')
        adapter.chmod(0o700)
        self.profile.update(roles=["dave"], base=git("rev-parse", "HEAD"), outputs=["app.txt"],
                            check=str(adapter), deliver=str(adapter), deploy=str(adapter))
        self.patch["engineering"]["autonomy_level"] = 5
        self.patch["permissions"] = dict.fromkeys(policy.PERMISSIONS, True)
        self.configure()
        Scheduled.metric(self, "incident_review", 4)
        return adapter

    def test_reviewer_rejection_blocks_delivery(self):
        self.prepare_delivery()
        self.cli.write_text(self.cli.read_text().replace('"approved":True', '"approved":request["actor"]!="remy"'))
        self.approve()
        result = self.trigger()[0]
        self.assertEqual(result["status"], "review")
        self.assertIn("reviewer objections", result["detail"])
        self.assertFalse((self.home / "receipts").exists())
        self.assertEqual(len(self.call("inspect", 1)["calls"]), 3)

    def test_extra_changes_cannot_be_delivered(self):
        adapter = self.prepare_delivery()
        adapter.write_text('#!/bin/sh\nif test "$1" = baseline; then exit 1; fi\ntouch extra.txt\n')
        self.approve()
        self.assertEqual(self.trigger()[0]["status"], "review")
        self.assertEqual(len(self.call("inspect", 1)["calls"]), 1)
        self.assertFalse((self.home / "receipts").exists())

    def test_delivery_failure_does_not_replay(self):
        adapter = self.prepare_delivery()
        adapter.write_text(adapter.read_text().replace('grep -q fixed app.txt;;', 'grep -q fixed app.txt; exit $?;;')
                           + 'if test "$1" = deliver; then exit 1; fi\n')
        self.approve()
        self.assertEqual(self.trigger()[0]["status"], "uncertain")
        self.call("resolve", 1, "--reason", "Reviewed simulated delivery")
        self.assertEqual(self.trigger("second")[0]["status"], "review")
        self.assertEqual((self.home / "receipts").read_text(), "deliver\n")

    def test_real_worktree_checks_and_fake_delivery(self):
        self.prepare_delivery()
        self.approve()
        result = self.trigger()[0]
        self.assertEqual(result["status"], "adapter-complete", result)
        self.assertEqual((self.home/"receipts").read_text(), "deliver\ndeploy\n")
        self.assertEqual((self.root/"app.txt").read_text(), "bad")
        run = self.call("inspect", 1)
        self.assertEqual((Path(run["run"]["workspace"])/"app.txt").read_text(), "fixed")
        self.assertEqual(len(run["calls"]), 3)
        self.assertEqual(self.call("show")["grants"], [])
