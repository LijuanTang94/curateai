"""Print what the agent did for one annotation row: sections opened, Python output, and each submission of that row.

Usage: python scripts/trace_row.py <row number or row id> [--set test_numeric99] [--full]
Reads annotation/web/<set>.json and runs/claude-sonnet-5/<condition>/<PMCID>.*; FT0 has no tool log, so only its
first answer and the answer after the evidence-check retry are compared.
"""
import argparse
import json
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..")
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")
FIELD_KEYS = {"avg": ["mean_lifespan_change_percent", "median_lifespan_change_percent", "average_lifespan_evidence"],
              "max": ["maximum_lifespan_change_percent", "maximum_lifespan_evidence"]}
COND_NAMES = {"sample_v3_clean": "FT0（一次调用，全文）", "sample_ft": "FT（全文 + Python）", "sample_nav": "NAV（自己翻论文）",
              "dev_v3_clean": "FT0", "dev_ft": "FT", "dev_nav": "NAV"}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower().replace("‐", "-").replace("–", "-"))


def load_row(arg, set_name):
    d = json.load(open(os.path.join(ROOT, "annotation", "web", set_name + ".json")))
    rows = d["rows"] if isinstance(d, dict) else d
    if arg.isdigit():
        return int(arg), rows[int(arg) - 1]
    for i, r in enumerate(rows, 1):
        if r["id"] == arg:
            return i, r
    raise SystemExit("没有这一行：%s" % arg)


def parse_key(agent_primary):
    m = re.search(r"\[([^\[\]]*)\]\s*$", agent_primary or "")
    if not m:
        return None
    parts = [p.strip() for p in m.group(1).split(" | ")]
    key = {"dosage": parts[2] if len(parts) > 2 else None, "sex": parts[3] if len(parts) > 3 else None}
    cond = next((p for p in parts if p.startswith("cond: ")), None)
    key["condition"] = cond[6:] if cond else None
    return key


def same_compound(a, gold):
    a, g = norm(a), norm(gold)
    return bool(a and g) and (g in a or a in g or a[:6] == g[:6])


def find_rows(exps, key, gold_compound):
    pool = [e for e in exps if same_compound(e.get("compound"), gold_compound)] or exps
    if key:
        hit = [e for e in pool if e.get("dosage") == key["dosage"] and e.get("sex") == key["sex"]
               and (key["condition"] is None or e.get("condition") == key["condition"])]
        if hit:
            return hit, True
    return (pool if pool is not exps else []), False


def show_rows(rows, field, exact, limit=8):
    if not rows:
        print("    （没有这个化合物的行）")
        return
    if not exact:
        print("    （按化合物名匹配到 %d 行%s）" % (len(rows), "，只列前 %d 行" % limit if len(rows) > limit else ""))
    for e in rows[:limit]:
        vals = "；".join("%s = %s" % (k.replace("_lifespan_change_percent", "").replace("_lifespan_evidence", " 证据"),
                                     e.get(k)) for k in FIELD_KEYS[field] if k in e)
        print("    · %s | %s | %s | %s\n      %s" % (e.get("compound"), e.get("dosage"), e.get("sex"),
                                                   e.get("condition"), vals))


def keywords(row, exps):
    kws = {row["compound"].lower()}
    for e in exps:
        if same_compound(e.get("compound"), row["compound"]):
            name = e["compound"]
            kws.add(re.sub(r"\s*\(.*?\)", "", name).strip().lower())
            kws.update(a.lower() for a in re.findall(r"\(([A-Za-z0-9\-]{2,10})\)", name))
    return {k for k in kws if len(k) >= 2}


