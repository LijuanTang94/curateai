"""Tool agent runs (AGENT_DESIGN.md): conditions FT (full text + python + submit) and NAV (navigate + python + submit).

Usage: python scripts/run_tool_agent.py <ft|nav> <split> [PMCID ...]
  split = dev | sample, optionally with a suffix: _wrongpaper, _masked, _probe (edited papers from
          data/<name>_probe.csv), _rep2 / _rep3 (repeat runs of the frozen setup),
          _demo (single live runs for the class demo; not analysed)
  optional PMCIDs restrict the run to those papers (for trying a few dev papers)
Writes runs/claude-sonnet-5/<split>_<cond>/<PMCID>.json (same format as run_agent.py, plus an `agent` block),
<PMCID>.stream.jsonl (raw claude output) and <PMCID>.tools.jsonl (one line per tool call).
Run it from a normal terminal: inside Claude Code's sandbox the CLI cannot read its login.
"""
import collections
import csv
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(__file__))
import run_agent as R  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MODEL = "claude-sonnet-5"
TIME_LIMIT = 600
STEP_LIMIT = 40
PYTHON = os.path.join(ROOT, ".venv", "bin", "python")
SERVER = os.path.join(ROOT, "scripts", "papers_server.py")
TOOLS = {"nav": ["list_contents", "open_item", "search", "python", "submit_experiments"],
         "ft": ["python", "submit_experiments"]}
SYSTEM = ("You extract structured data from one scientific paper. Use only the tools you are given and only this "
          "paper. Do not use prior knowledge of any database. Do not estimate values from figures. Use the python "
          "tool for any calculation. You are done when submit_experiments returns \"submitted\".")
# 2026-11-18: the first wording ("say which value you are unsure about") got a note on 78% of FT rows; tightened on dev.
EXTRA = ("\nFor each experiment, also fill `uncertainty`. Write a note only when you have a specific reason to doubt a "
         "value you reported: for example, the paper gives two different numbers for it, the control value needed to "
         "compute it is missing, or the text and a table disagree. Name the value and the reason in one sentence. "
         "Otherwise write `none`. A value you computed from numbers stated in the paper is not uncertain for that "
         "reason alone.\n"
         "When you are done, call submit_experiments once with all experiments.\n\n")


def prompt(mode, pmcid, text):
    head = R.PROMPT_V3.rsplit("PAPER:", 1)[0] + EXTRA.lstrip("\n")
    if mode == "ft":
        return head + "PAPER:\n" + text[:R.MAX_CHARS]
    return head + ("PAPER:\nThe paper is %s. It is not included here: use list_contents, open_item and search "
                   "to read it.\n" % pmcid)


def base_split(split):
    for suf in ("_wrongpaper", "_masked", "_probe", "_rep2", "_rep3", "_demo"):
        if split.endswith(suf):
            return split[: -len(suf)], suf
    return split, ""


def items(split, only):
    base, suf = base_split(split)
    name = {"dev": "dev30", "sample": "sample150", "pilot": "pilot10"}[base]
    pairs = R.load_items(base + ("_wrongpaper" if suf == "_wrongpaper" else ""))
    if suf == "_probe":
        probed = {r["pmcid"] for r in csv.DictReader(open(os.path.join(ROOT, "data", name + "_probe.csv")))}
        pairs = [(g, f) for g, f in pairs if g in probed]
    if only:
        pairs = [(g, f) for g, f in pairs if g in only]
    return pairs, suf


def agent_block(mode, log_path, result):
    calls = [json.loads(l) for l in open(log_path)] if os.path.exists(log_path) else []
    used = [c for c in calls if c["tool"] != "submit_experiments" and not c["limited"]]
    return {"condition": mode, "tool_calls": dict(collections.Counter(c["tool"] for c in used)),
            "n_tool_calls": len(used),
            "items_opened": sorted({c["args"].get("item_id") for c in used if c["tool"] == "open_item"}),
            "python_used": any(c["tool"] == "python" for c in used),
            "python_outputs": [c.get("result", "") for c in used if c["tool"] == "python"],
            "submit_attempts": sum(c["tool"] == "submit_experiments" for c in calls),
            "hit_step_limit": any(c["limited"] for c in calls),
            "num_turns": (result or {}).get("num_turns")}


INIT_KEYS = ("type", "subtype", "session_id", "uuid", "model", "tools", "mcp_servers",
             "permissionMode", "apiKeySource", "claude_code_version")


