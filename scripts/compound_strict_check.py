"""Exploratory (after the frozen scoring): how much does the lenient compound match move the test scores?

The frozen rule (EVAL_RULES 4) drops single-character tokens and lets 6+ letter tokens differ by a typo, so
"3-methylxanthine" matches "1,7-dimethylxanthine" and a single drug matches "drug + other drug". This rescores
FT0, FT and NAV with a stricter match (locants kept, no typo tolerance, combinations and "monomer of" rejected)
and lists every cell whose primary result changes. The stricter rule has its own misses (gold typos such as
"Pomegrenate", abbreviations such as EGCG), so read the changed cells, not only the totals.

Usage: python scripts/compound_strict_check.py [--out analysis/exploratory/compound_strict.md]
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
RUNS = [("FT0", "sample_v3_clean"), ("FT", "sample_ft"), ("NAV", "sample_nav")]
FIELDS = ["compound", "species", "avg", "max"]
COMBO = re.compile(r"\+|\bcombination\b|\bmonomer of\b|\bwith\b|\band\b", re.I)


def _toks(s):
    return {t for t in E.norm(s).split() if t not in E.STOP and not (len(t) == 1 and t.isalpha() and t not in E.ROMAN)}


def strict_match(gold, pred):
    pred = pred or ""
    if COMBO.search(re.sub(r"\(.*?\)", "", pred)):
        return False
    g, outside, full = _toks(gold), _toks(re.sub(r"\(.*?\)", " ", pred)), _toks(pred)
    p = outside or full
    return bool(g) and bool(p) and (g <= p or p <= g or g <= full)


def ok(cell):
    return cell.get("primary", cell["status"] == "correct")


def main():
    gold = E.load_gold(os.path.join(ROOT, "data", "sample150.csv"))
    lenient = E.compound_match
    scored = {}
    for name, fn in (("frozen", lenient), ("strict", strict_match)):
        E.compound_match = fn
        for cond, run in RUNS:
            scored[name, cond] = E.evaluate(gold, os.path.join(ROOT, "runs", "claude-sonnet-5", run))
    E.compound_match = lenient

    lines = ["# Lenient vs strict compound match (exploratory)", "",
             "Primary agreement on the 150 test entries; avg and max use the primary pick, the others the frozen rule.", "",
             "| condition | rule | " + " | ".join(FIELDS) + " |", "|---|---|" + "---|" * len(FIELDS)]
    for cond, _ in RUNS:
        for name in ("frozen", "strict"):
            cells = []
            for f in FIELDS:
                r, n = E.rate(scored[name, cond], f, "primary" if f in ("avg", "max") else "lower")
                cells.append("%.1f%% (n=%d)" % (100 * r, n))
            lines.append("| %s | %s | %s |" % (cond, name, " | ".join(cells)))
    lines += ["", "Cells whose primary result changes:", "", "| condition | field | compound | frozen | strict |", "|---|---|---|---|---|"]
    for cond, _ in RUNS:
        for a, b in zip(scored["frozen", cond], scored["strict", cond]):
            for f in FIELDS:
                if a[f].get("scored") and ok(a[f]) != ok(b[f]):
                    lines.append("| %s | %s | %s | %s | %s |" % (cond, f, a["compound_name"], a[f]["status"], b[f]["status"]))
    text = "\n".join(lines) + "\n"
    if "--out" in sys.argv:
        open(sys.argv[sys.argv.index("--out") + 1], "w").write(text)
    print(text)


if __name__ == "__main__":
    main()
