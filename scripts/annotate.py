"""Human error-taxonomy annotation: build identical sheets for two annotators, then measure agreement.

make|web <run dir>[,<run dir>...] <gold file> <name> [--numeric-wrong] [--rows N]  -> annotation/<name>_<annotator>.xlsx
                                         (web: annotation/web/<name>.json; --numeric-wrong: the 9.7 scope; --numeric-audit N: 9.2 kept in 9.7)
                                         (one per annotator; --rows keeps N rows spread over conditions, for practice)
kappa   <sheet A> <sheet B>           -> Cohen's kappa per label column + annotation/<name>_disagreements.csv
summary <adjudicated sheet> [--en]    -> distribution of final categories, fault and failure stage by field,
                                         and evidence by condition (--en prints English labels for figures)

Rows = every field the scorer did NOT mark correct, every gold-empty field where the agent gave a number,
plus an audit sample of fields scored correct (seed 7380) to check the scorer itself.
One run dir (practice sheets): 10% of that run's correct fields, as before.
Several run dirs (formal sheets, ANALYSIS_PLAN 9.1-9.2): one sheet for all conditions. The audit unit is a cell
(entry, field): 10% of the cells correct in any condition, topped up with the same seed to at least 20 number
cells; each sampled cell is shown once, under one condition picked at random among those that got it right.
Runs that timed out have no output and are left out (counted in ANALYSIS_PLAN 9.4 instead).
"""
import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402
import run_agent as R  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
ANNOTATORS = ["lijuan", "yuemeng"]
AUDIT_FRACTION = 0.10
MIN_NUMBER_AUDIT = 20  # ANALYSIS_PLAN 9.2
SEED = 7380

# Each option: (Chinese for annotators, short English for the repo, report and figures).
CATEGORY_OPTS = [
    ("0 无错误（自动判对是对的）", "0 No error"),
    ("1 gold 与论文不一致 / gold 核实不了", "1 Gold disagrees with paper / unverifiable"),
    ("2 gold 的实验条件没记录在数据库里", "2 Gold condition not recorded"),
    ("3 mean 和 median 混用", "3 Mean vs median mix-up"),
    ("4 答案只在图上", "4 Answer only in a figure"),
    ("5 漏了实验行", "5 Missed experiment row"),
    ("6 读表错误（行/列/单位/性别分组）", "6 Table misread (row/column/unit/sex)"),
    ("7 论文自身前后不一致", "7 Paper inconsistent with itself"),
    ("8 大规模筛选，化合物没找到", "8 Large screen, compound not found"),
    ("9 agent 报了区间而不是一个数", "9 Agent gave a range"),
    ("10 gold 格式问题（无单位比例/拼写/四舍五入）", "10 Gold formatting issue"),
    ("11 评分规则误判", "11 Scoring-rule error"),
    ("12 其他（写在备注里）", "12 Other (see note)"),
    ("13 论文没说是哪种统计量（mean/median/max）", "13 Paper does not say which statistic"),  # EVAL_RULES 8C
]
FAULT_OPTS = [("无（没有错误）", "None"), ("agent", "agent"), ("gold", "gold"),
              ("论文本身", "Paper"), ("评分规则", "Scoring rule"), ("说不清", "Unclear")]
# Only for fault = agent: the earliest step that went wrong, read in order 定位 → 读取 → 计算 → 报告.
STAGE_OPTS = [("不适用（不是 agent 的错）", "N/A (not an agent error)"),
              ("定位：没看有答案的地方", "Locate: did not look where the answer is"),
              ("读取：看对了地方，取错了数或条件", "Read: right place, wrong number or condition"),
              ("计算：取对了数，算错或没算", "Compute: right numbers, wrong or no calculation"),
              ("报告：编了数、报了区间或没弃答", "Report: invented a value, gave a range, or did not abstain"),
              ("说不清", "Unclear")]
VERIFIABLE_OPTS = [("能", "Yes"), ("不能", "No"), ("不确定", "Unsure")]
# ANALYSIS_PLAN 9.1: judged on the agent's primary row only, from the paper alone, before looking at the gold.
EVIDENCE_OPTS = [("原文支持：数和条件、统计量都对得上", "Supported"),
                 ("原文不支持", "Contradicted"),
                 ("判断不了：材料不够或含义不清", "Insufficient"),
                 ("不适用（不是 avg/max 行，或 agent 没给数）", "N/A")]


