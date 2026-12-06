"""Prefill the entry-level labeling sheet: DrugAge entries that a condition did not find (annotation/ENTRY_GUIDE.md).

An entry is found when some agent row matches its compound, species, dose and sex (the same keys the numeric
fields are aligned on; scripts/exploratory_gap.py section 6). For every entry not found in a condition this writes
one row with what the program can tell on its own:

- timeout: the condition timed out on this paper
- has_output: the agent submitted any rows for this paper
- compound_rows: how many agent rows match the compound name
- species_ok / dosage_ok / sex_ok: among those rows, does any match this key on its own (blank = key not used)
- failed_on: the first key, in alignment order species -> dosage -> sex, at which no row is left
- agent_rows: dose | sex | strain of the compound rows, to look at first
- empty label columns: paper_has, agent_has, cause, sub, note

Usage: python scripts/entry_prefill.py [--out annotation/entry_prefill.csv]
Read-only on runs and gold; does not change any frozen result.
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")
CONDS = [("FT0", "sample_v3_clean"), ("FT", "sample_ft"), ("NAV", "sample_nav")]
KEYS = ["species", "dosage", "sex"]


def load(run_dir, pmcid):
    f = os.path.join(run_dir, pmcid + ".json")
    if not os.path.exists(f):
        return None, True
    d = json.load(open(f))
    timeout = bool(d.get("timed_out") or (d.get("agent") or {}).get("timed_out"))
    return d.get("experiments") or [], timeout


def diagnose(g, exps):
    rows = [e for e in exps if E.compound_match(g["compound_name"], e.get("compound"))]
    ok, left, failed = {}, rows, ""
    for k in KEYS:
        if not E.constrains(g, k) or not rows:
            ok[k] = ""
            continue
        ok[k] = "yes" if any(E.KEYS[k](g, e) for e in rows) else "no"
        if left and not failed:
            left = [e for e in left if E.KEYS[k](g, e)]
            if not left:
                failed = k
    if exps and not rows:
        failed = "compound"
    shown = sorted({"%s | %s | %s" % (str(e.get("dosage"))[:40], e.get("sex"), str(e.get("strain"))[:30]) for e in rows})
    return len(rows), ok, failed, " ;; ".join(shown[:8])


def main():
    gold = E.load_gold(os.path.join(ROOT, "data", "sample150.csv"))
    out = []
    for name, d in CONDS:
        scored = E.evaluate(gold, os.path.join(RUNS, d))
        for i, g in enumerate(gold):
            if scored[i]["entry_found"]:
                continue
            exps, timeout = load(os.path.join(RUNS, d), g["pmcid"])
            exps = exps or []
            n, ok, failed, shown = diagnose(g, exps)
            out.append({"sample_row": i, "condition": name, "pmid": g["pubmed_id"], "pmcid": g["pmcid"],
                        "compound": g["compound_name"], "species": g["species"], "strain": g["strain"],
                        "dosage": g["dosage"], "sex": g["gender"], "timeout": "yes" if timeout else "no",
                        "has_output": "yes" if exps else "no", "compound_rows": n,
                        "species_ok": ok["species"], "dosage_ok": ok["dosage"], "sex_ok": ok["sex"],
                        "failed_on": failed if exps else "no output", "agent_rows": shown,
                        "paper_has": "", "agent_has": "", "cause": "1 没交" if timeout and not exps else "",
                        "sub": "", "note": ""})
    entries = {}
    for r in out:
        entries.setdefault(r["sample_row"], set()).add(r["condition"])
    print("%d entries not found in at least one condition; %d in all three" % (
        len(entries), sum(len(v) == 3 for v in entries.values())))
    for name, _ in CONDS:
        rs = [r for r in out if r["condition"] == name]
        to = sum(r["timeout"] == "yes" and r["has_output"] == "no" for r in rs)
        by = {}
        for r in rs:
            if r["has_output"] == "yes":
                by[r["failed_on"]] = by.get(r["failed_on"], 0) + 1
        print("%s: %d not found, %d with no output after a timeout, to label %d; failed on %s" % (
            name, len(rs), to, len(rs) - to, by))
    if "--out" in sys.argv:
        path = sys.argv[sys.argv.index("--out") + 1]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(out)
        print("wrote %d rows to %s" % (len(out), path))


if __name__ == "__main__":
    main()
