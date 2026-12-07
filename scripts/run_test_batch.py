"""Run a queue of test-set jobs to completion, waiting out subscription rate limits.

Usage: python scripts/run_test_batch.py <lane>   (lane = ft0 | tools | controls | probes | rep_ft | rep_nav | test_rep_ft | test_rep_nav | test_rep3_ft | test_rep3_nav)
Only runs the agents; scoring happens separately, after EVAL_RULES is frozen.
Tool-agent records that failed because of a rate limit are deleted and rerun; real outcomes
(timeouts, no submission) are kept. Logs go to data/run_logs/ (not committed).
"""
import glob
import json
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PY = os.path.join(ROOT, ".venv", "bin", "python")
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")
# Controls and probes run in their own lanes, after the three main conditions.
LANES = {
    "ft0": [("run_agent.py", ["sample"])],
    "tools": [("run_tool_agent.py", ["ft", "sample"]), ("run_tool_agent.py", ["nav", "sample"])],
    "controls": [("run_agent.py", ["sample_masked"]), ("run_agent.py", ["sample_wrongpaper"])],
    "probes": [("run_tool_agent.py", ["ft", "sample_probe"]), ("run_tool_agent.py", ["nav", "sample_probe"])],
    # dev repeat runs (ANALYSIS_PLAN 7), added 2026-12-05
    "rep_ft": [("run_tool_agent.py", ["ft", "dev_rep2"]), ("run_tool_agent.py", ["ft", "dev_rep3"])],
    "rep_nav": [("run_tool_agent.py", ["nav", "dev_rep2"]), ("run_tool_agent.py", ["nav", "dev_rep3"])],
    # test repeat run (ANALYSIS_PLAN 7a), added 2026-12-06
    "test_rep_ft": [("run_tool_agent.py", ["ft", "sample_rep2"])],
    "test_rep_nav": [("run_tool_agent.py", ["nav", "sample_rep2"])],
    # third test run (ANALYSIS_PLAN 7b), added 2026-12-06
    "test_rep3_ft": [("run_tool_agent.py", ["ft", "sample_rep3"])],
    "test_rep3_nav": [("run_tool_agent.py", ["nav", "sample_rep3"])],
}
FALLBACK_WAIT = 20 * 60
MAX_OTHER_RETRIES = 2


def log(fh, msg):
    fh.write("[%s] %s\n" % (time.strftime("%m-%d %H:%M:%S"), msg))
    fh.flush()


def limit_reset(stream_path):
    """Return resetsAt if the stream shows a rejected rate-limit window, else None."""
    if not os.path.exists(stream_path):
        return None
    reset = None
    for l in open(stream_path):
        if "rate_limit" not in l and "resetsAt" not in l:
            continue
        try:
            info = json.loads(l).get("rate_limit_info") or {}
        except ValueError:
            continue
        if info.get("status") not in (None, "allowed", "allowed_warning"):
            reset = max(reset or 0, info.get("resetsAt") or 0)
    return reset


def failed_tool_records(out_dir):
    """(path, resetsAt or None) for records with is_error; resetsAt set when it was a rate limit."""
    bad = []
    for p in glob.glob(os.path.join(out_dir, "*.json")):
        rec = json.load(open(p))
        if rec.get("is_error"):
            err = str(rec.get("error") or "").lower()
            reset = limit_reset(p[:-5] + ".stream.jsonl")
            if reset is None and ("limit" in err or "resets" in err):
                reset = 0
            bad.append((p, reset))
    return bad


def remove_record(p):
    for q in (p, p[:-5] + ".stream.jsonl", p[:-5] + ".tools.jsonl"):
        if os.path.exists(q):
            os.remove(q)


def wait_until(fh, reset):
    secs = max(reset - time.time(), 0) + 120 if reset else FALLBACK_WAIT
    log(fh, "rate limited; sleeping %d min" % (secs // 60))
    time.sleep(secs)


TIMEOUTS = os.path.join(ROOT, "data", "run_logs", "ft0_timeouts.json")


def next_unfinished(split):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import run_agent as R
    out_dir = os.path.join(RUNS, "%s_%s_clean" % (split, R.VERSION))
    for gold_id, fed_id in R.load_items(split):
        if not os.path.exists(os.path.join(out_dir, gold_id + ".json")):
            return gold_id, fed_id, out_dir
    return None


def record_timeout(fh, split):
    """A paper whose single call times out twice is kept as a timed-out outcome, like the tool agent's timeouts."""
    nxt = next_unfinished(split)
    if not nxt:
        return
    gold_id, fed_id, out_dir = nxt
    seen = json.load(open(TIMEOUTS)) if os.path.exists(TIMEOUTS) else {}
    key = "%s/%s" % (split, gold_id)
    seen[key] = seen.get(key, 0) + 1
    json.dump(seen, open(TIMEOUTS, "w"), indent=1)
    log(fh, "%s timed out (%d)" % (key, seen[key]))
    if seen[key] >= 2:
        json.dump({"pmcid": gold_id, "fed_pmcid": fed_id, "model": "claude-sonnet-5", "prompt_version": "v3",
                   "system_prompt": "clean", "timed_out": True, "error": "claude -p timed out twice (1800 s)",
                   "experiments": []}, open(os.path.join(out_dir, gold_id + ".json"), "w"), indent=1)
        log(fh, "%s recorded as timed out" % key)


def log_since(fh, pos):
    with open(fh.name) as r:
        r.seek(pos)
        return r.read()


def run_job(fh, script, args):
    env = dict(os.environ, CURATEAI_MODEL="claude-sonnet-5")
    tool = script == "run_tool_agent.py"
    out_dir = os.path.join(RUNS, "%s_%s" % (args[1], args[0])) if tool else None
    other_retries = 0
    while True:
        log(fh, "start %s %s" % (script, " ".join(args)))
        pos = fh.tell()
        p = subprocess.run([PY, os.path.join(ROOT, "scripts", script)] + args, cwd=ROOT, env=env,
                           stdout=fh, stderr=subprocess.STDOUT, text=True)
        if not tool:
            if p.returncode == 0:
                log(fh, "done %s" % " ".join(args))
                return
            out = log_since(fh, pos)
            if "TimeoutExpired" in out and "session limit" not in out:
                record_timeout(fh, args[0])
                continue
            other_retries += 1
            if other_retries > 30:
                log(fh, "giving up on %s after repeated failures" % " ".join(args))
                return
            wait_until(fh, None)
            continue
        bad = failed_tool_records(out_dir)
        limited = [r for _, r in bad if r is not None]
        if not bad:
            log(fh, "done %s" % " ".join(args))
            return
        if not limited and other_retries >= MAX_OTHER_RETRIES:
            log(fh, "keeping %d non-limit errors in %s" % (len(bad), " ".join(args)))
            return
        for path, _ in bad:
            remove_record(path)
        if limited:
            wait_until(fh, max(limited))
        else:
            other_retries += 1
            log(fh, "retrying %d non-limit errors" % len(bad))


def main(lane):
    os.makedirs(os.path.join(ROOT, "data", "run_logs"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "run_logs", "test_%s.log" % lane), "a") as fh:
        for script, args in LANES[lane]:
            run_job(fh, script, args)
        log(fh, "lane %s finished" % lane)


if __name__ == "__main__":
    main(sys.argv[1])