def _both(opts):
    return [zh if zh == en else "%s | %s" % (zh, en) for zh, en in opts]


CATEGORIES, FAULT, STAGE, VERIFIABLE, EVIDENCE = (_both(o) for o in (CATEGORY_OPTS, FAULT_OPTS, STAGE_OPTS,
                                                                     VERIFIABLE_OPTS, EVIDENCE_OPTS))
STAGE_NA = STAGE[0]
EVIDENCE_NA = EVIDENCE[-1]
AGENT = FAULT[1]
LABELS = {"category": CATEGORIES, "fault": FAULT, "stage": STAGE, "gold_verifiable": VERIFIABLE,
          "evidence": EVIDENCE}
OPTS = {"category": CATEGORY_OPTS, "fault": FAULT_OPTS, "stage": STAGE_OPTS, "gold_verifiable": VERIFIABLE_OPTS,
        "evidence": EVIDENCE_OPTS}


def canon(col, value):
    """Map a label to its current bilingual form, so sheets made before 2026-11-18 (Chinese only) still compare."""
    if not value or col not in OPTS:
        return value
    v = str(value).strip()
    for (zh, en), both in zip(OPTS[col], LABELS[col]):
        if v in (both, zh, en):
            return both
        if col == "category" and v.split(" ", 1)[0] == zh.split(" ", 1)[0]:
            return both
    return v


def english(col, value):
    for (zh, en), both in zip(OPTS.get(col, []), LABELS.get(col, [])):
        if value == both:
            return en.split(":")[0] if col == "stage" else en
    return value

GOLD_COL = {"species": "species", "dosage": "dosage", "sex": "gender", "strain": "strain",
            "avg": "avg_lifespan_change_percent", "max": "max_lifespan_change_percent"}
PRED_COL = {"species": ["species"], "dosage": ["dosage"], "sex": ["sex"], "strain": ["strain"],
            "avg": ["mean_lifespan_change_percent", "median_lifespan_change_percent",
                    "average_lifespan_change_percent"],
            "max": ["maximum_lifespan_change_percent"]}
EVIDENCE_COL = {"avg": "average_lifespan_evidence", "max": "maximum_lifespan_evidence"}
FIELDS = ["compound", "species", "dosage", "sex", "strain", "avg", "max"]
# Agent columns come before the gold ones: `evidence` is filled from the paper and the agent's row first.
PREFILLED = ["id", "condition", "pmid", "paper_link", "local_files", "compound", "field", "agent_primary",
             "agent_other_rows", "agent_evidence", "hint_agent_in_text", "gold_value", "gold_key", "auto_status",
             "hint_gold_in_text", "weight"]
TO_FILL = ["evidence", "category", "fault", "stage", "gold_verifiable", "note"]


import re  # noqa: E402

LABEL = re.compile(r"^\[([^\]]{1,250})\]")
NUMRE = re.compile(r"(?<![\w.])[-−–]?\d+(?:\.\d+)?")
MAX_HITS = 3


def _labelled_lines(doc):
    """(source label, line) for every line; the label is the nearest [..] header above (file + sheet/table)."""
    out, file_label, label = [], "", ""
    for line in doc.split("\n"):
        m = LABEL.match(line.strip())
        if m:
            t = m.group(1)
            if t.startswith("Supplementary file"):
                file_label, label = t, t
            elif t.startswith("sheet") or t.startswith("table"):
                label = (file_label + " > " if file_label else "") + t
            else:
                file_label, label = "", t
        out.append((label, line))
    return out


def _nums(line):
    return [float(x.replace("−", "-").replace("–", "-")) for x in NUMRE.findall(line)]


LIFE_WORDS = re.compile(r"life\s*span|lifespan|survival|longevity|life expectancy|\bdays?\b|\bmean\b|\bmedian\b", re.I)


