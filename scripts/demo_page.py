"""Class demo: a replay page of one tool-agent run on one paper (read -> answer -> compare with DrugAge -> edit test).

Usage: python scripts/demo_page.py [--run sample_nav] [--paper PMC4449467] [--out demo/PMC4449467.html]
       python scripts/demo_page.py --live    rerun NAV on the paper now (into sample_demo_nav), then build from it
For the live edit test in section 4, serve the page with scripts/demo_server.py instead of opening the file.
--live needs a normal terminal (the CLI cannot log in inside Claude Code's sandbox). The page embeds the paper
text, so it is not committed. Exploratory; nothing here feeds the results.
"""
import csv
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402
import papers_server as P  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")

# Verified against Table 1 and annotation/labels/test_numeric99_final.json (both annotators: fault = gold).
VERDICTS = {
    "PMC4449467": {
        "headline": "The agent was right. DrugAge took the average from the wrong row.",
        "body": ["In Table 1's 2nd experiment, 1 mM gives +5.2% and 2 mM gives +6.1%.",
                 "DrugAge records +6.1% under 1 mM: the 2 mM value. Its maximum (+9.5%) does come from the 1 mM row.",
                 "The agent reported both rows with the right dose, so neither of its 1 mM numbers equals 6.1 "
                 "and the scorer marks it wrong."],
        "annot": "Two annotators labelled this cell independently: both put the fault on DrugAge.",
        "highlight": {"exp": "2nd", "conc": "2", "value": "6.1"},
        "context": "Across all 99 numeric disagreements on the test set: DrugAge's recording explained 42, "
                   "the agent 4.",
    },
}
PROBE_STATS = "Across all edited papers: the original number never came back (0 of 9); the edit did in 15 of 16 completed runs."


def strip_label(line):
    return re.sub(r"^\[[^\]]*\]\s?", "", line)


def tool_steps(stream_path, tools_path):
    times = [json.loads(l) for l in open(tools_path)] if os.path.exists(tools_path) else []
    uses, results, narration, pending = [], {}, {}, []
    for l in open(stream_path):
        d = json.loads(l)
        if d.get("type") == "assistant":
            for c in d["message"]["content"]:
                if c["type"] == "text" and c["text"].strip():
                    pending.append(c["text"].strip())
                elif c["type"] == "tool_use":
                    uses.append(c)
                    narration[c["id"]] = " ".join(pending)
                    pending = []
        elif d.get("type") == "user":
            for c in d["message"]["content"]:
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    cc = c["content"]
                    s = cc if isinstance(cc, str) else "".join(x.get("text", "") for x in cc)
                    try:
                        s = json.loads(s).get("result", s)
                    except (ValueError, AttributeError):
                        pass
                    results[c["tool_use_id"]] = s
    steps = []
    for k, u in enumerate(uses):
        name = u["name"].split("__")[-1]
        args = dict(u["input"])
        if name == "submit_experiments":
            args = {"n_rows": len(args.get("experiments") or [])}
        steps.append({"tool": name, "args": args, "result": results.get(u["id"], ""),
                      "say": narration.get(u["id"], ""), "t": times[k]["t"] if k < len(times) else None})
    return steps, " ".join(pending)


def table_rows(item):
    """Markdown table of an item -> list of cell lists (header first), plus text lines around it."""
    lines = [strip_label(x) for x in item["lines"]]
    rows, before, after = [], [], []
    for x in lines:
        if x.startswith("|"):
            if not re.match(r"^\|[\s\-|:]+\|$", x):
                rows.append([c.strip() for c in x.strip().strip("|").split("|")])
        elif rows:
            after.append(x)
        else:
            before.append(x)
    return rows, before, after


