"""Numbers for the report's annotation paragraph, from exported bench labels (ANALYSIS_PLAN 9.1-9.3, 9.7).

Usage: python3 scripts/annotation_stats.py [--labels FINAL.json] [--a A.json --b B.json] [--audit AUDIT.json]
                                           [--no-accuracy] [--out report.md]
Defaults: final = annotation/labels/test_numeric99_final.json, a/b = the two annotators' exports,
audit = annotation/labels/test_audit20_final.json. Agreement is always computed on a/b (before discussion).
"""
import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import annotate as A  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
LAB = os.path.join(ROOT, "annotation", "labels")
CONDS = ["sample_v3_clean", "sample_ft", "sample_nav"]
COND_NAME = {"sample_v3_clean": "FT0", "sample_ft": "FT", "sample_nav": "NAV"}
TAGS = ["【缺附件】", "【表内两组数】", "【生存表推算】", "【数据库合并】", "【agent 合并】", "【输入错位】"]
COLS = ["category", "fault", "stage", "evidence", "gold_verifiable"]


def load_labels(path):
    rows = json.load(open(path))
    for r in rows:
        for c in COLS:
            r[c] = A.canon(c, r.get(c))
        r["note"] = r.get("note") or " ".join(r.get(k) or "" for k in ("note_lijuan", "note_yuemeng"))
    return {r["id"]: r for r in rows}


def meta(set_name):
    rows = json.load(open(os.path.join(ROOT, "annotation", "web", set_name + ".json")))
    return {r["id"]: r for r in (rows["rows"] if isinstance(rows, dict) else rows)}


def cell(row_id):
    """(gold index, field) from '<condition>-<pmid>-<index>-<field>'."""
    parts = row_id.split("-")
    return int(parts[-2]), parts[-1]


def zh_en(col, v):
    return "%s (%s)" % (v.split(" | ")[0], A.english(col, v)) if v and " | " in v else (v or "(blank)")


def table(title, counter, col, total=None, out=None):
    total = total or sum(counter.values())
    out.append("\n**%s** (n = %d)\n\n| label | n | share |\n|---|---|---|" % (title, total))
    for k, v in counter.most_common():
        out.append("| %s | %d | %.0f%% |" % (zh_en(col, k), v, 100 * v / total))


def gwet_ac1(a, b):
    """Gwet's AC1: chance agreement from the pooled category shares, stable when one category dominates."""
    n, cats = len(a), sorted(set(a) | set(b))
    if n == 0 or len(cats) < 2:
        return 1.0 if n else None
    po = sum(x == y for x, y in zip(a, b)) / n
    pi = [(a.count(c) + b.count(c)) / (2 * n) for c in cats]
    pe = sum(p * (1 - p) for p in pi) / (len(cats) - 1)
    return (po - pe) / (1 - pe)


def agreement(a, b, out):
    ids = [i for i in a if i in b]
    out.append("\n## Agreement (before discussion, n = %d)\n\n| field | n | agree | kappa | AC1 |\n|---|---|---|---|---|"
               % len(ids))
    for c in COLS:
        use = ids
        if c == "stage":
            use = [i for i in ids if a[i]["fault"] == b[i]["fault"] == A.AGENT]
        elif c == "evidence":
            use = [i for i in ids if A.EVIDENCE_NA not in (a[i][c], b[i][c])]
        x, y = [a[i][c] for i in use], [b[i][c] for i in use]
        k, g = A.cohen_kappa(x, y), gwet_ac1(x, y)
        out.append("| %s%s | %d | %d | %s | %s |" % (c, " (both fault = agent)" if c == "stage" else
                                                   " (rows with an agent number)" if c == "evidence" else "",
                                                   len(use), sum(p == q for p, q in zip(x, y)),
                                                   "%.2f" % k if k is not None else "-",
                                                   "%.2f" % g if g is not None else "-"))