def find_number(doc_lines, value, pct=True, compound=""):
    """Where a number appears verbatim (to its own precision), and, for percentages, where it can be computed
    as (a - b) / b * 100 from two numbers on the same line. Lines naming the compound are listed first;
    computed hits only count on lines that name the compound (long paragraphs yield coincidental pairs)."""
    try:
        v = float(value.replace("−", "-"))
    except (ValueError, AttributeError):
        return ""
    dec = len(value.split(".")[1]) if "." in value else 0
    tol = 0.5 * 10 ** -dec + 1e-9
    toks = [t for t in E.tokens(compound) if len(t) > 3]
    names_it = lambda line: bool(toks) and any(re.search(re.escape(t), line, re.I) for t in toks)
    direct, computed = [], []
    for label, line in doc_lines:
        ns = _nums(line)
        if not ns:
            continue
        if any(abs(abs(n) - abs(v)) <= tol for n in ns):
            direct.append((not names_it(line), label, line))
        elif pct and len(computed) < MAX_HITS and names_it(line):
            pos = [n for n in ns if n > 1][:40]
            for a in pos:
                hit = next((b for b in pos if b != a and abs((a - b) / b * 100 - v) <= max(tol, 0.05)), None)
                if hit is not None:
                    computed.append((label, line, a, hit))
                    break
    direct.sort(key=lambda x: x[0])  # lines that name the compound first
    parts = []
    for unrelated, label, line in direct[:MAX_HITS]:
        parts.append("原样出现%s @ [%s]: %s" % ("（这一行没提到化合物，可能是巧合）" if unrelated and toks else "",
                                          label or "正文", " ".join(line.split())[:160]))
    for label, line, a, b in computed[:MAX_HITS]:
        parts.append("可算出（仅供参考）(%g−%g)/%g @ [%s]: %s" % (a, b, b, label or "正文", " ".join(line.split())[:140]))
    if len(direct) > MAX_HITS:
        parts.append("……共 %d 处原样出现" % len(direct))
    return "\n".join(parts) or ("没找到：既没有原样出现，也不能用同一行的两个数算出来"
                                  "（可能要用表格里不同行的数计算，或者只在图上）")


def find_text(doc_lines, text):
    toks = [t for t in E.tokens(text) if len(t) > 3] or list(E.tokens(text))
    hits = [(l, line) for l, line in doc_lines if toks and all(re.search(re.escape(t), line, re.I) for t in toks)]
    if not hits:
        return "没找到"
    return "出现 %d 行，例如 @ [%s]: %s" % (len(hits), hits[0][0] or "正文", " ".join(hits[0][1].split())[:140])


def hints(g, f, prim, doc_lines):
    if f in ("avg", "max"):
        gv = g[GOLD_COL[f]].strip()
        av = [prim.get(c) for c in PRED_COL[f] if prim and E.is_num(prim.get(c))] if prim else []
        c = g["compound_name"]
        return (find_number(doc_lines, gv, compound=c) if gv else "(gold 为空)",
                "\n".join("%s: %s" % (v, find_number(doc_lines, E.NUM.findall(v)[0], compound=c)) for v in av)
                or "(agent 没给数字)")
    if f == "dosage":
        gd = E.NUM.findall(g["dosage"] or "")
        c = g["compound_name"]
        return (find_number(doc_lines, gd[0], pct=False, compound=c) if gd else "(gold 为空)",
                find_number(doc_lines, E.NUM.findall(prim.get("dosage", ""))[0], pct=False, compound=c)
                if prim and E.NUM.findall(prim.get("dosage", "")) else "")
    col = {"compound": "compound_name", "species": "species", "sex": "gender", "strain": "strain"}[f]
    return (find_text(doc_lines, g[col]) if g[col].strip() else "(gold 为空)", "")


def fmt_row(e, field):
    vals = [("%s=%s" % (c.split("_")[0], e.get(c))) for c in PRED_COL.get(field, [])
            if c in e and E.norm(e.get(c)) != E.norm(E.NR)]
    key = "%s | %s | %s | %s | cond: %s" % (e.get("species", ""), e.get("strain", ""), e.get("dosage", ""),
                                             e.get("sex", ""), e.get("condition", "-"))
    return "%s  [%s]" % (", ".join(vals) or E.NR, key)


def needs_review(rf):
    st = rf["status"]
    return (st in ("wrong", "missed", "not_found", "ambiguous") and rf.get("scored", True)) or st == "check"


