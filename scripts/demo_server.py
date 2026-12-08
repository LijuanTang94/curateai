"""Local server for the class demo: serves the demo page and runs NAV live on a copy of the paper edited in the page.

Usage: .venv/bin/python scripts/demo_server.py [--paper PMC4449467] [--port 8770]   then open http://127.0.0.1:8770
Run it from a normal terminal (the agent cannot log in inside Claude Code's sandbox). Each live run costs about
$0.09; its record goes to runs/claude-sonnet-5/sample_demo_nav/ (earlier ones are moved to _old/, not deleted).
"""
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
import demo_page  # noqa: E402
import papers_server as P  # noqa: E402

ROOT = demo_page.ROOT
OUT_DIR = os.path.join(demo_page.RUNS, "sample_demo_nav")
EDIT_DIR = os.path.join(ROOT, "demo", "edited")
STATE = {"state": "idle"}
LOCK = threading.Lock()


def table_lines(text):
    paper = P.Paper(text)
    t = next(it for it in paper.items if it["kind"] == "table")
    raw = [demo_page.strip_label(x) for x in t["lines"]]
    return [x for x in raw if x.startswith("|") and not re.match(r"^\|[\s\-|:]+\|$", x)]


def edited_text(pmcid, row, col, value):
    """The paper with one table cell replaced; only that cell's text changes."""
    text = open(os.path.join(ROOT, "data", "inputs", pmcid + ".md")).read()
    line = table_lines(text)[row]
    seg = line.split("|")
    old = seg[col + 1].strip()
    seg[col + 1] = " %s " % value
    new = "|".join(seg)
    if text.count(line) != 1:
        raise ValueError("table row is not unique in the paper")
    return text.replace(line, new), old, line, new


def archive(pmcid):
    old = os.path.join(OUT_DIR, "_old", time.strftime("%m%d-%H%M%S"))
    for ext in (".json", ".stream.jsonl", ".tools.jsonl"):
        p = os.path.join(OUT_DIR, pmcid + ext)
        if os.path.exists(p):
            os.makedirs(old, exist_ok=True)
            shutil.move(p, os.path.join(old, pmcid + ext))


def start_run(pmcid, edit):
    archive(pmcid)
    env = dict(os.environ, CURATEAI_MODEL="claude-sonnet-5")
    info = {}
    if edit:
        text, old, before, after = edited_text(pmcid, int(edit["row"]), int(edit["col"]), edit["value"])
        os.makedirs(EDIT_DIR, exist_ok=True)
        path = os.path.join(EDIT_DIR, pmcid + ".md")
        open(path, "w").write(text)
        env["CURATEAI_DEMO_TEXT"] = path
        info = {"row": int(edit["row"]), "col": int(edit["col"]), "old": old, "value": edit["value"],
                "before": before, "after": after}
    os.makedirs(EDIT_DIR, exist_ok=True)
    log = open(os.path.join(EDIT_DIR, "demo_run.log"), "w")
    proc = subprocess.Popen([os.path.join(ROOT, ".venv", "bin", "python"), os.path.join(ROOT, "scripts", "run_tool_agent.py"),
                             "nav", "sample_demo", pmcid], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    STATE.clear()
    STATE.update({"state": "running", "t0": time.time(), "proc": proc, "edit": info, "pmcid": pmcid})


def status():
    s = {k: v for k, v in STATE.items() if k != "proc"}
    if STATE.get("state") not in ("running", "done", "error"):
        return s
    base = os.path.join(OUT_DIR, STATE["pmcid"])
    steps = []
    if os.path.exists(base + ".tools.jsonl"):
        for l in open(base + ".tools.jsonl"):
            try:
                steps.append(json.loads(l))
            except ValueError:
                pass
    s["steps"] = steps
    s["elapsed"] = round(time.time() - STATE["t0"], 1)
    proc = STATE.get("proc")
    if proc and proc.poll() is not None and STATE["state"] == "running":
        STATE["state"] = "done" if os.path.exists(base + ".json") else "error"
        STATE["elapsed_final"] = s["elapsed"]
    s["state"] = STATE["state"]
    if "elapsed_final" in STATE:
        s["elapsed"] = STATE["elapsed_final"]
    if s["state"] == "done":
        rec = json.load(open(base + ".json"))
        s["result"] = {"experiments": rec.get("experiments") or [], "submitted": rec.get("submitted"),
                       "seconds": rec.get("seconds"), "cost": rec.get("cost_usd"), "error": rec.get("error")}
    return s


class Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            demo_page.build(self.server.run, self.server.pmcid, self.server.page)
            self._send(200, open(self.server.page, "rb").read(), "text/html; charset=utf-8")
        elif self.path == "/api/status":
            with LOCK:
                self._send(200, status())
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/run":
            return self._send(404, {"error": "not found"})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        with LOCK:
            if STATE.get("state") == "running" and STATE["proc"].poll() is None:
                return self._send(409, {"error": "a run is already going"})
            try:
                start_run(self.server.pmcid, body.get("edit"))
            except (ValueError, IndexError, KeyError) as e:
                return self._send(400, {"error": str(e)})
            self._send(200, status())

    def log_message(self, *a):
        pass


def main():
    a = sys.argv[1:]
    opt = lambda k, v: a[a.index(k) + 1] if k in a else v
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(opt("--port", "8770"))), Handler)
    srv.pmcid, srv.run = opt("--paper", "PMC4449467"), opt("--run", "sample_nav")
    srv.page = os.path.join(ROOT, "demo", srv.pmcid + ".html")
    print("demo on http://127.0.0.1:%d  (Ctrl-C to stop)" % srv.server_address[1])
    srv.serve_forever()


if __name__ == "__main__":
    main()
