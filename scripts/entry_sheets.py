"""Entry-level labeling sheets and agreement (annotation/ENTRY_GUIDE.md).

  python scripts/entry_sheets.py make  [--cond FT0]   one blank sheet per annotator, from annotation/entry_prefill.csv
  python scripts/entry_sheets.py agree [--cond FT0]   agreement of the two filled sheets -> annotation/entry_<cond>_agreement.md

Rows whose cause is pre-filled (1 没交, a timeout with no output) are left out of the sheets.
"""
import argparse
import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from annotate import cohen_kappa  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
ANN = os.path.join(ROOT, "annotation")
ANNOTATORS = ["lijuan", "yuemeng"]
RUN_DIRS = {"FT0": "sample_v3_clean", "FT": "sample_ft", "NAV": "sample_nav"}

CAUSES = ["2 agent 漏了", "3 agent 写错了条件", "4 数据库条件问题", "5 对齐规则问题", "6 输入问题", "7 说不清"]
SUBS = {"3": ["剂量", "性别", "品系", "写了 not reported"],
        "4": ["剂量", "性别", "品系", "原文找不到"],
        "5": ["名称", "剂量写法", "单位换算", "性别"],
        "6": ["缺附件", "截断", "错位", "只在图里"]}
LABELS = {"paper_has": ["有", "没有", "只在 agent 看不到的地方"],
          "agent_has": ["有", "没有"],
          "cause": CAUSES,
          "sub": list(dict.fromkeys(s for v in SUBS.values() for s in v))}
PREFILLED = ["id", "pmid", "paper_link", "local_files", "agent_output", "compound", "species", "strain", "dosage",
             "sex", "compound_rows", "species_ok", "dosage_ok", "sex_ok", "failed_on", "agent_rows"]
TO_FILL = list(LABELS) + ["note"]


def sheet_path(cond, who):
    return os.path.join(ANN, "entry_%s_%s.xlsx" % (cond.lower(), who))


def rows_to_label(cond):
    with open(os.path.join(ANN, "entry_prefill.csv"), encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["condition"] == cond and not r["cause"]]
    for r in rows:
        r["id"] = "%s-%s" % (cond, r["sample_row"])
        r["paper_link"] = "https://pmc.ncbi.nlm.nih.gov/articles/%s/" % r["pmcid"]
        r["local_files"] = "data/inputs/%s.md ; data/supp/%s/" % (r["pmcid"], r["pmcid"])
        r["agent_output"] = "runs/claude-sonnet-5/%s/%s.json" % (RUN_DIRS[cond], r["pmcid"])
    return rows


def write_sheet(rows, path, who, cond):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = Workbook()
    ws = wb.active
    ws.title = "annotate"
    cols = PREFILLED + TO_FILL
    ws.append(cols)
    for r in rows:
        ws.append([r.get(c, "") for c in cols])
    lists = wb.create_sheet("lists")
    for j, (name, opts) in enumerate(LABELS.items(), start=1):
        lists.cell(1, j, name)
        for k, o in enumerate(opts, start=2):
            lists.cell(k, j, o)
        letter = lists.cell(1, j).column_letter
        dv = DataValidation(type="list", formula1="=lists!$%s$2:$%s$%d" % (letter, letter, len(opts) + 1),
                            allow_blank=True)
        ws.add_data_validation(dv)
        col = ws.cell(1, cols.index(name) + 1).column_letter
        dv.add("%s2:%s%d" % (col, col, len(rows) + 1))
    widths = {"id": 10, "paper_link": 22, "local_files": 24, "agent_output": 30, "compound": 22, "dosage": 18,
              "failed_on": 10, "agent_rows": 50, "paper_has": 16, "agent_has": 10, "cause": 22, "sub": 14,
              "note": 50}
    fill = PatternFill("solid", fgColor="FFF2CC")
    for j, c in enumerate(cols, start=1):
        ws.column_dimensions[ws.cell(1, j).column_letter].width = widths.get(c, 11)
        ws.cell(1, j).font = Font(bold=True)
        if c in TO_FILL:
            ws.cell(1, j).fill = fill
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        link = row[cols.index("paper_link")]
        link.hyperlink = link.value
    ws.freeze_panes = "G2"
    info = wb.create_sheet("README")
    for line in ["标注人 Annotator: %s；条件 Condition: %s；%d 行" % (who, cond, len(rows)),
                 "只填黄色的列：paper_has、agent_has、cause、sub 用下拉，note 自由写。规则见 annotation/ENTRY_GUIDE.md 第 2–6 节。",
                 "按第 3 节的顺序问，停在第一个“是”。几项原因不同时按 3 > 4 > 5 取一个，其余写进 note。",
                 "sub 只在 cause 是 3、4、5、6 时填，要选这个 cause 底下的选项（第 4 节），程序算一致性时会检查。",
                 "note 开头加第 6 节的标记，例如【数据库条件】【缺附件】。",
                 "failed_on 和 *_ok 列是程序的线索，不是答案；agent_output 是 agent 这一条件的完整输出。",
                 "标完之前不要和另一位标注人讨论，也不要看对方的表格。",
                 "Fill only the yellow columns; rules in annotation/ENTRY_GUIDE.md. Do not compare with the other "
                 "annotator before both sheets are done."]:
        info.append([line])
    wb.save(path)


