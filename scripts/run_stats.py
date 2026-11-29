"""Run behaviour and cost per condition (ANALYSIS_PLAN.md 9.4 and 9.5). Reads run records only, never the gold.

For each paper run of FT0 (<split>_v3_clean), FT (<split>_ft) and NAV (<split>_nav):
  9.4  evidence check: was the first submission sent back, how many rows, how many still failing after the fix,
       and which runs timed out while fixing a rejected submission
  9.5  completion, wall time (median and IQR only, see 9.5), tokens, cost at API list price, tool calls

The unit is one paper run. Nothing here looks at whether a value is right, so it can run before the scoring
rules are frozen.

Usage: python scripts/run_stats.py <split: dev | sample> [--export-first]
  writes analysis/run_stats_<split>.csv (one row per run) and analysis/run_stats_<split>.md (summary tables)
  --export-first  for the 9.4 sensitivity analysis: writes runs/<model>/<split>_<ft|nav>_firstsub/, a copy of
                  each run where a run that timed out after one rejected submission is replaced by that first
                  submission (taken from *.stream.jsonl). Score it with evaluate.py only after the freeze.
"""
import csv
import json
import os
import statistics
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")
OUT = os.path.join(ROOT, "analysis")
CONDITIONS = [("FT0", "_v3_clean"), ("FT", "_ft"), ("NAV", "_nav")]
REJECT = "Some numbers could not be matched"
FORMAT_REJECT = "not accepted (format)"

COLUMNS = ["condition", "pmcid", "chars", "status", "seconds", "prompt_tokens", "output_tokens", "cost_usd",
           "n_tool_calls", "n_open", "n_search", "n_python", "python_used", "hit_step_limit", "submit_attempts",
           "format_rejections", "first_check_rejected", "rows_first_submitted", "rows_rejected_first",
           "rows_final", "rows_still_failing"]


def paper_ids(run_dir):
    return sorted(f[:-5] for f in os.listdir(run_dir) if f.startswith("PMC") and f.endswith(".json"))  # not eval.json


def submit_calls(stream_path):
    """(rows submitted, tool reply) for every submit_experiments call, in order, from the raw stream."""
    if not os.path.exists(stream_path):
        return []
    uses, replies = {}, {}
    for line in open(stream_path):
        if not line.strip():
            continue
        e = json.loads(line)
        for c in (e.get("message") or {}).get("content") or []:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use" and c.get("name", "").endswith("submit_experiments"):
                uses[c["id"]] = c["input"].get("experiments")
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in uses:
                body = c.get("content")
                if isinstance(body, list):
                    body = " ".join(x.get("text", "") for x in body if isinstance(x, dict))
                try:  # the MCP reply arrives as {"result": "..."}
                    body = json.loads(body).get("result", body)
                except (TypeError, ValueError, AttributeError):
                    pass
                replies[c["tool_use_id"]] = body or ""
    return [(uses[k], replies.get(k, "")) for k in uses]


def ft0_row(d):
    v = d.get("verification") or {}
    timed_out = bool(d.get("timed_out"))
    cost = d.get("cost_usd")
    if cost is not None and v.get("retry_cost_usd") is not None:  # the retry call is a second, separately billed call
        cost += v["retry_cost_usd"]
    return {"status": "timeout_before_submit" if timed_out else "completed",
            "seconds": d.get("seconds"), "prompt_tokens": d.get("prompt_tokens"),
            "output_tokens": d.get("output_tokens"), "cost_usd": cost,
            "n_tool_calls": 0, "n_open": 0, "n_search": 0, "n_python": 0, "python_used": False,
            "hit_step_limit": False, "submit_attempts": 0 if timed_out else 1, "format_rejections": 0,
            "first_check_rejected": None if timed_out else v.get("rows_failed", 0) > 0,
            "rows_first_submitted": None if timed_out else v.get("rows_checked"),
            "rows_rejected_first": None if timed_out else v.get("rows_failed"),
            "rows_final": len(d.get("experiments") or []),
            "rows_still_failing": None if timed_out else v.get("rows_still_failing", 0)}


