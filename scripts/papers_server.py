"""MCP server for the tool agent (AGENT_DESIGN.md section 4): one paper per process, read-only.

Environment (set by run_tool_agent.py):
  CURATEAI_PMCID       paper to serve (for *_wrongpaper this is the paper actually fed)
  CURATEAI_MODE        "nav" (navigation tools + python + submit) or "ft" (python + submit; full text is in the prompt)
  CURATEAI_TEXT        optional path of an edited paper (sensitivity probe)
  CURATEAI_MASKED      "1" to replace every number with [NUM] (memorisation control; no evidence check then)
  CURATEAI_OUT         where submit_experiments writes the accepted submission (JSON)
  CURATEAI_LOG         JSONL log, one line per tool call
  CURATEAI_STEP_LIMIT  tool calls allowed before only submit works (default 40; submit is not counted)
"""
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(__file__))
import annotate as A  # noqa: E402
import run_agent as R  # noqa: E402
import strata as S  # noqa: E402

PAGE = 8000
MAX_HITS = 20
PY_TIMEOUT = 10
PY_OUT = 2000
FIELDS = R.FIELDS_V3 + ["uncertainty"]
KIND_PREFIX = {"main": "s", "table": "t", "caption": "f", "supplementary": "x"}


class Paper:
    """The paper as a folder of parts: consecutive lines that share a source label form one part."""

    def __init__(self, text):
        self.text = text
        self.items = []
        counts = {}
        for label, line in A._labelled_lines(text):
            if self.items and self.items[-1]["label"] == label:
                self.items[-1]["lines"].append(line)
                continue
            k = S.kind(label) if label else "main"
            counts[k] = counts.get(k, 0) + 1
            self.items.append({"id": "%s%02d" % (KIND_PREFIX[k], counts[k]), "kind": k, "label": label or "Untitled",
                               "lines": [line]})
        for it in self.items:
            it["text"] = "\n".join(it["lines"])
        self.by_id = {it["id"]: it for it in self.items}

    def list_contents(self):
        rows = ["id   kind           chars  label"]
        rows += ["%-4s %-13s %6d  %s" % (it["id"], it["kind"], len(it["text"]), it["label"]) for it in self.items]
        return "\n".join(rows)

    def open_item(self, item_id, start=0):
        it = self.by_id.get(item_id)
        if it is None:
            return "unknown id %r; call list_contents()" % item_id
        start = max(0, int(start))
        chunk = it["text"][start:start + PAGE]
        end = start + len(chunk)
        out = "[%s] chars %d-%d of %d\n%s" % (it["label"], start, end, len(it["text"]), chunk)
        if end < len(it["text"]):
            out += '\n(more: call open_item("%s", start=%d))' % (item_id, end)
        return out

    def search(self, query):
        q = query.strip().lower()
        if not q:
            return "empty query"
        hits = []
        for it in self.items:
            for line in it["lines"]:
                i = line.lower().find(q)
                if i >= 0:
                    snip = " ".join(line[max(0, i - 200):i + len(q) + 200].split())
                    hits.append("%s [%s]: %s" % (it["id"], it["label"], snip))
        if not hits:
            return "no matches for %r" % query
        more = "" if len(hits) <= MAX_HITS else "\n(%d matches in total; showing the first %d)" % (len(hits), MAX_HITS)
        return "\n".join(hits[:MAX_HITS]) + more


def run_python(code):
    with tempfile.TemporaryDirectory() as d:
        try:
            p = subprocess.run([sys.executable, "-I", "-c", code], cwd=d, capture_output=True, text=True,
                               timeout=PY_TIMEOUT, env={"PATH": "/usr/bin:/bin"})
            out = (p.stdout + (("\n[stderr]\n" + p.stderr) if p.stderr.strip() else "")).strip()
        except subprocess.TimeoutExpired:
            out = "timed out after %d s" % PY_TIMEOUT
    return out[:PY_OUT] or "(no output; use print())"


