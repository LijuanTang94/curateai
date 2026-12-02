"""Exploratory follow-ups to H1 (numeric vs categorical gap), run after the frozen test scoring.

1. Tolerance curve: rescore the numeric fields with a looser absolute tolerance and recompute the gap.
2. Outcome split: for each scored field, was it correct, a wrong number, no number given, or no entry found
   (and was the paper a timeout)?
3. Paper-verified rescoring: numeric cells that both annotators traced to DrugAge or to our scoring rules, with the
   paper supporting the agent's number, are counted correct. Categorical fields were not annotated, so this is
   one-sided and bounds how far the gap could shrink from database errors on the numeric side.
4. Scoring symmetry: categorical cells count as correct if the gold value is among the aligned rows, numeric
   cells are judged on one row. Rescore the numeric side as leniently as the categorical side.
5. Corrected gold: DrugAge cells the annotators found wrong, with the paper supporting the agent's number, get
   the paper value; every condition is rescored against it (correct -> wrong is possible too).
6. Entry found: split the gap into "did not find the experiment" and "found it, number wrong".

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


def cells_by(rows, fields, fn):
    return [(r["pmcid"], bool(fn(r, f))) for r in rows for f in fields if r[f].get("scored")]


def upper(r, f):
    return r[f].get("upper", r[f]["status"] == "correct")


def marginal_ok(r, f):
    return r["compound"]["status"] == "correct" if f == "compound" else r["marginal"][f]


def symmetry(gold, scored):
    out = ["", "## 4. Scoring symmetry", "",
           "Categorical fields count as correct when the gold value is among the agent rows aligned on the other "
           "keys; numeric fields are judged on the agent's main row. Each variant below makes the numeric side at "
           "least as lenient as the categorical side.", "",
           "| variant | FT0 | FT | NAV |", "|---|---|---|---|"]
    variants = [("frozen", lambda n: cells(scored[n], NUM), lambda n: cells(scored[n], CAT)),
                ("numeric: any aligned row counts", lambda n: cells_by(scored[n], NUM, upper),
                 lambda n: cells(scored[n], CAT))]
    variants += [("both sides: compound-only alignment, any row counts (marginal)",
                  lambda n: cells_by(scored[n], NUM, marginal_ok), lambda n: cells_by(scored[n], CAT, marginal_ok))]
    for label, num, cat in variants:
        res = [gap_ci(num(n), cat(n)) for n, _ in CONDS]
        out.append("| %s | %s |" % (label, " | ".join("%.0f%% vs %.0f%%, %+.1f (%+.1f to %+.1f)" % t for t in res)))
    return out


def ref_values(g, exps, fld):
    """The numbers on the agent's main row for one gold cell (avg: mean and median both kept)."""
    rows = E.picked(g, exps, E.ALIGN_ON[fld])
    if g["strain"].strip():
        rows = [e for e in rows if E.strain_match(g["strain"], e.get("strain"))] or rows
    get = E.avg_values if fld == "avg" else (lambda e: E.nums(e.get("maximum_lifespan_change_percent"))[:1]
                                              if E.is_num(e.get("maximum_lifespan_change_percent")) else [])
    num_rows = [e for e in rows if get(e)]
    return get(E.primary_row(g, num_rows)) if num_rows else []


def load_exps(run_dir, pmcid):
    f = os.path.join(run_dir, pmcid + ".json")
    return (json.load(open(f)).get("experiments") or []) if os.path.exists(f) else []


def corrected_gold(gold):
    """(gold row index, field) -> (paper values, source cells), from cells labelled fault = gold with the paper
    supporting the agent. Values from every annotated condition are pooled, since each was checked against the paper."""
    labels = json.load(open(os.path.join(ROOT, "annotation", "labels", "test_numeric99_final.json")))
    found = {}
    for r in labels:
        cond, _, idx, fld = r["id"].split("-")
        if A.canon("fault", r["fault"]).split(" | ")[0] == "gold" and A.canon("evidence", r["evidence"]) == A.EVIDENCE[0]:
            g = gold[int(idx)]
            vals, srcs = found.setdefault((int(idx), fld), ([], []))
            vals += [v for v in ref_values(g, load_exps(os.path.join(RUNS, cond), g["pmcid"]), fld) if v not in vals]
            srcs.append(r["id"])
    return found


