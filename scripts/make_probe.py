"""Sensitivity probe (ANALYSIS_PLAN.md section 6): edit the one place a gold lifespan value is printed, then check
whether the agent reports the edited value. Built from the gold and the paper only, before any agent run.

Candidates: strata layer A or B (verbatim, on a line or table that names the compound) and the number occurs
exactly once in the paper, so the agent cannot read the unedited value anywhere else. One field per paper
(avg before max). The value moves 5 points further from zero, keeping its decimals: 13.31 -> 18.31, -1.29 -> -6.29.

Usage: python scripts/make_probe.py <gold csv>
  -> data/inputs_probe/<PMCID>.md (edited papers) and data/<name>_probe.csv (what was changed, expected value)
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import annotate as A  # noqa: E402
import evaluate as E  # noqa: E402
import run_agent as R  # noqa: E402
import strata as S  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
SHIFT = 5.0
COLS = ["row_id", "pmcid", "compound_name", "field", "gold", "probe_value", "label", "line_before", "line_after"]


def shifted(value):
    dec = len(value.split(".")[1])
    v = float(value.replace("−", "-"))
    return "%.*f" % (dec, v + SHIFT if v >= 0 else v - SHIFT)


def edit_line(line, value, new):
    """Replace the one printed token equal to `value` (at its precision) after the source label."""
    v, dec = float(value), len(value.split(".")[1])
    head, rest = (line[:line.index("]") + 1], line[line.index("]") + 1:]) if line.startswith("[") else ("", line)
    for m in A.NUMRE.finditer(rest):
        tok = m.group().replace("−", "-").replace("–", "-")
        if "." in tok and len(tok.split(".")[1]) == dec and abs(abs(float(tok)) - abs(v)) < 1e-9:
            raw = m.group()
            printed = (raw[0] + new.lstrip("-")) if raw[0] in "-−–" else new.lstrip("-")  # keep the paper's sign style
            return head + rest[:m.start()] + printed + rest[m.end():]
    return None


def build(gold, strata):
    by_paper = {}
    for r in strata:
        if r["layer"] in ("A", "B") and r["occurrences"] == "1":
            by_paper.setdefault(r["pmcid"], []).append(r)
    out = []
    for pmcid, rows in sorted(by_paper.items()):
        r = sorted(rows, key=lambda x: x["field"] != "avg")[0]
        doc = R.paper_text(pmcid)
        lines = doc.split("\n")
        tol = 0.5 * 10 ** -len(r["gold"].split(".")[1]) + 1e-9
        idx = [i for i, l in enumerate(lines) if S.matches(l, float(r["gold"]), tol)]
        if len(idx) != 1:
            continue
        new = shifted(r["gold"])
        after = edit_line(lines[idx[0]], r["gold"], new)
        if after is None:
            continue
        before = lines[idx[0]]
        lines[idx[0]] = after
        os.makedirs(os.path.join(ROOT, "data", "inputs_probe"), exist_ok=True)
        with open(os.path.join(ROOT, "data", "inputs_probe", pmcid + ".md"), "w") as fh:
            fh.write("\n".join(lines))
        out.append({"row_id": r["row_id"], "pmcid": pmcid, "compound_name": r["compound_name"], "field": r["field"],
                    "gold": r["gold"], "probe_value": new, "label": r["where"],
                    "line_before": " ".join(before.split())[:400], "line_after": " ".join(after.split())[:400]})
    return out


if __name__ == "__main__":
    gold_path = sys.argv[1]
    name = os.path.splitext(os.path.basename(gold_path))[0]
    strata = list(csv.DictReader(open(os.path.join(ROOT, "data", name + "_strata.csv"))))
    rows = build(E.load_gold(gold_path), strata)
    path = os.path.join(ROOT, "data", name + "_probe.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(os.path.relpath(path, ROOT), len(rows), "probed papers")
