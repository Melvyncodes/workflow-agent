"""Handoff Desk: a single-user, loopback-only support queue."""
import argparse
import html
import re
import secrets
import sqlite3
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

RULES = {
    "billing": ({"invoice", "payment", "refund", "charge"}, "Review the billing record"),
    "service": ({"offline", "outage", "error", "printer", "broken"}, "Triage the service incident"),
    "general": (set(), "Review and categorize the request"),
}
STYLE = """
:root{color-scheme:light;font:16px/1.55 system-ui;background:#eef3f4;color:#193237}
body{margin:0} main{max-width:62rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1{font-size:clamp(2rem,6vw,3.6rem);line-height:1;margin:.4rem 0 1rem}
h2{line-height:1.2} header{border-bottom:2px solid #90a9ad;margin-bottom:1.5rem}
form{margin:1rem 0} label{display:block;font-weight:650;margin:.3rem 0}
textarea{box-sizing:border-box;width:100%;min-height:5rem;resize:vertical}
textarea,select,button{font:inherit;border:1px solid #53777a;border-radius:.4rem;padding:.45rem .6rem}
button{background:#193f41;color:white;margin:.4rem .4rem .1rem 0;cursor:pointer}
:focus-visible{outline:3px solid #98600c;outline-offset:2px}
section,article{padding:1rem;background:#fff;border:1px solid #a1b5b6;border-radius:.7rem;margin:.6rem 0}
small{color:#36565a} .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(15rem,100%),1fr));gap:1rem}
article{overflow-wrap:anywhere} .notice{border-left:.35em solid #98600c;padding-left:.7rem}
"""

