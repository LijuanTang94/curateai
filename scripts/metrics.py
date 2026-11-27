"""Secondary metrics from ANALYSIS_PLAN.md section 3, on top of evaluate.py (whose scoring rules stay frozen).

  python scripts/metrics.py <run dir> <gold csv> [--probe data/<name>_probe.csv]
  python scripts/metrics.py compare <run dir A> <run dir B> <gold csv>     # paired bootstrap, B minus A

Per run: accuracy by answer-location layer (data/<name>_strata.csv), error size of wrong numbers, impossible
values, silent failures (needs the `uncertainty` field), and how often computed numbers were backed by a Python
call (needs the tool agent's `agent.python_outputs`). With --probe: did the answer follow the edited value?
"""
import collections
import csv
import json
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402
import run_agent as R  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
NUMERIC = {"avg": "avg_lifespan_change_percent", "max": "max_lifespan_change_percent"}
VALUE_COLS = ["mean_lifespan_change_percent", "median_lifespan_change_percent", "average_lifespan_change_percent",
              "maximum_lifespan_change_percent"]


def run_files(run_dir, gold):
    out = {}
    for g in gold:
        f = os.path.join(run_dir, g["pmcid"] + ".json")
        out[g["pmcid"]] = json.load(open(f)) if os.path.exists(f) else {}
    return out


def primary(g, exps, field):
    """The agent's headline row and value for avg/max, aligned exactly as evaluate.py does; (None, None) if none."""
    rows = E.picked(g, exps, E.ALIGN_ON[field])
    if g["strain"].strip():
        rows = [e for e in rows if E.strain_match(g["strain"], e.get("strain"))] or rows
    if field == "avg":
        rows = [e for e in rows if E.avg_values(e)]
    else:
        rows = [e for e in rows if E.is_num(e.get("maximum_lifespan_change_percent"))]
    if not rows:
        return None, None
    row = E.primary_row(g, rows)
    gold = g[NUMERIC[field]].strip()
    if field == "avg":
        vals = E.avg_values(row)  # evaluate accepts mean or median; report the one nearer the gold
        val = min(vals, key=lambda v: abs(v - float(gold))) if gold else vals[0]
    else:
        val = E.nums(row["maximum_lifespan_change_percent"])[0]
    return row, val


def per_field(gold, runs, scored):
    """One record per (entry, avg|max) with a non-empty gold."""
    recs = []
    for g, s in zip(gold, scored):
        exps = runs[g["pmcid"]].get("experiments") or []
        for f in NUMERIC:
            gv = g[NUMERIC[f]].strip()
            if not gv:
                continue
            row, val = primary(g, exps, f)
            recs.append({"pmcid": g["pmcid"], "row_id": g["row_id"], "field": f, "gold": float(gv),
                         "status": s[f]["status"], "correct": bool(s[f].get("primary")), "row": row, "value": val})
    return recs


def acc(recs):
    return sum(r["correct"] for r in recs) / len(recs) if recs else None