def slim_init(stream_path):
    """Keep only run-relevant keys in the CLI's init record; the rest lists the local machine's plugins and paths."""
    if not os.path.exists(stream_path):
        return
    lines = open(stream_path).read().splitlines()
    for i, l in enumerate(lines):
        d = json.loads(l) if l.strip() else {}
        if d.get("type") == "system" and d.get("subtype") == "init":
            lines[i] = json.dumps({k: d[k] for k in INIT_KEYS if k in d}, ensure_ascii=False)
    with open(stream_path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def run_one(mode, gold_id, fed_id, suf, out_dir):
    out = os.path.join(out_dir, gold_id + ".json")
    if os.path.exists(out):
        return
    text_path = os.path.join(ROOT, "data", "inputs_probe", fed_id + ".md") if suf == "_probe" else None
    if suf == "_demo" and os.environ.get("CURATEAI_DEMO_TEXT"):
        text_path = os.environ["CURATEAI_DEMO_TEXT"]  # paper edited live in the class demo (demo_server.py)
    text = open(text_path).read() if text_path else R.paper_text(fed_id)
    masked = suf == "_masked"
    if masked:
        text = R.mask_numbers(text)
    stream_path, log_path = out[:-5] + ".stream.jsonl", out[:-5] + ".tools.jsonl"
    for p in (stream_path, log_path):
        if os.path.exists(p):
            os.remove(p)
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_OAUTH_TOKEN"}
    t0 = time.time()
    with tempfile.TemporaryDirectory() as d:
        sub_path = os.path.join(d, "submission.json")
        server_env = {"CURATEAI_PMCID": fed_id, "CURATEAI_MODE": mode, "CURATEAI_OUT": sub_path,
                      "CURATEAI_LOG": log_path, "CURATEAI_STEP_LIMIT": str(STEP_LIMIT),
                      "CURATEAI_MASKED": "1" if masked else "0"}
        if text_path:
            server_env["CURATEAI_TEXT"] = text_path
        cfg = os.path.join(d, "mcp.json")
        json.dump({"mcpServers": {"papers": {"command": PYTHON, "args": [SERVER], "env": server_env}}}, open(cfg, "w"))
        cmd = ["claude", "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
               "--no-session-persistence", "--tools", "", "--mcp-config", cfg, "--strict-mcp-config",
               "--allowedTools", " ".join("mcp__papers__" + t for t in TOOLS[mode]), "--system-prompt", SYSTEM]
        timed_out = False
        with open(stream_path, "w") as fh:
            try:
                subprocess.run(cmd, input=prompt(mode, fed_id, text), stdout=fh, stderr=subprocess.PIPE, text=True,
                               cwd=d, env=env, timeout=TIME_LIMIT)
            except subprocess.TimeoutExpired:
                timed_out = True
        sub = json.load(open(sub_path)) if os.path.exists(sub_path) else {}
    slim_init(stream_path)
    events = [json.loads(l) for l in open(stream_path) if l.strip()]
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    u = result.get("usage") or {}
    block = agent_block(mode, log_path, result)
    block["timed_out"] = timed_out
    rec = {"pmcid": gold_id, "fed_pmcid": fed_id, "model": MODEL,
           "model_ids": sorted((result.get("modelUsage") or {}).keys()), "prompt_version": "v3+tools",
           "condition": mode, "split_suffix": suf, "chars": len(text), "seconds": round(time.time() - t0, 1),
           "prompt_tokens": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
           + u.get("cache_creation_input_tokens", 0), "output_tokens": u.get("output_tokens"),
           "cost_usd": result.get("total_cost_usd"), "is_error": result.get("is_error"),
           "error": result.get("result") if result.get("is_error") else None,
           "submitted": bool(sub), "verification": sub.get("verification"), "experiments": sub.get("experiments", []),
           "agent": block}
    json.dump(rec, open(out, "w"), indent=1, ensure_ascii=False)
    for c in (json.loads(l) for l in open(log_path)) if os.path.exists(log_path) else []:
        print("  Step %2s %-18s %-60s %6d chars %5d ms%s" % (c["i"], c["tool"], json.dumps(c["args"], ensure_ascii=False)[:60],
                                                         c["result_chars"], c["ms"], "  LIMIT" if c["limited"] else ""))
    print("%s [%s] rows %d submitted %s steps %d sec %.0f cost %s%s" % (
        gold_id, mode, len(rec["experiments"]), rec["submitted"], block["n_tool_calls"], rec["seconds"],
        rec["cost_usd"], " TIMED OUT" if timed_out else "") + ("  ERROR: %s" % rec["error"] if rec["error"] else ""),
        flush=True)


def main(mode, split, only):
    pairs, suf = items(split, only)
    out_dir = os.path.join(ROOT, "runs", MODEL, "%s_%s" % (split, mode))
    os.makedirs(out_dir, exist_ok=True)
    for gold_id, fed_id in pairs:
        run_one(mode, gold_id, fed_id, suf, out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], set(sys.argv[3:]))
