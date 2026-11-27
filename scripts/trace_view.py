"""Read a tool-agent run back step by step, for labelling the failure `stage` (AGENT_DESIGN.md section 7).

Usage:
  python scripts/trace_view.py show <run dir> <PMCID>          every tool call in order, with the agent's short notes
  python scripts/trace_view.py seen <run dir> <PMCID> <text>   where <text> is in the paper and whether the agent opened
                                                              or searched that place
The model's thinking is not in the trace (the CLI keeps only a signature), and tools.jsonl keeps only the first 300
characters of each result, so `seen` rebuilds the pages from the paper instead of reading them from the log.
Judge the stage from the tool calls; the agent's own notes are only a hint.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import papers_server as P  # noqa: E402
import run_agent as R  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def load(run_dir, pmcid):
    base = os.path.join(run_dir, pmcid)
    rec = json.load(open(base + ".json"))
    calls = [json.loads(l) for l in open(base + ".tools.jsonl")] if os.path.exists(base + ".tools.jsonl") else []
    events = [json.loads(l) for l in open(base + ".stream.jsonl") if l.strip()] if os.path.exists(base + ".stream.jsonl") else []
    return rec, calls, events


def paper_for(rec):
    """The text the agent was actually served: edited for _probe, masked for _masked, the other paper for _wrongpaper."""
    fed, suf = rec.get("fed_pmcid") or rec["pmcid"], rec.get("split_suffix", "")
    text = open(os.path.join(ROOT, "data", "inputs_probe", fed + ".md")).read() if suf == "_probe" else R.paper_text(fed)
    return P.Paper(R.mask_numbers(text) if suf == "_masked" else text)


def steps(calls, events):
    """Tool calls in order, each paired with its log line, with the agent's text notes in between."""
    out, i = [], 0
    for e in events:
        if e.get("type") != "assistant":
            continue
        for b in e["message"]["content"]:
            if b["type"] == "text" and b["text"].strip():
                out.append(("note", b["text"].strip()))
            elif b["type"] == "tool_use":
                name = b["name"].split("__")[-1]
                log = calls[i] if i < len(calls) and calls[i]["tool"] == name else None
                i += log is not None
                out.append(("call", name, b["input"], log))
    return out


def show(run_dir, pmcid):
    rec, calls, events = load(run_dir, pmcid)
    print("%s [%s%s] rows %d, tool calls %d, %s s" % (pmcid, rec.get("condition") or "single call",
                                                     rec.get("split_suffix", ""), len(rec.get("experiments", [])),
                                                     len(calls), rec.get("seconds")))
    if not events:
        print("(no trace: single-call run, only the final output exists)")
        return
    for s in steps(calls, events):
        if s[0] == "note":
            print("  note: " + " ".join(s[1].split())[:300])
            continue
        _, name, args, log = s
        if name == "submit_experiments":
            arg = "%d rows" % len(args.get("experiments", []))
        elif name == "python":
            arg = " ".join(args.get("code", "").split())[:120]
        else:
            arg = json.dumps(args, ensure_ascii=False)
        extra = "" if log is None else " -> %d chars%s" % (log["result_chars"], "  LIMIT" if log["limited"] else "")
        if log and name in ("python", "submit_experiments"):
            extra += "  | " + " ".join(log.get("result", log.get("result_head", "")).split())[:160]
        print("  %-14s %s%s" % (name, arg, extra))


def seen(run_dir, pmcid, needle):
    """Each place `needle` occurs, and whether an opened page covered it or a search query would have hit that line."""
    rec, calls, _ = load(run_dir, pmcid)
    paper = paper_for(rec)
    opened = [(c["args"]["item_id"], int(c["args"].get("start", 0))) for c in calls
              if c["tool"] == "open_item" and not c["limited"]]
    queries = [c["args"]["query"] for c in calls if c["tool"] == "search" and not c["limited"]]
    places = []
    for it in paper.items:
        at = it["text"].find(needle)
        while at >= 0:
            line = it["text"][:at].count("\n")
            hits = [q for q in queries if q.strip() and q.strip().lower() in it["lines"][line].lower()]
            places.append({"item": it["id"], "label": it["label"], "at": at, "of": len(it["text"]),
                           "page_opened": any(i == it["id"] and s <= at < s + P.PAGE for i, s in opened),
                           "found_by_search": hits})
            at = it["text"].find(needle, at + 1)
    return places


if __name__ == "__main__":
    cmd, run_dir, pmcid = sys.argv[1], sys.argv[2], sys.argv[3]
    if cmd == "show":
        show(run_dir, pmcid)
    else:
        places = seen(run_dir, pmcid, sys.argv[4])
        if not places:
            print("not in the paper text the agent was served")
        for p in places:
            print("%s [%s] chars %d of %d | page opened: %s | search hits: %s" % (
                p["item"], p["label"], p["at"], p["of"], "yes" if p["page_opened"] else "no",
                ", ".join(map(repr, p["found_by_search"])) or "none"))