def make_row(cond, row_id, g, rf, f, exps, doc_lines, audit, weight):
    st = rf["status"]
    if f == "compound":
        primary, others = "", "; ".join(sorted({e.get("compound", "") for e in exps}))[:1500]
        gold_v, ev, prim = g["compound_name"], "", None
    else:
        cands = E.picked(g, exps, E.ALIGN_ON[f])
        if f in ("avg", "max") and g["strain"].strip():
            cands = [e for e in cands if E.strain_match(g["strain"], e.get("strain"))] or cands
        if not cands:  # not found: show what the agent listed for this compound instead
            cands = [e for e in exps if E.compound_match(g["compound_name"], e.get("compound"))]
        prim = E.primary_row(g, cands) if cands else None
        primary = fmt_row(prim, f) if prim else "(agent 没有这个化合物的行)"
        others = "\n".join(fmt_row(e, f) for e in cands if e is not prim)[:3000]
        gold_v = g[GOLD_COL[f]] or "(空)"
        ev = (prim or {}).get(EVIDENCE_COL.get(f, ""), "") if prim else ""
    has_number = f in ("avg", "max") and prim is not None and any(E.is_num(prim.get(c)) for c in PRED_COL[f])
    h_gold, h_agent = hints(g, f, prim, doc_lines)
    return {
        "id": row_id, "condition": cond, "pmid": g["pubmed_id"],
        "paper_link": "https://pmc.ncbi.nlm.nih.gov/articles/%s/" % g["pmcid"],
        "local_files": "data/inputs/%s.md ; data/supp/%s/" % (g["pmcid"], g["pmcid"]),
        "compound": g["compound_name"], "field": f, "gold_value": gold_v,
        "agent_primary": primary, "agent_other_rows": others, "agent_evidence": ev,
        "auto_status": st + ("; primary=%s" % ("correct" if rf.get("primary") else "wrong")
                             if f in ("avg", "max") and "primary" in rf else "")
                       + (" (audit sample)" if audit else ""),
        "gold_key": "%s | %s | %s | %s" % (g["species"], g["strain"], g["dosage"], g["gender"]),
        "hint_gold_in_text": h_gold, "hint_agent_in_text": h_agent,
        "weight": round(weight, 2), "evidence": "" if has_number else EVIDENCE_NA,
    }


def load_run(run_dir, gold):
    """(eval rows, {pmcid: experiments}, {pmcid: timed out})"""
    exps, timed = {}, {}
    for g in gold:
        if g["pmcid"] not in exps:
            d = json.load(open(os.path.join(run_dir, g["pmcid"] + ".json")))
            exps[g["pmcid"]] = d.get("experiments") or []
            timed[g["pmcid"]] = bool(d.get("timed_out") or (d.get("agent") or {}).get("timed_out"))
    return E.evaluate(gold, run_dir), exps, timed


def build_rows(run_dir, gold):
    """Practice sheets: one run, 10% of its correct fields audited (row selection unchanged since 2026-09)."""
    rng = random.Random(SEED)
    rows, doc_cache = [], {}
    evals, exps, _ = load_run(run_dir, gold)
    cond = os.path.basename(os.path.normpath(run_dir))
    for i, (g, r) in enumerate(zip(gold, evals)):
        if g["pmcid"] not in doc_cache:
            doc_cache = {g["pmcid"]: _labelled_lines(R.paper_text(g["pmcid"]))}
        for f in FIELDS:
            audit = r[f]["status"] == "correct" and rng.random() < AUDIT_FRACTION
            if needs_review(r[f]) or audit:
                rows.append(make_row(cond, "%s-%02d-%s" % (g["pubmed_id"], i, f), g, r[f], f, exps[g["pmcid"]],
                                     doc_cache[g["pmcid"]], audit, 1 / AUDIT_FRACTION if audit else 1))
    return rows


