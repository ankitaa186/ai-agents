"""Exercise the installed, read-only dashboard without binding a network port."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import dashboard
import team
sys.path.pop(0)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.state = self.root / ".scrum"
        self.state.mkdir()
        self.server = SimpleNamespace(root=self.root, authority="127.0.0.1:12345",
                                      prefix="/private/", page=b"page")

    def event(self, actor, *parts):
        return team.execute(team.command_line(["--project", str(self.root), "--as", actor, *parts]))

    def get(self, path="/private/room", host="127.0.0.1:12345"):
        handler = dashboard.Handler.__new__(dashboard.Handler)
        handler.server = self.server
        handler.path = path
        handler.headers = {"Host": host}
        handler.request_version = "HTTP/1.1"
        handler.requestline = "GET " + path + " HTTP/1.1"
        handler.wfile = BytesIO()
        handler.do_GET()
        return handler.wfile.getvalue().split(b"\r\n\r\n", 1)

    def test_read_only_views_and_visibility(self):
        self.assertEqual(json.loads(self.get()[1])["tasks"], [])
        self.assertFalse((self.state / "room").exists())
        self.event("dave", "send", "aria", "unpublished note", "--key", "internal")
        self.event("aria", "send", "team", "Keep the public API", "--kind", "decision")
        self.event("john", "assign", "case-1", "tess", "Check input", "--story", "1.2")
        self.event("tess", "claim", "case-1")
        self.assertEqual(len(json.loads(self.get()[1])["messages"]), 2)
        self.event("john", "visibility", "quiet")
        before = {p: p.read_bytes() for p in self.state.rglob("*.json")}
        headers, body = self.get()
        self.assertIn(b"no-store", headers)
        self.assertIn(b"application/json", headers)
        data = json.loads(body)
        self.assertEqual(data["visibility"], "quiet")
        self.assertEqual(data["tasks"][0]["state"], "active")
        self.assertEqual([m["actor"] for m in data["messages"]], ["aria"])
        for value in (b"unpublished note", b"internal", str(self.root).encode()):
            self.assertNotIn(value, body)
        self.assertEqual(before, {p: p.read_bytes() for p in self.state.rglob("*.json")})

    def test_dashboard_includes_only_shared_heads_and_task_holds(self):
        self.event("john", "assign", "check", "tess", "Verify", "--story", "1.1")
        self.event("john", "await-owner", "check", "Choose scope", "--at", "1")
        args = ["--kind", "lesson", "--source", "event:1", "--why", "Check", "--revisit", "Release"]
        self.event("tess", "remember", "own", "role-only", *args)
        self.event("john", "remember", "shared", "obsolete", *args)
        self.event("john", "remember", "shared", "confirmed", *args, "--replaces", "4", "--key", "retry-only")
        self.event("aria", "flag", "shared", "contrary evidence", "--source", "test", "--at", "5")
        body = self.get()[1]
        for value in (b"role-only", b"obsolete", b"retry-only"):
            self.assertNotIn(value, body)
        view = json.loads(body)
        self.assertEqual(view["tasks"][0]["state"], "awaiting-owner")
        self.assertEqual(view["tasks"][0]["reason"], "Choose scope")
        self.assertFalse(view["tasks"][0]["ready"])
        record, = view["knowledge"]
        self.assertEqual(record["status"], "review-needed")
        self.assertEqual(record["flags"][0]["actor"], "aria")

    def test_private_routes_and_broken_log(self):
        self.assertEqual(self.get("/private/")[1], b"page")
        for path in ["/", "/room", "/private/../status.md", "/private/room/"]:
            self.assertIn(b"404", self.get(path)[0])
        self.assertIn(b"403", self.get(host="other.example")[0])
        self.event("john", "send", "team", "question")
        (self.state / "room/0000000001.json").write_text("broken")
        headers, body = self.get()
        self.assertIn(b"503", headers)
        self.assertNotIn(str(self.root).encode(), body)

    def test_distributed_tools_survive_single_target_uninstall(self):
        command = ["bash", str(ROOT / "install.sh"), "--project", str(self.root),
                   "--prefix", str(self.root / "profile")]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        paths = [self.root / ".agents", self.root / ".claude", ROOT / "generated/chatgpt/ai-scrum-team"]
        for base in paths:
            scripts = base / "skills/john/scripts"
            self.assertTrue((scripts.parent / "references/coordinator.md").is_file())
            for name in ["dashboard.html", "dashboard.py", "dispatch.py", "team.py", "knowledge.py", "coordinator.py", "plan.py"]:
                self.assertTrue((scripts / name).is_file())
            for entrypoint in ["dashboard.py", "dispatch.py", "coordinator.py"]:
                subprocess.run([sys.executable, str(scripts / entrypoint), "--help"],
                               check=True, stdout=subprocess.DEVNULL)
        subprocess.run(command + ["--target", "claude", "--uninstall", "--yes"],
                       check=True, stdout=subprocess.DEVNULL)
        self.assertFalse((paths[1] / "skills/john/scripts/dashboard.html").exists())
        self.assertTrue((paths[0] / "skills/john/scripts/dashboard.html").exists())
