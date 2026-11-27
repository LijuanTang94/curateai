"""Where does each lifespan gold value sit in the paper? Uses only the gold and the paper text, never agent output.

Layers (ANALYSIS_PLAN.md section 2), for avg and max separately:
  A  verbatim in the main text, on a paragraph that names the compound and a lifespan word
  B  verbatim only in a table, figure caption or supplementary file whose text names the compound and a lifespan word
  N  not verbatim anywhere: computed from other numbers, read from a figure, or a gold problem
  U  gold has no decimal (e.g. 12): such numbers turn up everywhere, so their place cannot be found automatically
  -  gold empty
An automatic "computable" layer was tried and dropped (2026-11-18): inside big tables two unrelated numbers
fit (a - b) / b * 100 by chance far too often. Whether a value is computable is judged by the annotators.

`occurrences` counts every place the gold number appears in the paper at its own precision, including lines that
do not name the compound; the sensitivity probe only edits values that occur exactly once.

Usage: python scripts/strata.py <gold csv>   -> data/<name>_strata.csv
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import annotate as A  # noqa: E402
import evaluate as E  # noqa: E402
import run_agent as R  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
FIELDS = {"avg": "avg_lifespan_change_percent", "max": "max_lifespan_change_percent"}
COLS = ["row_id", "pmcid", "compound_name", "field", "gold", "layer", "where", "occurrences"]
CITATION = re.compile(r"\[\s*\d+(?:\s*[,–-]\s*\d+)*\s*\]")
LIFE = re.compile(r"life\s*span|lifespan|survival|longevity|life expectancy", re.I)


def kind(label):
    if label.startswith("Supplementary file"):
        return "supplementary"
    if label.startswith("Table") or " > table" in label or " > sheet" in label:
        return "table"
    if "caption" in label:
        return "caption"
    return "main"


def names_compound(text, compound):
    toks = [t for t in E.tokens(compound) if len(t) > 3]
    return bool(toks) and any(re.search(re.escape(t), text, re.I) for t in toks)


def body(line):
    """The line without its leading source label and without citation brackets like [17, 18]."""
    if line.startswith("[") and "]" in line:
        line = line[line.index("]") + 1:]
    return CITATION.sub(" ", line)


def matches(line, v, tol):
    return any(abs(abs(n) - abs(v)) <= tol for n in A._nums(body(line)))


def locate(doc_lines, value, compound):
    """(layer, where, occurrences) for one gold number."""
    v = float(value.replace("−", "-"))
    dec = len(value.split(".")[1]) if "." in value else 0
    tol = 0.5 * 10 ** -dec + 1e-9
    items = {}
    for label, line in doc_lines:
        items.setdefault(label, []).append(line)
    items = {k: "\n".join(x) for k, x in items.items()}
    hits = [(label, line) for label, line in doc_lines if matches(line, v, tol)]
    good = []
    for label, line in hits:
        k = kind(label)
        scope = line if k == "main" else items[label]
        if names_compound(scope, compound) and LIFE.search(scope):
            good.append((k, label))
    if any(k == "main" for k, _ in good):
        return "A", next(l for k, l in good if k == "main"), len(hits)
    if good:
        return "B", good[0][1], len(hits)
    return "N", "", len(hits)


def build(gold):
    out, cache = [], {}
    for g in gold:
        if g["pmcid"] not in cache:
            cache = {g["pmcid"]: A._labelled_lines(R.paper_text(g["pmcid"]))}
        lines = cache[g["pmcid"]]
        for f, col in FIELDS.items():
            gv = g[col].strip()
            row = {"row_id": g["row_id"], "pmcid": g["pmcid"], "compound_name": g["compound_name"], "field": f,
                   "gold": gv, "layer": "-", "where": "", "occurrences": ""}
            if gv and "." not in gv:
                row.update(layer="U")
            elif gv:
                layer, where, occ = locate(lines, gv, g["compound_name"])
                row.update(layer=layer, where=where, occurrences=occ)
            out.append(row)
    return out


if __name__ == "__main__":
    gold_path = sys.argv[1]
    rows = build(E.load_gold(gold_path))
    name = os.path.splitext(os.path.basename(gold_path))[0]
    path = os.path.join(ROOT, "data", name + "_strata.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    import collections
    print(os.path.relpath(path, ROOT), dict(sorted(collections.Counter((r["field"], r["layer"]) for r in rows).items())))