class Session:
    """Counts steps, logs every call, and checks and stores the submission."""

    def __init__(self, paper, masked=False, out_path=None, log_path=None, step_limit=40):
        self.paper, self.masked = paper, masked
        self.out_path, self.log_path, self.step_limit = out_path, log_path, step_limit
        self.steps, self.attempts, self.submitted, self.t0 = 0, 0, False, time.time()

    def log(self, tool, args, result, ms, limited=False):
        if not self.log_path:
            return
        rec = {"i": self.steps, "t": round(time.time() - self.t0, 2), "ms": ms, "tool": tool, "args": args,
               "result_chars": len(result), "limited": limited,
               "result" if tool == "python" else "result_head": result if tool == "python" else result[:300]}
        with open(self.log_path, "a") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("Step %d: %s %s (%d chars, %d ms)" % (self.steps, tool, json.dumps(args, ensure_ascii=False)[:80],
                                                    len(result), ms), file=sys.stderr, flush=True)

    def call(self, tool, args, fn):
        t = time.time()
        if self.submitted:
            res, limited = "already submitted", False
        elif self.steps >= self.step_limit:
            res, limited = "step limit reached: call submit_experiments now", True
        else:
            self.steps += 1
            res, limited = fn(), False
        self.log(tool, args, res, int(1000 * (time.time() - t)), limited)
        return res

    def submit(self, experiments):
        t = time.time()
        res = self._submit(experiments)
        self.log("submit_experiments", {"n_rows": len(experiments) if isinstance(experiments, list) else None},
                 res, int(1000 * (time.time() - t)))
        return res

    def _submit(self, experiments):
        if self.submitted:
            return "already submitted"
        if not isinstance(experiments, list):
            return "experiments must be a list of objects"
        bad = []
        for i, e in enumerate(experiments):
            if not isinstance(e, dict):
                bad.append("row %d is not an object" % i)
                continue
            missing = [f for f in FIELDS if f not in e]
            extra = [f for f in e if f not in FIELDS]
            if missing or extra:
                bad.append("row %d: missing %s, unexpected %s" % (i, missing, extra))
        if bad:
            return "not accepted (format):\n" + "\n".join(bad[:20]) + "\nFix the format and submit again."
        rows = [{f: str(e[f]) for f in FIELDS} for e in experiments]
        self.attempts += 1
        problems = [] if self.masked else [(i, R.check_row(r, self.paper.text)) for i, r in enumerate(rows)]
        problems = [(i, p) for i, p in problems if p]
        if problems and self.attempts == 1:
            msg = ["Some numbers could not be matched to their quoted evidence. Re-read the paper, fix these rows "
                   "(copy the evidence verbatim; write \"not reported\" if the paper does not state the value) and "
                   "submit the whole list again:"]
            msg += ["row %d (%s, %s): %s" % (i, rows[i]["compound"], rows[i]["dosage"], "; ".join(p))
                    for i, p in problems]
            self._pending = problems
            return "\n".join(msg)
        for i, p in problems:  # second attempt: keep the rows, mark what still fails, as v3 does
            rows[i]["_failed_check"] = p
        self.submitted = True
        if self.out_path:
            json.dump({"experiments": rows, "submit_attempts": self.attempts,
                       "verification": None if self.masked else {"rows_checked": len(rows),
                                                                 "rows_still_failing": len(problems)}},
                      open(self.out_path, "w"), indent=1, ensure_ascii=False)
        return "submitted"


def build_server():
    from mcp.server.fastmcp import FastMCP
    pmcid = os.environ["CURATEAI_PMCID"]
    mode = os.environ.get("CURATEAI_MODE", "nav")
    path = os.environ.get("CURATEAI_TEXT")
    text = open(path).read() if path else R.paper_text(pmcid)
    masked = os.environ.get("CURATEAI_MASKED") == "1"
    if masked:
        text = R.mask_numbers(text)
    session = Session(Paper(text), masked, os.environ.get("CURATEAI_OUT"), os.environ.get("CURATEAI_LOG"),
                      int(os.environ.get("CURATEAI_STEP_LIMIT", "40")))
    mcp = FastMCP("papers")
    p = session.paper

    if mode == "nav":
        @mcp.tool()
        def list_contents() -> str:
            """List every part of this paper: sections, tables, figure captions and supplementary files, with an id, a type, a length and its source label."""
            return session.call("list_contents", {}, p.list_contents)

        @mcp.tool()
        def open_item(item_id: str, start: int = 0) -> str:
            """Open one part of the paper by its id. Long parts come back in pages of 8,000 characters; call again with the given start to read the next page."""
            return session.call("open_item", {"item_id": item_id, "start": start}, lambda: p.open_item(item_id, start))

        @mcp.tool()
        def search(query: str) -> str:
            """Search the whole paper, including tables and supplementary files, for a word, phrase or number (case-insensitive). Returns up to 20 matching lines with their item id."""
            return session.call("search", {"query": query}, lambda: p.search(query))

    @mcp.tool()
    def python(code: str) -> str:
        """Run a short Python snippet for arithmetic and print the result. Each call is a fresh process: nothing is kept between calls, so define every value you use in the same snippet. No file or network access; 10-second limit."""
        return session.call("python", {"code": code}, lambda: run_python(code))

    @mcp.tool()
    def submit_experiments(experiments: list[dict]) -> str:
        """Submit the final list of lifespan experiments. Each entry must have exactly these fields: compound, species, strain, dosage, sex, condition, mean_lifespan_change_percent, median_lifespan_change_percent, average_lifespan_evidence, maximum_lifespan_change_percent, maximum_lifespan_evidence, uncertainty. The submission is checked; if some numbers cannot be matched to their quoted evidence, you get one chance to fix those rows and submit again."""
        return session.submit(experiments)

    return mcp


if __name__ == "__main__":
    build_server().run()