def numeric99(L, M, out):
    rows = [dict(L[i], **{k: M[i][k] for k in ("condition", "field", "compound", "auto_status")}) for i in L if i in M]
    by_cond = collections.Counter(r["condition"] for r in rows)
    out.append("\n## test_numeric99 (%d rows, %d distinct cells)\n" % (len(rows), len({cell(r["id"]) for r in rows})))
    out.append("Rows by condition: " + ", ".join("%s %d" % (COND_NAME[c], by_cond[c]) for c in CONDS))
    table("Category", collections.Counter(r["category"] for r in rows), "category", out=out)
    table("Fault", collections.Counter(r["fault"] for r in rows), "fault", out=out)
    out.append("\n**Fault by condition**\n\n| fault | " + " | ".join(COND_NAME[c] for c in CONDS) + " |\n|---|---|---|---|")
    for f in A.FAULT:
        n = [sum(1 for r in rows if r["condition"] == c and r["fault"] == f) for c in CONDS]
        if any(n):
            out.append("| %s | %s |" % (zh_en("fault", f), " | ".join(
                "%d / %d (%.0f%%)" % (x, by_cond[c], 100 * x / by_cond[c]) for x, c in zip(n, CONDS))))
    ag = [r for r in rows if r["fault"] == A.AGENT]
    table("Failing step, rows with fault = agent", collections.Counter(r["stage"] for r in ag), "stage", out=out)
    for c in CONDS:
        sub = collections.Counter(r["stage"] for r in ag if r["condition"] == c)
        out.append("- %s: %s" % (COND_NAME[c], ", ".join("%s %d" % (A.english("stage", k), v)
                                                          for k, v in sub.most_common()) or "none"))
    ev = [r for r in rows if r["evidence"] != A.EVIDENCE_NA]
    table("Evidence, rows where the agent gave a number", collections.Counter(r["evidence"] for r in ev), "evidence",
          out=out)
    for c in CONDS:
        sub = [r for r in ev if r["condition"] == c]
        sup = sum(r["evidence"] == A.EVIDENCE[0] for r in sub)
        out.append("- %s: supported %d of %d" % (COND_NAME[c], sup, len(sub)))
    table("Gold verifiable", collections.Counter(r["gold_verifiable"] for r in rows), "gold_verifiable", out=out)
    out.append("\n**Note tags**\n")
    for t in TAGS:
        hit = [r for r in rows if t in r["note"]]
        if hit:
            out.append("- %s %d rows (%s)" % (t, len(hit), ", ".join(sorted({r["compound"] for r in hit}))))
    return rows


def accuracy_excluding(rows, out):
    """Primary numeric accuracy per condition with and without cells whose gold both annotators could not verify."""
    import evaluate as E
    gold = E.load_gold(os.path.join(ROOT, "data", "sample150.csv"))
    drop = {cell(r["id"]) for r in rows if r["gold_verifiable"] == A.VERIFIABLE[1]}
    out.append("\n## Numeric accuracy without unverifiable gold (%d cells excluded)\n" % len(drop))
    out.append("| condition | all cells | excluding unverifiable |\n|---|---|---|")
    for c in CONDS:
        ev = E.evaluate(gold, os.path.join(ROOT, "runs", "claude-sonnet-5", c))
        res = {"all": [0, 0], "kept": [0, 0]}
        for i, r in enumerate(ev):
            for f in ("avg", "max"):
                s = r[f]
                if not s.get("scored"):
                    continue
                ok = bool(s.get("primary", s["status"] == "correct"))
                for k in ("all", "kept") if (i, f) not in drop else ("all",):
                    res[k][0] += ok
                    res[k][1] += 1
        out.append("| %s | %d / %d (%.1f%%) | %d / %d (%.1f%%) |" % (
            COND_NAME[c], res["all"][0], res["all"][1], 100 * res["all"][0] / res["all"][1],
            res["kept"][0], res["kept"][1], 100 * res["kept"][0] / res["kept"][1]))


def audit(path, out):
    if not os.path.exists(path):
        return
    R = load_labels(path)
    ok = [r for r in R.values() if r["category"] == A.CATEGORIES[0] and r["evidence"] == A.EVIDENCE[0]
          and r["gold_verifiable"] == A.VERIFIABLE[0]]
    out.append("\n## test_audit20\n\nScored correct and confirmed (category 0, supported, gold verifiable): %d of %d"
               % (len(ok), len(R)))
    for r in R.values():
        if r not in ok:
            out.append("- row %s: %s / %s / %s" % (r.get("row"), zh_en("category", r["category"]),
                                                   zh_en("evidence", r["evidence"]),
                                                   zh_en("gold_verifiable", r["gold_verifiable"])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default=os.path.join(LAB, "test_numeric99_final.json"))
    ap.add_argument("--a", default=os.path.join(LAB, "test_numeric99_lijuan.json"))
    ap.add_argument("--b", default=os.path.join(LAB, "test_numeric99_yuemeng.json"))
    ap.add_argument("--audit", default=os.path.join(LAB, "test_audit20_final.json"))
    ap.add_argument("--no-accuracy", action="store_true", help="skip rescoring the three runs")
    ap.add_argument("--out")
    a = ap.parse_args()
    out = ["# Annotation numbers for the report", "", "Labels: `%s`" % os.path.relpath(a.labels, ROOT)]
    if os.path.exists(a.a) and os.path.exists(a.b):
        agreement(load_labels(a.a), load_labels(a.b), out)
    rows = numeric99(load_labels(a.labels), meta("test_numeric99"), out)
    if not a.no_accuracy:
        accuracy_excluding(rows, out)
    audit(a.audit, out)
    text = "\n".join(out) + "\n"
    print(text)
    if a.out:
        open(a.out, "w").write(text)


if __name__ == "__main__":
    main()