def build_formal_rows(run_dirs, gold):
    """Formal sheets: all conditions in one sheet, audit sampled by cell across conditions (ANALYSIS_PLAN 9.2)."""
    conds = [os.path.basename(os.path.normpath(d)) for d in run_dirs]
    runs = {c: load_run(d, gold) for c, d in zip(conds, run_dirs)}
    correct, flagged, skipped = {}, [], 0
    for i, g in enumerate(gold):
        for f in FIELDS:
            for c in conds:
                evals, _, timed = runs[c]
                rf = evals[i][f]
                if timed[g["pmcid"]]:
                    skipped += 1
                elif rf["status"] == "correct":
                    correct.setdefault((i, f), []).append(c)
                elif needs_review(rf):
                    flagged.append((i, f, c))
    rng = random.Random(SEED)
    cells = sorted(correct, key=lambda k: (k[0], FIELDS.index(k[1])))
    sampled = [k for k in cells if rng.random() < AUDIT_FRACTION]
    is_num = lambda k: k[1] in ("avg", "max")
    rest = [k for k in cells if is_num(k) and k not in sampled]
    rng.shuffle(rest)
    sampled += rest[:max(0, MIN_NUMBER_AUDIT - sum(map(is_num, sampled)))]
    # weight = 1 / P(this cell shown under this condition): cells drawn at n of N, then one of k conditions
    n = {t: sum(1 for k in sampled if is_num(k) == t) for t in (True, False)}
    N = {t: sum(1 for k in cells if is_num(k) == t) for t in (True, False)}
    audit = {(i, f, rng.choice(correct[(i, f)])): N[is_num((i, f))] / n[is_num((i, f))] * len(correct[(i, f)])
             for i, f in sampled}
    print("audit cells: %d (number fields %d of %d correct, other fields %d of %d); flagged rows %d; "
          "left out %d field-runs from timed-out runs" % (len(sampled), n[True], N[True], n[False], N[False],
                                                          len(flagged), skipped))
    keys = sorted([(i, f, c, False) for i, f, c in flagged] + [(i, f, c, True) for i, f, c in audit],
                  key=lambda k: (k[0], FIELDS.index(k[1]), conds.index(k[2])))
    rows, doc_cache = [], {}
    for i, f, c, is_audit in keys:
        g = gold[i]
        if g["pmcid"] not in doc_cache:
            doc_cache = {g["pmcid"]: _labelled_lines(R.paper_text(g["pmcid"]))}
        evals, exps, _ = runs[c]
        rows.append(make_row(c, "%s-%s-%02d-%s" % (c, g["pubmed_id"], i, f), g, evals[i][f], f, exps[g["pmcid"]],
                             doc_cache[g["pmcid"]], is_audit, audit[(i, f, c)] if is_audit else 1))
    return rows


def write_web(rows, name):
    """annotation/web/<name>.json for the web annotation page, and register it in annotation/web/sets.json."""
    d = os.path.join(ROOT, "annotation", "web")
    os.makedirs(d, exist_ok=True)
    keep = PREFILLED + ["evidence", "local_files"]
    with open(os.path.join(d, name + ".json"), "w") as f:
        json.dump([{k: r.get(k, "") for k in keep} for r in rows], f, ensure_ascii=False, separators=(",", ":"))
    path = os.path.join(d, "sets.json")
    sets = json.load(open(path)) if os.path.exists(path) else {"options": {}, "sets": []}
    sets["options"] = {col: [{"value": both, "zh": zh, "en": en} for (zh, en), both in zip(OPTS[col], LABELS[col])]
                       for col in LABELS}
    sets["sets"] = [s for s in sets["sets"] if s["id"] != name] + [
        {"id": name, "file": name + ".json", "rows": len(rows),
         "conditions": sorted({r["condition"] for r in rows})}]
    json.dump(sets, open(path, "w"), ensure_ascii=False, indent=1)
    print("web rows:", len(rows), "-> annotation/web/%s.json" % name)


def build_numeric_audit(run_dirs, gold, n):
    """ANALYSIS_PLAN 9.2 as kept in 9.7: n avg/max cells whose primary pick is scored correct in some condition
    (status correct, or ambiguous with the primary correct), drawn once each with seed 7380, then shown under one
    of those conditions picked at random. weight = cells / n x conditions that got the cell right."""
    conds = [os.path.basename(os.path.normpath(d)) for d in run_dirs]
    runs = {c: load_run(d, gold) for c, d in zip(conds, run_dirs)}
    right = {}
    for i, g in enumerate(gold):
        for f in ("avg", "max"):
            for c in conds:
                evals, _, timed = runs[c]
                rf = evals[i][f]
                if not timed[g["pmcid"]] and rf.get("scored", True) and (rf["status"] == "correct" or rf.get("primary")):
                    right.setdefault((i, f), []).append(c)
    rng = random.Random(SEED)
    cells = sorted(right, key=lambda k: (k[0], FIELDS.index(k[1])))
    picked = sorted(rng.sample(cells, min(n, len(cells))), key=lambda k: (k[0], FIELDS.index(k[1])))
    print("numeric cells scored right in some condition: %d; audited %d" % (len(cells), len(picked)))
    rows, doc_cache = [], {}
    for i, f in picked:
        c = rng.choice(right[(i, f)])
        g = gold[i]
        if g["pmcid"] not in doc_cache:
            doc_cache = {g["pmcid"]: _labelled_lines(R.paper_text(g["pmcid"]))}
        evals, exps, _ = runs[c]
        rows.append(make_row(c, "%s-%s-%02d-%s" % (c, g["pubmed_id"], i, f), g, evals[i][f], f, exps[g["pmcid"]],
                             doc_cache[g["pmcid"]], True, len(cells) / len(picked) * len(right[(i, f)])))
    return rows