def read_sheet(path):
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True)["annotate"]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    out = {}
    for r in it:
        if r[0]:
            d = dict(zip(head, r))
            out[d["id"]] = {k: (str(v).strip() if v is not None else "") for k, v in d.items()}
    return out


def problems(r):
    cause, sub = r["cause"][:1], r["sub"]
    if not r["cause"]:
        return []
    out = []
    if cause in SUBS and not sub:
        out.append("cause %s needs a sub" % cause)
    elif cause in SUBS and sub not in SUBS[cause]:
        out.append("sub %s is not an option under cause %s" % (sub, cause))
    elif cause not in SUBS and sub:
        out.append("cause %s takes no sub" % cause)
    if cause == "2" and r["agent_has"] == "有":
        out.append("cause 2 but agent_has = 有")
    if cause == "6" and r["paper_has"] and r["paper_has"] != "只在 agent 看不到的地方":
        out.append("cause 6 but paper_has = %s" % r["paper_has"])
    return out


def read_labels(cond, who):
    """The web bench export annotation/labels/entry_<cond>_<who>.json if it exists, else the xlsx sheet."""
    import json
    path = os.path.join(ANN, "labels", "entry_%s_%s.json" % (cond.lower(), who))
    if not os.path.exists(path):
        return read_sheet(sheet_path(cond, who))
    rows = {r["id"]: r for r in rows_to_label(cond)}
    out = {}
    for d in json.load(open(path, encoding="utf-8")):
        lab = d.get("data", d)
        out[d["id"]] = {"compound": rows.get(d["id"], {}).get("compound", ""),
                        **{k: str(lab.get(k) or "").strip() for k in TO_FILL}}
    return out


def agree(cond):
    S = {w: read_labels(cond, w) for w in ANNOTATORS}
    a, b = (S[w] for w in ANNOTATORS)
    ids = [i for i in a if i in b]
    lines = ["# entry_%s：两人条目标注的一致性和分歧" % cond.lower(), "",
             "由 `annotation/labels/entry_%s_{lijuan,yuemeng}.json`（标注台导出；没有导出时读 xlsx）算出（`python scripts/entry_sheets.py agree --cond %s`），"
             "κ 用 `annotate.cohen_kappa`。sub 只算两人 cause 相同、且 cause 是 3–6 的行。" % (cond.lower(), cond), "",
             "| 字段 | n | 一致 | κ | 未填 |", "|---|---|---|---|---|"]
    diffs = collections.defaultdict(list)
    for col in LABELS:
        use = ids
        if col == "sub":
            use = [i for i in ids if a[i]["cause"] == b[i]["cause"] and a[i]["cause"][:1] in SUBS]
        pairs = [(a[i][col], b[i][col], i) for i in use if a[i][col] and b[i][col]]
        k = cohen_kappa([x for x, _, _ in pairs], [y for _, y, _ in pairs])
        n_agree = sum(x == y for x, y, _ in pairs)
        unfilled = len(use) - len(pairs)
        lines.append("| %s | %d | %d/%d | %s | %d |" % (col, len(pairs), n_agree, len(pairs),
                                                       "%.2f" % k if k is not None else "—", unfilled))
        for x, y, i in pairs:
            if x != y:
                diffs[i].append("%s: %s ↔ %s" % (col, x, y))
    for w in ANNOTATORS:
        counts = collections.Counter(r["cause"] for r in S[w].values() if r["cause"])
        lines += ["", "%s 的 cause 分布：%s" % (w, "，".join("%s %d" % kv for kv in sorted(counts.items())) or "（未填）")]
    bad = [(w, i, p) for w in ANNOTATORS for i, r in S[w].items() for p in problems(r)]
    if bad:
        lines += ["", "## 先改这些（cause 和 sub、paper_has、agent_has 不一致）", "", "| 标注人 | 行 | 问题 |", "|---|---|---|"]
        lines += ["| %s | %s | %s |" % t for t in bad]
    lines += ["", "## 逐行分歧（Lijuan ↔ Yuemeng）", "", "共 %d 行至少一个字段不同。" % len(diffs), "",
              "| 行 | 化合物 | 分歧 |", "|---|---|---|"]
    lines += ["| %s | %s | %s |" % (i, a[i]["compound"], "；".join(d)) for i, d in diffs.items()]
    out = os.path.join(ANN, "entry_%s_agreement.md" % cond.lower())
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[4:4 + 2 + len(LABELS)]))
    print("%d rows disagree, %d consistency problems -> %s" % (len(diffs), len(bad), out))


def _clip(s, n):
    s = "" if s is None else str(s)
    return s if len(s) <= n else s[:n] + "…"


