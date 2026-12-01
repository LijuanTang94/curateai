"""Exploratory follow-ups to H1 (numeric vs categorical gap), run after the frozen test scoring.

1. Tolerance curve: rescore the numeric fields with a looser absolute tolerance and recompute the gap.
2. Outcome split: for each scored field, was it correct, a wrong number, no number given, or no entry found
   (and was the paper a timeout)?
3. Paper-verified rescoring: numeric cells that both annotators traced to DrugAge or to our scoring rules, with the
   paper supporting the agent's number, are counted correct. Categorical fields were not annotated, so this is
   one-sided and bounds how far the gap could shrink from database errors on the numeric side.

Usage: python scripts/exploratory_gap.py [--out analysis/exploratory/gap_analyses.md]
None of this changes the frozen primary results (EVAL_RULES, commit 438f4cb).
"""
import collections
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402
import annotate as A  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")
CONDS = [("FT0", "sample_v3_clean"), ("FT", "sample_ft"), ("NAV", "sample_nav")]
NUM, CAT = ["avg", "max"], ["compound", "species"]
N_BOOT, SEED = 2000, 7380


def ok(cell):
    return bool(cell.get("primary", cell["status"] == "correct"))


def cells(rows, fields, override=None):
    """(pmcid, correct) for every scored cell; override maps (row index, field) -> forced correctness."""
    out = []
    for i, r in enumerate(rows):
        for f in fields:
            if r[f].get("scored"):
                v = override.get((i, f), ok(r[f])) if override else ok(r[f])
                out.append((r["pmcid"], v))
    return out


def gap_ci(num, cat):
    """Numeric minus categorical accuracy, paper bootstrap (same resampling as the frozen H1 analysis)."""
    papers = sorted({p for p, _ in num + cat})
    bn, bc = collections.defaultdict(list), collections.defaultdict(list)
    for p, v in num:
        bn[p].append(v)
    for p, v in cat:
        bc[p].append(v)
    acc = lambda xs: sum(xs) / len(xs)
    point = acc([v for _, v in num]) - acc([v for _, v in cat])
    rng, boots = random.Random(SEED), []
    for _ in range(N_BOOT):
        pick = [rng.choice(papers) for _ in papers]
        n = [v for p in pick for v in bn[p]]
        c = [v for p in pick for v in bc[p]]
        if n and c:
            boots.append(acc(n) - acc(c))
    boots.sort()
    return 100 * acc([v for _, v in num]), 100 * acc([v for _, v in cat]), 100 * point, \
        100 * boots[int(0.025 * len(boots))], 100 * boots[int(0.975 * len(boots)) - 1]


def fmt_gap(t):
    return "numeric %.0f%%, categorical %.0f%%, gap %+.1f (%+.1f to %+.1f)" % t


def with_tolerance(k):
    """Absolute tolerance k points, never tighter than the gold's own rounding."""
    def tol(gold_str):
        dec = len(gold_str.split(".")[1]) if "." in gold_str else 0
        return max(0.5 * 10 ** -dec, k)
    return tol


def timed_out(run_dir, pmcid):
    f = os.path.join(run_dir, pmcid + ".json")
    if not os.path.exists(f):
        return True
    d = json.load(open(f))
    return bool(d.get("timed_out") or (d.get("agent") or {}).get("timed_out"))


def outcome(cell, fld, timeout):
    if ok(cell):
        return "correct"
    st = cell["status"]
    if st == "not_found":
        return "no entry (timeout)" if timeout else "no entry found"
    if st == "missed":
        return "no number given" if fld in NUM else "wrong"
    return "wrong value"


def verified_override(rows_by_cond):
    """(condition, row index, field) -> True for numeric cells the annotation traced to DrugAge or the scorer."""
    labels = json.load(open(os.path.join(ROOT, "annotation", "labels", "test_numeric99_final.json")))
    flips = {}
    for r in labels:
        cond, _, idx, fld = r["id"].split("-")
        idx = int(idx)
        fault = A.canon("fault", r["fault"]).split(" | ")[0]
        ev = A.canon("evidence", r["evidence"])
        if fault in ("gold", "评分规则") and ev == A.EVIDENCE[0]:
            flips[(cond, idx, fld)] = True
    return flips


def main():
    out = ["# Exploratory follow-ups to H1 (after the frozen test scoring)", ""]
    gold = E.load_gold(os.path.join(ROOT, "data", "sample150.csv"))
    frozen_tol = E.tol
    scored = {name: E.evaluate(gold, os.path.join(RUNS, d)) for name, d in CONDS}

    out += ["## 0. Reproduce the frozen H1 gap", ""]
    for name, _ in CONDS:
        out.append("- %s: %s" % (name, fmt_gap(gap_ci(cells(scored[name], NUM), cells(scored[name], CAT)))))

    out += ["", "## 1. Tolerance curve", "",
            "Numeric fields rescored with an absolute tolerance of k points (never tighter than the gold's rounding). "
            "Categorical fields are unchanged. The frozen rule is min(0.5, 10% of |gold|).", "",
            "| tolerance | FT0 numeric | FT numeric | NAV numeric | FT0 gap | FT gap | NAV gap |", "|---|---|---|---|---|---|---|"]
    for k in (0.5, 1, 2, 3, 5, 10):
        E.tol = with_tolerance(k)
        res = []
        for name, d in CONDS:
            rows = E.evaluate(gold, os.path.join(RUNS, d))
            res.append(gap_ci(cells(rows, NUM), cells(scored[name], CAT)))
        out.append("| %g points | %s | %s |" % (k, " | ".join("%.0f%%" % t[0] for t in res),
                                               " | ".join("%+.1f (%+.1f to %+.1f)" % t[2:] for t in res)))
    E.tol = frozen_tol

    out += ["", "## 2. What happened to each scored field (frozen scoring)", ""]
    for name, d in CONDS:
        rows = scored[name]
        for group, fields in (("numeric", NUM), ("categorical", CAT)):
            c = collections.Counter()
            for r in rows:
                to = timed_out(os.path.join(RUNS, d), r["pmcid"])
                for f in fields:
                    if r[f].get("scored"):
                        c[outcome(r[f], f, to)] += 1
            n = sum(c.values())
            out.append("- %s %s (n = %d): %s" % (name, group, n, ", ".join(
                "%s %d (%.0f%%)" % (k, v, 100 * v / n) for k, v in c.most_common())))

    out += ["", "## 3. Paper-verified rescoring (numeric side only)", "",
            "Numeric cells the two annotators traced to DrugAge's record or to our scoring rules, where the paper "
            "supports the agent's number, are counted correct. Categorical disagreements were not annotated.", ""]
    flips = verified_override(scored)
    for name, d in CONDS:
        ov = {(i, f): True for (c, i, f) in flips if c == d}
        before = gap_ci(cells(scored[name], NUM), cells(scored[name], CAT))
        after = gap_ci(cells(scored[name], NUM, ov), cells(scored[name], CAT))
        out.append("- %s: %d cells flipped. Frozen: %s. Verified: %s" % (name, len(ov), fmt_gap(before), fmt_gap(after)))

    text = "\n".join(out) + "\n"
    print(text)
    if "--out" in sys.argv:
        path = sys.argv[sys.argv.index("--out") + 1]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(text)


if __name__ == "__main__":
    main()