def agent_row(d, stream_path):
    a = d.get("agent") or {}
    calls = submit_calls(stream_path)
    checked = [(rows, reply) for rows, reply in calls if not str(reply).startswith(FORMAT_REJECT)]
    first_rows, first_reply = checked[0] if checked else (None, "")
    rejected = str(first_reply).startswith(REJECT)
    if d.get("submitted"):
        status = "completed"
    elif a.get("timed_out"):
        status = "timeout_while_fixing" if rejected else "timeout_before_submit"
    elif d.get("is_error"):
        status = "error"
    else:
        status = "no_submit"
    tc = a.get("tool_calls") or {}
    v = d.get("verification") or {}
    return {"status": status, "seconds": d.get("seconds"),
            # cumulative over turns, cache reads included: not comparable with FT0's single-call prompt_tokens
            "prompt_tokens": d.get("prompt_tokens") or None, "output_tokens": d.get("output_tokens"),
            "cost_usd": d.get("cost_usd"), "n_tool_calls": a.get("n_tool_calls", 0),
            "n_open": tc.get("open_item", 0), "n_search": tc.get("search", 0), "n_python": tc.get("python", 0),
            "python_used": bool(a.get("python_used")), "hit_step_limit": bool(a.get("hit_step_limit")),
            "submit_attempts": a.get("submit_attempts", 0),
            "format_rejections": len(calls) - len(checked),
            "first_check_rejected": rejected if checked else None,
            "rows_first_submitted": len(first_rows) if isinstance(first_rows, list) else None,
            "rows_rejected_first": sum(1 for l in str(first_reply).splitlines() if l.startswith("row ")) if checked else None,
            "rows_final": len(d.get("experiments") or []),
            "rows_still_failing": v.get("rows_still_failing") if d.get("submitted") else None}


def collect(split):
    rows = []
    for name, suffix in CONDITIONS:
        run_dir = os.path.join(RUNS, split + suffix)
        for pmcid in paper_ids(run_dir):
            d = json.load(open(os.path.join(run_dir, pmcid + ".json")))
            r = ft0_row(d) if name == "FT0" else agent_row(d, os.path.join(run_dir, pmcid + ".stream.jsonl"))
            rows.append(dict(r, condition=name, pmcid=pmcid, chars=d.get("chars")))
    return rows


# ---------- summary ----------