def numeric_wrong(rows):
    """ANALYSIS_PLAN 9.7: avg/max rows where the agent answered but the primary pick is scored wrong."""
    return [r for r in rows if r["field"] in ("avg", "max") and "audit sample" not in r["auto_status"]
            and not r["auto_status"].startswith("not_found") and "primary=correct" not in r["auto_status"]]


GUIDE_EXAMPLES = {"Quercetin", "Allantoin", "Nectarine extract", "Tanespimycin", "Chicoric acid", "Theobromine"}


def practice_sample(rows, n):
    """n rows spread evenly over conditions; in each, about half need `evidence` (seed 7380). Keeps sheet order.
    Entries worked through in ANNOTATION_GUIDE section 8 are left out, so practice is not done with the answers."""
    rng = random.Random(SEED)
    rows = [r for r in rows if r["compound"] not in GUIDE_EXAMPLES]
    conds = sorted({r["condition"] for r in rows})
    keep = set()
    for k, c in enumerate(conds):
        quota = n // len(conds) + (k < n % len(conds))
        ev = [r["id"] for r in rows if r["condition"] == c and r["evidence"] == ""]
        other = [r["id"] for r in rows if r["condition"] == c and r["evidence"] != ""]
        take_ev = min(len(ev), (quota + 1) // 2)
        keep |= set(rng.sample(ev, take_ev)) | set(rng.sample(other, min(len(other), quota - take_ev)))
    return [r for r in rows if r["id"] in keep]


def write_sheet(rows, path, annotator):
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
        col = cols.index(name) + 1
        dv.add("%s2:%s%d" % (ws.cell(1, col).column_letter, ws.cell(1, col).column_letter, len(rows) + 1))
    widths = {"id": 18, "condition": 14, "pmid": 10, "paper_link": 22, "local_files": 24, "compound": 22, "field": 8,
              "gold_value": 18, "agent_primary": 45, "agent_other_rows": 45, "agent_evidence": 50, "auto_status": 14,
              "gold_key": 35, "hint_gold_in_text": 55, "hint_agent_in_text": 55, "weight": 8, "evidence": 30,
              "category": 45, "fault": 18, "stage": 45, "gold_verifiable": 14, "note": 40}
    fill = PatternFill("solid", fgColor="FFF2CC")
    for j, c in enumerate(cols, start=1):
        ws.column_dimensions[ws.cell(1, j).column_letter].width = widths.get(c, 15)
        ws.cell(1, j).font = Font(bold=True)
        if c in TO_FILL:
            ws.cell(1, j).fill = fill
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        row[cols.index("paper_link")].hyperlink = row[cols.index("paper_link")].value
    ws.freeze_panes = "H2"
    info = wb.create_sheet("README")
    for line in ["标注人 Annotator: " + annotator,
                 "先填 evidence（只有 avg/max 行、agent 给了数时要填，其余已预填“不适用”）：只看原文和 agent 的列"
                 "（agent_primary、agent_evidence），判 agent 主答案那一行的数和条件、统计量有没有原文支持；"
                 "填完再看右边的 gold_value 和 auto_status。",
                 "Fill `evidence` first, from the paper and the agent columns only; look at gold_value and auto_status after.",
                 "再填 category / fault / stage / gold_verifiable / note（下拉选择）。",
                 "stage 只在 fault 选 agent 时选具体阶段，其余一律选“不适用”。",
                 "Fill only the yellow columns. Pick a stage only when fault = agent; otherwise pick N/A.",
                 "condition 是这一行来自哪个条件（FT0 = *_v3_clean，FT = *_ft，NAV = *_nav）；"
                 "FT0 没有工具日志，stage 只按原文和输出判断，判断不了就选“说不清”。weight 是抽样权重，不用管。",
                 "Guide: annotation/ANNOTATION_GUIDE.md (English summary at the top).",
                 "标完之前不要和另一位标注人讨论，也不要看对方的表格。",
                 "可以点 paper_link 打开原文核对；agent_evidence 是 agent 自己给的出处。",
                 "完整的标注指南见 annotation/ANNOTATION_GUIDE.md（每一类都有例子）。",
                 "auto_status 带 (audit sample) 的行是机器判对的抽查：没问题就选 0。"]:
        info.append([line])
    wb.save(path)


def read_sheet(path):
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True)["annotate"]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    rows = {r[0]: dict(zip(head, r)) for r in it if r[0]}
    for r in rows.values():
        for col in LABELS:
            r[col] = canon(col, r.get(col))
    return rows