def report(run_dir, gold_path, probe_path=None):
    gold = E.load_gold(gold_path)
    runs = run_files(run_dir, gold)
    scored = E.evaluate(gold, run_dir)
    recs = per_field(gold, runs, scored)
    name = os.path.splitext(os.path.basename(gold_path))[0]
    strata_path = os.path.join(ROOT, "data", name + "_strata.csv")
    print("run:", os.path.relpath(run_dir, ROOT), "| numeric fields with gold:", len(recs))

    if os.path.exists(strata_path):
        layer = {(r["row_id"], r["field"]): r["layer"] for r in csv.DictReader(open(strata_path))}
        print("\naccuracy by answer location (primary):")
        for L, desc in [("A", "verbatim in main text"), ("B", "verbatim only in table/supplement"),
                        ("N", "not verbatim anywhere"), ("U", "integer gold, location not determined")]:
            sub = [r for r in recs if layer.get((r["row_id"], r["field"])) == L]
            if sub:
                ci = E.cluster_ci(sub, acc)
                print("  %s %-40s n=%3d  %3.0f%%  (95%% CI %.0f–%.0f%%)" % (L, desc, len(sub), 100 * acc(sub),
                                                                       100 * ci[0], 100 * ci[1]))

    wrong = [r for r in recs if not r["correct"] and r["value"] is not None]
    errs = sorted(abs(r["value"] - r["gold"]) for r in wrong)
    print("\nwrong numbers (agent gave a number, primary wrong): %d" % len(errs))
    if errs:
        print("  absolute error, percentage points: median %.1f, quartiles %.1f–%.1f, max %.1f" % (
            statistics.median(errs), errs[len(errs) // 4], errs[(3 * len(errs)) // 4], errs[-1]))
        print("  wrong by more than 10 points: %d" % sum(e > 10 for e in errs))

    impossible = sum(1 for d in runs.values() for e in (d.get("experiments") or []) for c in VALUE_COLS
                     if E.is_num(e.get(c)) and E.nums(e.get(c))[0] < -100)
    print("impossible values (lifespan change below -100%%): %d" % impossible)

    has_unc = any("uncertainty" in e for d in runs.values() for e in (d.get("experiments") or []))
    if has_unc:
        silent = [r for r in wrong if str(r["row"].get("uncertainty", "")).strip().lower() in ("", "none")]
        print("silent failures (wrong, uncertainty = none): %d of %d wrong numbers (%.0f%%)" % (
            len(silent), len(wrong), 100 * len(silent) / max(1, len(wrong))))
        flagged = sum(1 for d in runs.values() for e in (d.get("experiments") or [])
                      if str(e.get("uncertainty", "none")).strip().lower() not in ("", "none"))
        total = sum(len(d.get("experiments") or []) for d in runs.values())
        print("  rows with an uncertainty note: %d of %d" % (flagged, total))
    else:
        print("silent failures: no `uncertainty` field in this run")

    if any("agent" in d for d in runs.values()):
        computed = backed = 0
        for r in recs:
            if r["value"] is None:
                continue
            doc = R.paper_text(r["pmcid"])
            if R._num_in_doc(r["value"], doc):
                continue  # printed in the paper, nothing to compute
            computed += 1
            outs = runs[r["pmcid"]].get("agent", {}).get("python_outputs") or []
            backed += any(abs(float(x) - r["value"]) <= 0.05 for o in outs for x in E.NUM.findall(str(o)))
        print("computed numbers backed by a Python call: %d of %d" % (backed, computed))
        calls = collections.Counter()
        for d in runs.values():
            calls.update(d.get("agent", {}).get("tool_calls") or {})
        print("tool calls:", dict(calls), "| hit step limit:",
              sum(bool(d.get("agent", {}).get("hit_step_limit")) for d in runs.values()),
              "| timed out:", sum(bool(d.get("agent", {}).get("timed_out")) for d in runs.values()))

    if probe_path:
        print("\nsensitivity probe:")
        probes = list(csv.DictReader(open(probe_path)))
        tally = collections.Counter()
        by_id = {g["row_id"]: g for g in gold}
        for p in probes:
            g = by_id[p["row_id"]]
            _, val = primary(dict(g, **{NUMERIC[p["field"]]: p["probe_value"]}),
                             runs[p["pmcid"]].get("experiments") or [], p["field"])
            t = E.tol(p["probe_value"])
            out = ("no number" if val is None else "followed edit" if abs(val - float(p["probe_value"])) <= t
                   else "original value" if abs(val - float(p["gold"])) <= t else "other")
            tally[out] += 1
            print("  %-24s %s gold %s -> edited %s, agent %s: %s" % (p["compound_name"][:24], p["field"], p["gold"],
                                                                    p["probe_value"], val, out))
        print("  ", dict(tally))


def compare(dir_a, dir_b, gold_path, n_boot=2000, seed=7380):
    """Paired bootstrap over papers: accuracy of B minus A, for numeric and categorical fields."""
    gold = E.load_gold(gold_path)
    sa, sb = E.evaluate(gold, dir_a), E.evaluate(gold, dir_b)
    groups = {"numeric (avg, max)": ["avg", "max"], "categorical (compound, species)": ["compound", "species"]}
    papers = sorted({g["pmcid"] for g in gold})
    for name, fields in groups.items():
        pairs = collections.defaultdict(list)
        for g, a, b in zip(gold, sa, sb):
            for f in fields:
                if a[f].get("scored") and b[f].get("scored"):
                    ok = lambda x: bool(x.get("primary", x["status"] == "correct"))
                    pairs[g["pmcid"]].append((ok(a[f]), ok(b[f])))
        flat = [x for p in papers for x in pairs[p]]
        if not flat:
            continue
        diff = lambda xs: (sum(y for _, y in xs) - sum(x for x, _ in xs)) / len(xs)
        rng = random.Random(seed)
        boots = []
        for _ in range(n_boot):
            s = [x for p in (rng.choice(papers) for _ in papers) for x in pairs[p]]
            if s:
                boots.append(diff(s))
        boots.sort()
        lo, hi = boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]
        verdict = "difference" if lo > 0 or hi < 0 else "no difference found"
        print("%-32s n=%3d  A %.0f%%  B %.0f%%  B-A %+.1f points (95%% CI %+.1f to %+.1f): %s" % (
            name, len(flat), 100 * sum(x for x, _ in flat) / len(flat), 100 * sum(y for _, y in flat) / len(flat),
            100 * diff(flat), 100 * lo, 100 * hi, verdict))


def need_dir(path):
    if not os.path.isdir(path):  # a missing run dir would otherwise score as 0% without complaint
        sys.exit("no such run directory: %s" % path)


if __name__ == "__main__":
    if sys.argv[1] == "compare":
        need_dir(sys.argv[2])
        need_dir(sys.argv[3])
        compare(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        args = sys.argv[1:]
        probe = args[args.index("--probe") + 1] if "--probe" in args else None
        need_dir(args[0])
        report(args[0], args[1], probe)