def hits(text, kws):
    t = text.lower()
    return any(re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", t) for k in kws)


def near_gold(line, gold):
    try:
        g = float(gold)
    except (TypeError, ValueError):
        return False
    nums = re.findall(r"-?\d+(?:\.\d+)?", line)
    return bool(nums) and abs(float(nums[-1]) - g) <= 0.5  # the computed value ends the line; doses come earlier


def tool_calls(stream_path):
    calls, results, texts = [], {}, []
    for line in open(stream_path):
        j = json.loads(line)
        content = (j.get("message") or {}).get("content") or []
        if not isinstance(content, list):
            continue
        for b in content:
            if j.get("type") == "assistant" and b.get("type") == "tool_use":
                calls.append({"id": b["id"], "name": b["name"].split("__")[-1], "input": b.get("input") or {}})
            elif j.get("type") == "assistant" and b.get("type") in ("text", "thinking"):
                t = (b.get("text") or b.get("thinking") or "").strip()
                if t:
                    texts.append((len(calls), b["type"], t))
            elif j.get("type") == "user" and b.get("type") == "tool_result":
                c = b.get("content")
                if isinstance(c, list):
                    c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                try:
                    c = json.loads(c).get("result", c)
                except (TypeError, ValueError, AttributeError):
                    pass
                results[b["tool_use_id"]] = str(c)
    for c in calls:
        c["result"] = results.get(c["id"], "")
    return calls, texts


def trace_tools(row, field, run, key, full):
    exps = run.get("experiments") or []
    kws = keywords(row, exps)
    calls, texts = tool_calls(run["_stream"])
    print("\n■ 每一步（★ = 结果里出现了这个化合物）  关键词：%s" % "、".join(sorted(kws)))
    for i, c in enumerate(calls, 1):
        inp, res = c["input"], c["result"]
        if c["name"] == "open_item":
            label = res.split("\n", 1)[0][:90]
            desc = "打开 %s  %s" % (inp.get("item_id"), label)
        elif c["name"] == "search":
            desc = "搜索 \"%s\"" % inp.get("query")
        elif c["name"] == "python":
            first = next((l for l in (inp.get("code") or "").split("\n") if l.strip()), "")
            desc = "Python：%s" % first.strip()[:80]
        elif c["name"].startswith("submit"):
            desc = "提交 %d 行 → %s" % (len(inp.get("experiments") or []), res.split("\n", 1)[0][:70])
        else:
            desc = c["name"]
        print("  %2d %s %s" % (i, "★" if hits(res, kws) else " ", desc))

    py = [c for c in calls if c["name"] == "python"]
    if py:
        print("\n■ Python 输出里和这个化合物有关的行（◆ = 和 gold %s 相差不到 0.5）" % row["gold_value"])
        for c in py:
            n = calls.index(c) + 1
            lines = [l for l in c["result"].split("\n") if full or hits(l, kws)]
            if lines:
                print("  第 %d 步：" % n)
                for l in lines[:40]:
                    print("    %s %s" % ("◆" if near_gold(l, row["gold_value"]) else " ", l[:150]))

    subs = [c for c in calls if c["name"].startswith("submit")]
    print("\n■ 每次提交里这一行的%s" % ("平均寿命" if field == "avg" else "最大寿命"))
    for k, c in enumerate(subs, 1):
        rows, exact = find_rows(c["input"].get("experiments") or [], key, row["compound"])
        print("  第 %d 次提交（第 %d 步）：" % (k, calls.index(c) + 1))
        show_rows(rows, field, exact)
        fb = [l for l in c["result"].split("\n") if hits(l, kws) or (rows and exact and any(
            norm(r.get("dosage")) and norm(r.get("dosage")) in norm(l) for r in rows))]
        if fb:
            print("    检查器的反馈：")
            for l in fb[:6]:
                print("      " + l[:200])
    if not subs:
        print("  （没有提交：多半是超时）")
    print("\n■ agent 自己写的话（日志里没有记录推理过程，只有这些）")
    for n, kind, t in texts:
        if full or len(texts) <= 6 or hits(t, kws):
            print("  第 %d 步后：%s" % (n, t[:400].replace("\n", " ")))


def trace_ft0(row, field, run, key):
    print("\n■ FT0 没有工具日志，只能比较第一次回答和检查重试之后的最终答案")
    try:
        first = json.loads(run.get("raw") or "{}").get("experiments") or []
    except ValueError:
        first = []
    for label, exps in (("第一次回答", first), ("最终答案", run.get("experiments") or [])):
        rows, exact = find_rows(exps, key, row["compound"])
        print("  %s：" % label)
        show_rows(rows, field, exact)
    v = run.get("verification") or {}
    print("  证据检查：查了 %s 行，%s 行没通过%s" % (v.get("rows_checked"), v.get("rows_failed") or 0,
          "，重试后仍有 %s 行没通过" % v["rows_still_failing"] if v.get("rows_failed") else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("row")
    ap.add_argument("--set", default="test_numeric99")
    ap.add_argument("--full", action="store_true", help="Python 输出和 agent 的话全部打印")
    a = ap.parse_args()
    n, row = load_row(a.row, a.set)
    pmcid = re.search(r"PMC\d+", row["paper_link"]).group(0)
    base = os.path.join(RUNS, row["condition"], pmcid)
    run = json.load(open(base + ".json"))
    run["_stream"] = base + ".stream.jsonl"
    field = row["field"]
    key = parse_key(row.get("agent_primary"))

    print("第 %d 行  %s  [%s]" % (n, row["id"], COND_NAMES.get(row["condition"], row["condition"])))
    print("  化合物：%s    字段：%s    gold：%s    机器判定：%s" % (row["compound"], field, row["gold_value"],
                                                        row["auto_status"]))
    print("  gold 的条件：%s" % row["gold_key"])
    print("  agent 主答案：%s" % row["agent_primary"])
    print("  论文：%s    用时 %.0f 秒%s" % (pmcid, run.get("seconds") or 0,
                                     "    出错：%s" % run.get("error") if run.get("is_error") else ""))
    if os.path.exists(run["_stream"]):
        trace_tools(row, field, run, key, a.full)
    else:
        trace_ft0(row, field, run, key)


if __name__ == "__main__":
    main()