def cohen_kappa(a, b):
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    cats = set(a) | set(b)
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def stage_mismatch(r):
    """stage must name a step exactly when fault is agent; returns a problem string or ''."""
    f, st = r.get("fault"), r.get("stage")
    if not f or not st:
        return ""
    if f == AGENT and st == STAGE_NA:
        return "fault=agent but stage=N/A"
    if f != AGENT and st != STAGE_NA:
        return "fault=%s but stage=%s" % (f, st)
    return ""


def warn_stage(S, who):
    bad = [(i, stage_mismatch(r)) for i, r in S.items() if stage_mismatch(r)]
    for i, why in bad:
        print("  [%s] %s: %s" % (who, i, why))
    return len(bad)


def kappa(path_a, path_b):
    A, B = read_sheet(path_a), read_sheet(path_b)
    ids = [i for i in A if i in B]
    n_bad = warn_stage(A, ANNOTATORS[0]) + warn_stage(B, ANNOTATORS[1])
    if n_bad:
        print("fix the %d rows above (stage vs fault) before trusting the stage kappa" % n_bad)
    out_path = os.path.join(os.path.dirname(path_a), os.path.basename(path_a).rsplit("_", 1)[0] + "_disagreements.csv")
    rows = []
    for col in LABELS:
        use = ids
        if col == "stage":  # agreement on "不适用" would inflate kappa; compare only rows both blame on the agent
            use = [i for i in ids if A[i].get("fault") == B[i].get("fault") == AGENT]
        elif col == "evidence":  # pre-filled N/A rows are not judgements
            use = [i for i in ids if EVIDENCE_NA not in (A[i].get(col), B[i].get(col))]
        pairs = [(A[i].get(col), B[i].get(col)) for i in use if A[i].get(col) and B[i].get(col)]
        missing = sum(1 for i in use if not (A[i].get(col) and B[i].get(col)))
        k = cohen_kappa([x for x, _ in pairs], [y for _, y in pairs])
        agree = sum(x == y for x, y in pairs)
        print("%-16s n=%-3d agree=%d (%.0f%%)  kappa=%s  unfilled=%d%s" % (
            col, len(pairs), agree, 100 * agree / max(1, len(pairs)), "%.2f" % k if k is not None else "-", missing,
            "  (rows where both chose fault=agent)" if col == "stage" else
            "  (avg/max rows with an agent number)" if col == "evidence" else ""))
        rows += [{"id": i, "column": col, ANNOTATORS[0]: A[i].get(col), ANNOTATORS[1]: B[i].get(col)}
                 for i in use if A[i].get(col) and B[i].get(col) and A[i].get(col) != B[i].get(col)]
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "column"] + ANNOTATORS)
        w.writeheader()
        w.writerows(rows)
    print("disagreements to discuss:", len(rows), "->", out_path)