def build(run, pmcid, out, probe_run="sample_probe_nav"):
    text = open(os.path.join(ROOT, "data", "inputs", pmcid + ".md")).read()
    paper = P.Paper(text)
    rec = json.load(open(os.path.join(RUNS, run, pmcid + ".json")))
    base = os.path.join(RUNS, run, pmcid)
    steps, closing = tool_steps(base + ".stream.jsonl", base + ".tools.jsonl")
    for s in steps:
        if s["tool"] == "search":
            s["hits"] = sorted({m.group(1) for m in re.finditer(r"^([stfx]\d\d) \[", s["result"], re.M)})
    gold = [g for g in csv.DictReader(open(os.path.join(ROOT, "data", "sample150.csv"))) if g["pmcid"] == pmcid]
    scored = E.evaluate(gold, os.path.join(RUNS, run))
    items = [{"id": it["id"], "kind": it["kind"], "label": it["label"],
              "lines": [strip_label(x) for x in it["lines"]], "chars": len(it["text"])} for it in paper.items]
    tables = {}
    for it in paper.items:
        if it["kind"] == "table":
            rows, before, after = table_rows(it)
            tables[it["id"]] = {"rows": rows, "before": before, "after": after}
    probe = None
    pp = os.path.join(RUNS, probe_run, pmcid + ".json")
    prow = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "sample150_probe.csv"))) if r["pmcid"] == pmcid]
    if prow and os.path.exists(pp):
        pr = prow[0]
        pexps = json.load(open(pp))["experiments"]
        hit = [e for e in pexps if pr["probe_value"] in (e.get("mean_lifespan_change_percent") or "")]
        orig = [e for e in rec["experiments"] if (e.get("mean_lifespan_change_percent") or "") == pr["gold"]]
        probe = {"before": [c.strip() for c in pr["line_before"].strip().strip("|").split("|")],
                 "after": [c.strip() for c in pr["line_after"].strip().strip("|").split("|")],
                 "gold": pr["gold"], "value": pr["probe_value"], "label": pr["label"],
                 "orig_row": orig[0] if orig else None, "probe_row": hit[0] if hit else None,
                 "probe_seconds": json.load(open(pp)).get("seconds"), "stats": PROBE_STATS}
    title = paper.by_id.get("s03", {}).get("text", "")
    data = {
        "pmcid": pmcid, "title": strip_label(title.split("\n")[0]) if title else pmcid, "run": run,
        "live": run.startswith("sample_demo"), "when": time.strftime("%Y-%m-%d %H:%M", time.localtime(
            os.path.getmtime(base + ".json"))), "seconds": rec.get("seconds"), "cost": rec.get("cost_usd"),
        "items": items, "tables": tables, "steps": steps, "closing": closing,
        "rows": rec.get("experiments") or [], "verification": rec.get("verification") or {},
        "submits": (rec.get("agent") or {}).get("submit_attempts"),
        "gold": gold[0] if gold else None,
        "scores": {f: {"status": scored[0][f].get("status"), "primary": scored[0][f].get("primary"),
                       "scored": scored[0][f].get("scored")} for f in E.FIELDS} if gold else {},
        "verdict": VERDICTS.get(pmcid), "probe": probe,
    }
    page = open(os.path.join(ROOT, "scripts", "demo_template.html")).read()
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    page = page.replace("__DATA__", blob).replace("__TITLE__", html.escape("CurateAI demo · " + pmcid))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w").write(page)
    print("wrote", out, "(%d steps, run %s)" % (len(steps), run))


def live(pmcid):
    d = os.path.join(RUNS, "sample_demo_nav")
    old = os.path.join(d, "_old", time.strftime("%m%d-%H%M%S"))
    for ext in (".json", ".stream.jsonl", ".tools.jsonl"):
        p = os.path.join(d, pmcid + ext)
        if os.path.exists(p):
            os.makedirs(old, exist_ok=True)
            shutil.move(p, os.path.join(old, pmcid + ext))
    env = dict(os.environ, CURATEAI_MODEL="claude-sonnet-5")
    subprocess.run([os.path.join(ROOT, ".venv", "bin", "python"), os.path.join(ROOT, "scripts", "run_tool_agent.py"),
                    "nav", "sample_demo", pmcid], cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, v: a[a.index(k) + 1] if k in a else v
    pmcid = opt("--paper", "PMC4449467")
    run = opt("--run", "sample_nav")
    if "--live" in a:
        live(pmcid)
        run = "sample_demo_nav"
    build(run, pmcid, opt("--out", os.path.join(ROOT, "demo", pmcid + ".html")))