def ft0_reference():
    """FT0's paper-side answer per sample_row, from both annotators' exports, which must agree."""
    import json
    by = {}
    for w in ANNOTATORS:
        path = os.path.join(ANN, "labels", "entry_ft0_%s.json" % w)
        by[w] = {d["id"].split("-", 1)[1]: d.get("data", d) for d in json.load(open(path, encoding="utf-8"))}
    a, b = (by[w] for w in ANNOTATORS)
    keys = ["paper_has", "cause", "sub"]
    diff = [k for k in a if [a[k].get(x) for x in keys] != [b.get(k, {}).get(x) for x in keys]
            or (a[k].get("a") or {}).get("q2") != (b.get(k, {}).get("a") or {}).get("q2")]
    if diff:
        sys.exit("FT0 labels differ between annotators on %s; settle them before building FT/NAV" % diff)
    return {k: {"paper_has": v["paper_has"], "cause": v["cause"], "sub": v["sub"], "note": v.get("note", ""),
                "q2": (v.get("a") or {}).get("q2", ""), "q6": (v.get("a") or {}).get("q6", "")} for k, v in a.items()}


def write_web(cond):
    """annotation/web/entry_<cond>.json for the guided page (annotation/web/entry.html)."""
    import json
    import evaluate as E
    gold = E.load_gold(os.path.join(ROOT, "data", "sample150.csv"))
    found = {i: r["entry_found"] for i, r in enumerate(
        E.evaluate(gold, os.path.join(ROOT, "runs", "claude-sonnet-5", RUN_DIRS[cond])))}
    web = os.path.join(ANN, "web")
    num = json.load(open(os.path.join(web, "test_numeric99.json"), encoding="utf-8"))
    final = {r["id"]: r for r in json.load(open(os.path.join(ANN, "labels", "test_numeric99_final.json"), encoding="utf-8"))}
    ft0 = ft0_reference() if cond != "FT0" else {}
    out = []
    for r in rows_to_label(cond):
        i = int(r["sample_row"])
        d = json.load(open(os.path.join(ROOT, r["agent_output"]), encoding="utf-8"))
        agent = []
        for e in d.get("experiments") or []:
            agent.append({"match": bool(E.compound_match(r["compound"], e.get("compound"))),
                          **{k: _clip(e.get(k), 80) for k in ["compound", "species", "strain", "dosage", "sex"]},
                          "condition": _clip(e.get("condition"), 120),
                          "avg": "mean %s · median %s" % (e.get("mean_lifespan_change_percent"),
                                                          e.get("median_lifespan_change_percent")),
                          "max": str(e.get("maximum_lifespan_change_percent")),
                          "evidence": _clip(e.get("average_lifespan_evidence"), 240)})
        agent.sort(key=lambda a: not a["match"])
        sibs = [{"row": j, "compound": g["compound_name"], "dosage": g["dosage"], "sex": g["gender"],
                 "strain": g["strain"], "found": found[j]} for j, g in enumerate(gold)
                if g["pmcid"] == r["pmcid"] and j != i]
        refs = []
        for n, x in enumerate(num, start=1):
            if x["pmid"] == r["pmid"]:
                f = final.get(x["id"], {})
                refs.append({"n": n, "compound": x["compound"], "field": x["field"],
                             "condition": x["condition"].replace("sample_", ""),
                             "category": (f.get("category") or "").split(" | ")[0],
                             "fault": f.get("fault", "")})
        out.append({k: r[k] for k in ["id", "sample_row", "pmid", "pmcid", "paper_link", "local_files", "agent_output",
                                      "compound", "species", "strain", "dosage", "sex", "compound_rows",
                                      "species_ok", "dosage_ok", "sex_ok", "failed_on"]}
                   | {"agent": agent, "siblings": sibs, "numeric99": refs}
                   | ({"ft0": ft0.get(r["sample_row"], {"found": True})} if cond != "FT0" else {}))
    order = {"dosage": 0, "sex": 1, "compound": 2}
    out.sort(key=lambda x: (order.get(x["failed_on"], 3), int(x["sample_row"])))
    path = os.path.join(web, "entry_%s.json" % cond.lower())
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"cond": cond, "options": {"cause": CAUSES, "sub": SUBS, **{k: LABELS[k] for k in ["paper_has", "agent_has"]}},
                   "rows": out}, f, ensure_ascii=False, separators=(",", ":"))
    print("web rows: %d -> %s" % (len(out), path))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["make", "web", "agree"])
    p.add_argument("--cond", default="FT0", choices=list(RUN_DIRS))
    args = p.parse_args()
    if args.cmd == "make":
        rows = rows_to_label(args.cond)
        for w in ANNOTATORS:
            path = sheet_path(args.cond, w)
            if os.path.exists(path):
                sys.exit("%s exists; not overwriting a sheet that may hold labels" % path)
            write_sheet(rows, path, w, args.cond)
            print("wrote %d rows to %s" % (len(rows), path))
    elif args.cmd == "web":
        write_web(args.cond)
    else:
        agree(args.cond)


if __name__ == "__main__":
    main()
