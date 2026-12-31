"""Serve a local team room with optional owner settings. Press Ctrl+C to stop."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sqlite3
import sys

sys.dont_write_bytecode = True
import team
import engineering
import policy


def snapshot(root):
    def read(events, room):
        mode = team.visibility(events)
        feed = team.visible_messages([e for e in events if e["action"] in ("send", "reply")], mode)
        # Expose only display fields. Exclude workspace paths, retry keys and hidden messages.
        fields = ("id", "time", "kind", "story", "channel", "actor", "to", "text", "thread", "parent")
        messages = [{key: e[key] for key in fields if key in e} for e in feed]
        fields = ("task", "story", "state", "owner", "text", "evidence", "acceptance",
                  "provider", "waiting_for", "updated", "ready", "reason", "legacy_hold")
        tasks = [{key: task[key] for key in fields if key in task}
                 for task in team.board(events).values()]
        # Shared knowledge only. Role notes and retry keys stay out of the browser.
        fields = ("id", "name", "kind", "text", "why", "alternative", "dissent", "story",
                  "source", "revisit", "review_on", "status", "flags", "updated", "time", "actor")
        knowledge = [{key: record[key] for key in fields}
                     for record in team.knowledge.recall(events) if record["scope"] == "team"]
        return dict(project=root.name, latest=len(events), visibility=mode, messages=messages,
                    tasks=tasks, knowledge=knowledge, coordinator=team.runner_status(root, events))

    return team.with_room(root, True, read)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Keep the private URL out of logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def respond(self, status, content, mime="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self'; "
                         "script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.headers.get("Host") != self.server.authority:
            return self.respond(403, b"Unknown host")
        if self.path == self.server.prefix:
            return self.respond(200, self.server.page, "text/html")
        if self.path == self.server.prefix + "engineering":
            try:
                data = engineering.report(self.server.root)
                data["editable"] = self.server.settings
                return self.respond(200, json.dumps(data).encode(), "application/json")
            except (OSError, ValueError, sqlite3.Error, KeyError, TypeError):
                return self.respond(503, b"Check .scrum/config.yaml and engineering history")
        if self.path != self.server.prefix + "room":
            return self.respond(404, b"Unknown page")
        try:
            data = json.dumps(snapshot(self.server.root)).encode()
        except (ValueError, OSError, KeyError, TypeError):
            return self.respond(503, b"Unable to read a consistent room history")
        self.respond(200, data, "application/json")


    def do_POST(self):
        if (not getattr(self.server, "settings", False)
                or self.headers.get("Host") != self.server.authority
                or self.headers.get("Origin") != "http://" + self.server.authority
                or self.headers.get("Content-Type") != "application/json"
                or self.headers.get("X-Team-Settings") != "1"
                or self.path != self.server.prefix + "engineering"
                or "Transfer-Encoding" in self.headers):
            return self.respond(403, b"Settings access denied")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            team.require(0 < size <= 65536, "Invalid settings size")
            body = json.loads(self.rfile.read(size), object_pairs_hook=policy.unique)
            config = policy.validate(body["config"])
            root = self.server.root
            team.require(policy.load(root)[1] == body["revision"], "Settings changed. Reload before saving.")
            if body["action"] == "preview":
                data = dict(config=config, schedule=policy.schedule(config, engineering.utc()))
            else:
                team.require(body["action"] == "save", "Invalid settings operation")
                data = dict(revision=policy.save(root, config, body["revision"]))
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error) as error:
            message = str(error) if isinstance(error, ValueError) else "Cannot update settings"
            return self.respond(409, message.encode())
        self.respond(200, json.dumps(data).encode(), "application/json")


def serve(root, port, settings=False):
    page = Path(__file__).with_suffix(".html").read_bytes()
    snapshot(root)  # Fail before listening if state is missing or inconsistent.
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.root = root
        server.settings = settings
        server.page = page
        server.authority = f"127.0.0.1:{server.server_port}"
        server.prefix = f"/{secrets.token_urlsafe(24)}/"
        print(f"http://{server.authority}{server.prefix}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0, help="loopback port, default is automatic")
    parser.add_argument("--settings", action="store_true", help="allow the private dashboard to edit scheduling policy")
    args = parser.parse_args()
    try:
        serve(args.project.resolve(strict=True), args.port, args.settings)
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, KeyError, TypeError, OverflowError) as error:
        sys.exit(f"Dashboard: {error}")
