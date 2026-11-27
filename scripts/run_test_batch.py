"""Run a queue of test-set jobs to completion, waiting out subscription rate limits.

Usage: python scripts/run_test_batch.py <lane>   (lane = ft0 | tools)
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
LANES = {
    "ft0": [("run_agent.py", ["sample"]), ("run_agent.py", ["sample_masked"]), ("run_agent.py", ["sample_wrongpaper"])],
    "tools": [("run_tool_agent.py", ["ft", "sample"]), ("run_tool_agent.py", ["nav", "sample"]),
              ("run_tool_agent.py", ["ft", "sample_probe"]), ("run_tool_agent.py", ["nav", "sample_probe"])],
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


def run_job(fh, script, args):
    env = dict(os.environ, CURATEAI_MODEL="claude-sonnet-5")
    tool = script == "run_tool_agent.py"
    out_dir = os.path.join(RUNS, "%s_%s" % (args[1], args[0])) if tool else None
    other_retries = 0
    while True:
        log(fh, "start %s %s" % (script, " ".join(args)))
        p = subprocess.run([PY, os.path.join(ROOT, "scripts", script)] + args, cwd=ROOT, env=env,
                           stdout=fh, stderr=subprocess.STDOUT, text=True)
        if not tool:
            if p.returncode == 0:
                log(fh, "done %s" % " ".join(args))
                return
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