def database(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript("""
      CREATE TABLE IF NOT EXISTS cases (
        id TEXT PRIMARY KEY, request TEXT NOT NULL, proposed TEXT NOT NULL,
        state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','queued','rejected','done'))
      );
      CREATE TABLE IF NOT EXISTS tasks (
        case_id TEXT PRIMARY KEY REFERENCES cases(id), lane TEXT NOT NULL,
        action TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS events (
        seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), detail TEXT NOT NULL
      );
    """)
    return conn

def suggestion(request):
    words = set(re.findall(r"[a-z]+", request.lower()))
    return next((lane for lane, (terms, _) in RULES.items() if terms & words), "general")

def submit(db, request):
    request = request.strip()
    if not request or len(request) > 500:
        raise ValueError("Use 1–500 characters for the request.")
    key, lane = str(uuid.uuid4()), suggestion(request)
    with db:
        db.execute("INSERT INTO cases(id,request,proposed) VALUES(?,?,?)", (key, request, lane))
        event(db, key, "Suggested " + lane + "; waiting for review.")
    return key

def event(db, key, detail):
    db.execute("INSERT INTO events(case_id,detail) VALUES(?,?)", (key, detail))

def act(db, key, verb, lane=""):
    if verb not in {"approve", "reject", "complete"} or (verb == "approve" and lane not in RULES):
        raise ValueError("Invalid action or queue.")
    before = "queued" if verb == "complete" else "pending"
    after = {"approve": "queued", "reject": "rejected", "complete": "done"}[verb]
    with db:
        changed = db.execute("UPDATE cases SET state=? WHERE id=? AND state=?", (after, key, before))
        if changed.rowcount != 1:
            return False
        if verb == "approve":
            db.execute("INSERT INTO tasks VALUES(?,?,?)", (key, lane, RULES[lane][1]))
        detail = {"approve": f"Approved and assigned to {lane}.", "reject": "Rejected without dispatch.",
                  "complete": "Marked the queued task done."}[verb]
        event(db, key, detail)
    return True

def page(db, token, notice=""):
    escape = html.escape
    hidden = f'<input type="hidden" name="token" value="{escape(token)}">'
    grouped = {s: [] for s in ("pending", "queued", "rejected", "done")}
    for row in db.execute("""
        SELECT c.*, t.lane, t.action FROM cases c LEFT JOIN tasks t ON t.case_id=c.id
        ORDER BY c.rowid DESC
    """):
        key, state = row["id"], row["state"]
        field = hidden + f'<input type="hidden" name="case_id" value="{escape(key)}">'
        action = ""
        if state == "pending":
            options = "".join(f'<option{" selected" if lane == row["proposed"] else ""}>{lane}</option>'
                              for lane in RULES)
            action = (f'<form action="/decision" method="post">{field}'
                      f'<label for="q{key}">Queue to approve</label><select id="q{key}" name="lane">{options}</select>'
                      '<br><button name="verb" value="approve">Approve and queue</button>'
                      '<button name="verb" value="reject">Reject</button></form>')
        if state == "queued":
            action = (f'<form action="/decision" method="post">{field}'
                      '<button name="verb" value="complete">Mark done</button></form>')
        outcome = (f'<p>{escape(row["lane"])} · {escape(row["action"])}</p>' if row["lane"] else
                   f'<p>Suggested queue: {escape(row["proposed"])}</p>')
        history = "".join(f"<li>{escape(entry['detail'])}</li>" for entry in db.execute(
            "SELECT detail FROM events WHERE case_id=? ORDER BY seq", (key,)))
        grouped[state].append(f'<article><h3>{escape(row["request"])}</h3>{outcome}{action}'
                              f'<details><summary>Decision history</summary><ol>{history}</ol></details></article>')
    headings = {"pending": "Awaiting review", "queued": "Assigned", "rejected": "Rejected", "done": "Done"}
    columns = "".join(f'<section><h2>{title} · {len(grouped[state])}</h2>'
                      f'{"".join(grouped[state]) or "<p>No cases.</p>"}</section>'
                      for state, title in headings.items())
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>Handoff Desk · Local workspace</title>'
            f'<style>{STYLE}</style><main><header><small>LOCAL SUPPORT WORKSPACE</small><h1>Handoff Desk</h1>'
            f'<p>Suggest a queue, approve the handoff and work the assigned task. Nothing is emailed.</p></header>'
            f'<p class="notice" role="status">{escape(notice)}</p><section><h2>New case</h2>'
            f'<form action="/cases" method="post">{hidden}<label for="request">Request</label>'
            f'<textarea id="request" name="request" maxlength="500" required placeholder="Printer offline"></textarea>'
            f'<button>Suggest queue</button></form></section><div class="grid">{columns}</div></main></html>')

class Server(HTTPServer):
    def __init__(self, db, port):
        self.db, self.token = db, secrets.token_urlsafe(24)
        super().__init__(("127.0.0.1", port), Handler)

class Handler(BaseHTTPRequestHandler):
    def host_ok(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def show(self, status=200, notice=""):
        data = page(self.server.db, self.server.token, notice).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.host_ok():
            return self.send_error(403)
        if self.path != "/":
            return self.send_error(404)
        self.show()

    def do_POST(self):
        if not self.host_ok():
            return self.send_error(403)
        if self.path not in {"/cases", "/decision"}:
            return self.send_error(404)
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 8192:
                return self.send_error(413)
            fields = parse_qs(self.rfile.read(size).decode(), max_num_fields=6)
            val = lambda key: fields.get(key, [""])[0]
            if not secrets.compare_digest(val("token").encode(), self.server.token.encode()):
                return self.send_error(403)
            if self.path == "/cases":
                submit(self.server.db, val("request"))
            elif not act(self.server.db, val("case_id"), val("verb"), val("lane")):
                return self.show(409, "Case has changed or was already handled.")
        except ValueError as err:
            return self.show(400, str(err))
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="handoffs.sqlite3")
    parser.add_argument("--port", type=int, default=8000)
    opts = parser.parse_args()
    with database(opts.db) as db, Server(db, opts.port) as server:
        print(f"Open http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()