def ok_against(g, exps, fld, refs, indistinct):
    """Frozen scoring logic, with the gold value replaced by any of the paper values."""
    rows = E.picked(g, exps, E.ALIGN_ON[fld])
    if not rows:
        return False
    if g["strain"].strip():
        rows = [e for e in rows if E.strain_match(g["strain"], e.get("strain"))] or rows
    vals = (lambda e: E.avg_values(e)) if fld == "avg" else (
        lambda e: E.nums(e.get("maximum_lifespan_change_percent"))[:1] if E.is_num(e.get("maximum_lifespan_change_percent")) else [])
    hit = lambda e: any(abs(v - ref) <= E.tol("%g" % ref) for v in vals(e) for ref in refs)
    num_rows = [e for e in rows if vals(e)]
    if not num_rows:
        return False
    return any(hit(e) for e in num_rows) if indistinct else hit(E.primary_row(g, num_rows))


def corrected(gold, scored):
    fixes = corrected_gold(gold)
    out = ["", "## 5. Rescored against a corrected gold", "",
           "%d DrugAge cells (%d entries) were labelled fault = gold with the paper supporting the agent's number. "
           "Their gold value is replaced by the paper values (the agent's main-row numbers in every condition where "
           "the cell was annotated, each checked against the paper), and every condition is rescored on those cells. "
           "Cells DrugAge left empty become scored cells. Gold cells found wrong without a supported value are left "
           "as they are. Written to `corrected_gold.csv`." % (len(fixes), len({i for i, _ in fixes})), "",
           "| condition | cells rescored | of which newly scored | wrong -> correct | correct -> wrong | gap |",
           "|---|---|---|---|---|---|"]
    rows_csv = [["pmid", "pmcid", "compound_name", "field", "drugage_value", "paper_value", "source_cells"]]
    for (i, fld), (refs, srcs) in sorted(fixes.items()):
        g = gold[i]
        col = "avg_lifespan_change_percent" if fld == "avg" else "max_lifespan_change_percent"
        rows_csv.append([g["pubmed_id"], g["pmcid"], g["compound_name"], fld, g[col],
                         " / ".join("%g" % v for v in refs), " ".join(srcs)])
    for name, d in CONDS:
        rows, ov, extra, up, down = scored[name], {}, [], 0, 0
        for (i, fld), (refs, _) in fixes.items():
            new = ok_against(gold[i], load_exps(os.path.join(RUNS, d), gold[i]["pmcid"]), fld, refs, rows[i]["indistinct"])
            if rows[i][fld].get("scored"):
                old = ok(rows[i][fld])
                ov[(i, fld)] = new
                up += new and not old
                down += old and not new
            else:
                extra.append((rows[i]["pmcid"], new))
        t = gap_ci(cells(rows, NUM, ov) + extra, cells(rows, CAT))
        out.append("| %s | %d | %d | %d | %d | %s |" % (name, len(ov) + len(extra), len(extra), up, down, fmt_gap(t)))
    return out, rows_csv


def entry_split(scored):
    out = ["", "## 6. Entry found or not", "",
           "An entry is found when some agent row matches its compound, species, dose and sex. Numeric fields are "
           "aligned on exactly these keys, and species is aligned on compound, dose and sex, so a found entry has "
           "its species right by construction. The categorical score therefore mostly measures finding the entry.", "",
           "| condition | entries found | numeric, found entries | categorical, found entries | numeric, all | categorical, all |",
           "|---|---|---|---|---|---|"]
    acc = lambda xs: 100 * sum(v for _, v in xs) / len(xs) if xs else float("nan")
    for name, _ in CONDS:
        rows = scored[name]
        f = [r for r in rows if r["entry_found"]]
        out.append("| %s | %d/%d (%.0f%%) | %.0f%% (n %d) | %.0f%% (n %d) | %.0f%% | %.0f%% |" % (
            name, len(f), len(rows), 100 * len(f) / len(rows), acc(cells(f, NUM)), len(cells(f, NUM)),
            acc(cells(f, CAT)), len(cells(f, CAT)), acc(cells(rows, NUM)), acc(cells(rows, CAT))))
    return out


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

    out += symmetry(gold, scored)
    sec5, rows_csv = corrected(gold, scored)
    out += sec5
    out += entry_split(scored)

    text = "\n".join(out) + "\n"
    print(text)
    if "--out" in sys.argv:
        path = sys.argv[sys.argv.index("--out") + 1]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(text)
        import csv
        with open(os.path.join(os.path.dirname(path), "corrected_gold.csv"), "w", newline="") as fh:
            csv.writer(fh).writerows(rows_csv)


if __name__ == "__main__":
    main()