def summary(path, en=False):
    """Counts per label column, split into categorical and number fields; en=True prints English labels for figures."""
    S = read_sheet(path)
    if warn_stage(S, os.path.basename(path)):
        print("(rows above have stage and fault out of step)")
    import collections
    by = collections.defaultdict(collections.Counter)
    for r in S.values():
        grp = ("number fields (avg/max)" if en else "numbers (avg/max)") if r["field"] in ("avg", "max") \
            else ("categorical fields" if en else "categorical")
        show = (lambda c: english(c, r.get(c)) or "(blank)") if en else (lambda c: r.get(c) or "(未填)")
        by[(grp, "category")][show("category")] += 1
        by[(grp, "fault")][show("fault")] += 1
        if r.get("fault") == AGENT:
            by[(grp, "stage (fault=agent)")][show("stage")] += 1
    for (grp, col), c in sorted(by.items()):
        tot = sum(c.values())
        print("\n%s — %s (n=%d)" % (grp, col, tot))
        for k, v in c.most_common():
            print("  %-48s %3d  %4.0f%%" % (k, v, 100 * v / tot))
    evidence_table(S, en)


def evidence_table(S, en=False):
    """ANALYSIS_PLAN 9.1: gold agreement x evidence per condition, flagged and audit rows apart, plus a weighted
    estimate of the share of agent numbers the paper supports (audit rows weighted by 1 / sampling probability)."""
    import collections
    rows = [r for r in S.values() if r["field"] in ("avg", "max") and r.get("evidence")
            and r["evidence"] != EVIDENCE_NA]
    if not rows:
        return
    label = (lambda v: english("evidence", v)) if en else (lambda v: v.split(" | ")[0].split("：")[0])
    print("\nevidence on avg/max rows with an agent number (ANALYSIS_PLAN 9.1)")
    for cond in sorted({r.get("condition") or "-" for r in rows}):
        rs = [r for r in rows if (r.get("condition") or "-") == cond]
        print("\n  %s" % cond)
        tab = collections.Counter()
        for r in rs:
            st = str(r.get("auto_status") or "")
            kind = "audit" if "audit sample" in st else "flagged"
            agree = st.startswith("correct") or "primary=correct" in st
            tab[(kind, "gold agrees" if agree else "gold disagrees", label(r["evidence"]))] += 1
        for (kind, agree, ev), v in sorted(tab.items()):
            print("    %-8s %-15s %-14s %3d" % (kind, agree, ev, v))
        w = [(float(r.get("weight") or 1), r["evidence"] == EVIDENCE[0]) for r in rs]
        tot = sum(x for x, _ in w)
        print("    weighted share supported (estimate): %.0f%% of %d rows" % (100 * sum(x for x, s in w if s) / tot,
                                                                            len(rs)))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "make":
        run_dirs, gold_path, name = sys.argv[2:5]
        run_dirs = run_dirs.split(",")
        gold = E.load_gold(gold_path)
        if "--numeric-audit" in sys.argv:
            rows = build_numeric_audit(run_dirs, gold, int(sys.argv[sys.argv.index("--numeric-audit") + 1]))
        else:
            rows = build_rows(run_dirs[0], gold) if len(run_dirs) == 1 else build_formal_rows(run_dirs, gold)
        if "--numeric-wrong" in sys.argv:
            rows = numeric_wrong(rows)
        if "--rows" in sys.argv:
            rows = practice_sample(rows, int(sys.argv[sys.argv.index("--rows") + 1]))
        os.makedirs(os.path.join(ROOT, "annotation"), exist_ok=True)
        for a in ANNOTATORS:
            write_sheet(rows, os.path.join(ROOT, "annotation", "%s_%s.xlsx" % (name, a)), a)
        c = __import__("collections").Counter(r["field"] for r in rows)
        print("rows:", len(rows), dict(c), "-> annotation/%s_{%s}.xlsx" % (name, ",".join(ANNOTATORS)))
    elif cmd == "web":
        run_dirs, gold_path, name = sys.argv[2:5]
        run_dirs = run_dirs.split(",")
        gold = E.load_gold(gold_path)
        if "--numeric-audit" in sys.argv:
            rows = build_numeric_audit(run_dirs, gold, int(sys.argv[sys.argv.index("--numeric-audit") + 1]))
        else:
            rows = build_rows(run_dirs[0], gold) if len(run_dirs) == 1 else build_formal_rows(run_dirs, gold)
        if "--numeric-wrong" in sys.argv:
            rows = numeric_wrong(rows)
        if "--rows" in sys.argv:
            rows = practice_sample(rows, int(sys.argv[sys.argv.index("--rows") + 1]))
        write_web(rows, name)
    elif cmd == "kappa":
        kappa(sys.argv[2], sys.argv[3])
    elif cmd == "summary":
        summary(sys.argv[2], en="--en" in sys.argv[3:])