def med_iqr(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return "N/A"
    if len(xs) < 4:
        return "%s (n %d)" % (fmt(statistics.median(xs)), len(xs))
    q1, q2, q3 = statistics.quantiles(xs, n=4)
    return "%s [%s–%s]" % (fmt(q2), fmt(q1), fmt(q3))


def fmt(x):
    if isinstance(x, float) and abs(x) < 10 and not x.is_integer():
        return "%.2f" % x
    return "{:,}".format(round(x))


def pct(k, n):
    return "%d/%d (%.0f%%)" % (k, n, 100 * k / n) if n else "N/A"


def summary(rows, split):
    by = {c: [r for r in rows if r["condition"] == c] for c, _ in CONDITIONS}
    names = [c for c, _ in CONDITIONS]
    out = ["# Run behaviour and cost: %s (ANALYSIS_PLAN.md 9.4, 9.5)" % split, "",
           "Generated by `scripts/run_stats.py %s`. Unit: one paper run. No accuracy here." % split, ""]

    def table(title, lines, note=None):
        out.extend(["## " + title, "", "| | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"])
        out.extend("| %s | %s |" % (label, " | ".join(f(by[c]) for c in names)) for label, f in lines)
        out.append("")
        if note:
            out.extend([note, ""])

    n = lambda rs, s: sum(1 for r in rs if r["status"] == s)
    table("Completion", [
        ("papers", lambda rs: str(len(rs))),
        ("completed (scorable output)", lambda rs: pct(n(rs, "completed"), len(rs))),
        ("timed out before any checked submission", lambda rs: str(n(rs, "timeout_before_submit"))),
        ("timed out while fixing a rejected submission", lambda rs: str(n(rs, "timeout_while_fixing"))),
        ("error / ended without submitting", lambda rs: "%d / %d" % (n(rs, "error"), n(rs, "no_submit"))),
        ("hit the 40-call step limit", lambda rs: str(sum(r["hit_step_limit"] for r in rs))),
    ], "Time limit: FT and NAV 600 s per paper; FT0 1,800 s per call, a paper counts as timed out after two.")

    done = lambda rs: [r for r in rs if r["status"] == "completed"]
    table("Wall time and cost (completed runs)", [
        ("seconds, median [IQR]", lambda rs: med_iqr(r["seconds"] for r in done(rs))),
        ("cost USD per paper, median [IQR]", lambda rs: med_iqr(r["cost_usd"] for r in done(rs))),
        ("cost USD, total over runs with a cost", lambda rs: "%.2f (n %d)" % (
            sum(r["cost_usd"] for r in rs if r["cost_usd"] is not None),
            sum(1 for r in rs if r["cost_usd"] is not None))),
        ("output tokens, median [IQR]", lambda rs: med_iqr(r["output_tokens"] for r in done(rs))),
        ("input tokens, median [IQR]", lambda rs: med_iqr(r["prompt_tokens"] for r in done(rs))),
    ], "Cost is what the CLI reports at API list price; the runs used a subscription, so no money was spent. "
       "FT0 cost includes its retry call. Timed-out runs have no cost or token count (the CLI is killed before it "
       "reports), so totals understate FT and NAV. Input tokens: FT and NAV sum every turn including cache reads; "
       "FT0 is one call without the retry; do not compare them across conditions. No P95 or maximum: some times "
       "include laptop sleep (9.5).")

    table("Tool use (completed runs)", [
        ("tool calls, median [IQR]", lambda rs: med_iqr(r["n_tool_calls"] for r in done(rs))),
        ("open_item calls, median [IQR]", lambda rs: med_iqr(r["n_open"] for r in done(rs))),
        ("search calls, median [IQR]", lambda rs: med_iqr(r["n_search"] for r in done(rs))),
        ("used Python at least once", lambda rs: pct(sum(r["python_used"] for r in done(rs)), len(done(rs)))),
    ])

    checked = lambda rs: [r for r in rs if r["first_check_rejected"] is not None]
    table("Evidence check (9.4)", [
        ("papers whose first submission was checked", lambda rs: str(len(checked(rs)))),
        ("first submission sent back", lambda rs: pct(sum(r["first_check_rejected"] for r in checked(rs)),
                                                      len(checked(rs)))),
        ("rows sent back / rows first submitted", lambda rs: pct(
            sum(r["rows_rejected_first"] or 0 for r in checked(rs)),
            sum(r["rows_first_submitted"] or 0 for r in checked(rs)))),
        ("sent back, then fixed and submitted", lambda rs: str(sum(
            1 for r in checked(rs) if r["first_check_rejected"] and r["status"] == "completed"))),
        ("sent back, then timed out while fixing", lambda rs: str(n(rs, "timeout_while_fixing"))),
        ("rows still failing in final output", lambda rs: str(sum(r["rows_still_failing"] or 0 for r in done(rs)))),
        ("format rejections (not counted as the fix)", lambda rs: str(sum(r["format_rejections"] for r in rs))),
    ], "FT0 is checked after its single call and gets one retry call for the failing rows only; it cannot time out "
       "while fixing. FT and NAV must resubmit the whole list inside the same 600 s.")
    return "\n".join(out)


# ---------- 9.4 sensitivity: first submission instead of a timeout ----------

def export_first(split, rows):
    for name, suffix in CONDITIONS[1:]:
        src = os.path.join(RUNS, split + suffix)
        dst = os.path.join(RUNS, split + suffix + "_firstsub")
        os.makedirs(dst, exist_ok=True)
        replaced = 0
        for r in (r for r in rows if r["condition"] == name):
            d = json.load(open(os.path.join(src, r["pmcid"] + ".json")))
            if r["status"] == "timeout_while_fixing":
                calls = [c for c in submit_calls(os.path.join(src, r["pmcid"] + ".stream.jsonl"))
                         if not str(c[1]).startswith(FORMAT_REJECT)]
                first_rows, reply = calls[0]
                bad = {}
                for line in str(reply).splitlines():
                    if line.startswith("row "):
                        bad[int(line.split()[1])] = line.split("): ", 1)[-1]
                exps = []
                for i, e in enumerate(first_rows):
                    e = {k: str(v) for k, v in e.items()}
                    if i in bad:  # same marking the server gives a row that still fails after the fix
                        e["_failed_check"] = bad[i]
                    exps.append(e)
                d = dict(d, experiments=exps, first_submission_used=True)
                replaced += 1
            json.dump(d, open(os.path.join(dst, r["pmcid"] + ".json"), "w"), indent=1, ensure_ascii=False)
        print("%s: %s, %d runs replaced by their first submission" % (name, os.path.relpath(dst, ROOT), replaced))


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("dev", "sample"):
        sys.exit(__doc__)
    split = sys.argv[1]
    rows = collect(split)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "run_stats_%s.csv" % split), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")  # LF, as git stores it
        w.writeheader()
        w.writerows({k: r.get(k) for k in COLUMNS} for r in rows)
    md = summary(rows, split)
    open(os.path.join(OUT, "run_stats_%s.md" % split), "w").write(md + "\n")
    print(md)
    if "--export-first" in sys.argv:
        export_first(split, rows)


if __name__ == "__main__":
    main()
