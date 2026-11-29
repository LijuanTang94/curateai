"""Offline sensitivity of the evidence check to its three thresholds (exploratory, PROJECT_LOG 9zc).

The check (`run_agent.check_row`) has three hand-set thresholds, never tuned on accuracy:
  share   0.6   at least this share of the numbers in the evidence quote must occur in the paper
  direct  0.05  the reported value may differ this much from a number in the quote
  compute 0.15  ... or this much from a percent change (or ratio) computed from two numbers in the quote
Each is moved one step looser and one step stricter, the others kept, and the FIRST submission of every run
(the one the check actually judged: FT0's single call, the first checked submit of FT and NAV) is re-checked.
Nothing is re-run and nothing is scored; the frozen check_row in run_agent.py is not changed.

The check reads the paper text, so it is only exact on papers whose preprocessed input matches
data/inputs_sha256.txt (PDF supplements converted by Docling are not byte-reproducible). Other papers are skipped
and counted. Row 1 of the output (the frozen thresholds) must reproduce the recorded rejections exactly.

Usage: python scripts/checker_sensitivity.py [split, default sample] [--inputs DIR, default data/inputs]
  writes analysis/test_scores/checker_sensitivity_<split>.md
"""
import collections
import csv
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import run_agent as R  # noqa: E402
import run_stats as S  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")
FROZEN = {"share": 0.6, "direct": 0.05, "compute": 0.15}
STEPS = {"share": (0.5, 0.7), "direct": (0.1, 0.025), "compute": (0.3, 0.075)}  # (looser, stricter)


def check_row(row, doc, share, direct, compute):
    """run_agent.check_row with its three constants as parameters; every other line is the same."""
    problems = []
    dose = R._nums(row.get("dosage", ""))
    if dose and not R._num_in_doc(dose[0], doc, R.NUMTOK.findall(row.get("dosage", ""))[0]):
        problems.append("dosage: number not found in paper")
    for field, ev_field in R.NUMERIC.items():
        v = row.get(field)
        if field not in row or not R._is_number(v):
            continue
        ev = row.get(ev_field, "")
        val = R._nums(v)[0]
        ev_nums = R._nums(re.sub(r"\[[^\]]*\]", " ", ev))
        if not ev or ev.strip().lower() == "none" or not ev_nums:
            problems.append(field + ": no evidence")
            continue
        ev_raw = R.NUMTOK.findall(re.sub(r"\[[^\]]*\]", " ", ev))
        found = [n for n, raw in zip(ev_nums, ev_raw) if R._num_in_doc(n, doc, raw)]
        if len(found) < max(1, share * len(ev_nums)):
            problems.append(field + ": quoted numbers not found in paper")
            continue
        if any(abs(n - val) <= direct for n in ev_nums):
            continue
        pos = [n for n in ev_nums if n > 0]
        if any(abs((a - b) / b * 100 - val) <= compute for a in pos for b in pos if a != b):
            continue
        if any(abs((a - 1) * 100 - val) <= compute for a in pos if 0 < a < 5):
            continue
        problems.append(field + ": value not in quote and not computable from it")
    return problems


def first_submissions(split):
    """{condition: [(pmcid, rows of the first checked submission, rows the check sent back)]}"""
    out = collections.defaultdict(list)
    for name, suffix in S.CONDITIONS:
        run_dir = os.path.join(RUNS, split + suffix)
        for pmcid in S.paper_ids(run_dir):
            d = json.load(open(os.path.join(run_dir, pmcid + ".json")))
            if name == "FT0":
                if d.get("timed_out") or not d.get("verification"):
                    continue
                out[name].append((pmcid, R.parse(d.get("raw") or "")[0], d["verification"]["rows_failed"]))
            else:
                calls = [c for c in S.submit_calls(os.path.join(run_dir, pmcid + ".stream.jsonl"))
                         if not str(c[1]).startswith(S.FORMAT_REJECT)]
                if calls:
                    rows = [{k: str(v) for k, v in e.items()} for e in calls[0][0]]
                    sent_back = sum(1 for l in str(calls[0][1]).splitlines() if l.startswith("row "))
                    out[name].append((pmcid, rows, sent_back))
    return out


def main(split, inputs):
    manifest = {l.split()[1][:-3]: l.split()[0] for l in open(os.path.join(ROOT, "data", "inputs_sha256.txt"))
                if l.strip()}
    subs = first_submissions(split)
    texts, skipped = {}, set()
    for pmcid in {p for runs in subs.values() for p, _, _ in runs}:
        path = os.path.join(inputs, pmcid + ".md")
        raw = open(path, "rb").read() if os.path.exists(path) else b""
        if hashlib.sha256(raw).hexdigest() == manifest.get(pmcid):
            texts[pmcid] = raw.decode()
        else:
            skipped.add(pmcid)
    settings = [("frozen (0.6 / 0.05 / 0.15)", FROZEN)]
    for k, (loose, strict) in STEPS.items():
        settings.append(("%s looser: %g" % (k, loose), dict(FROZEN, **{k: loose})))
        settings.append(("%s stricter: %g" % (k, strict), dict(FROZEN, **{k: strict})))
    settings.append(("all three looser", {k: v[0] for k, v in STEPS.items()}))
    settings.append(("all three stricter", {k: v[1] for k, v in STEPS.items()}))

    names = [n for n, _ in S.CONDITIONS]
    used = {n: [(p, rows, sb) for p, rows, sb in subs[n] if p in texts] for n in names}
    recorded = {n: sum(sb for _, _, sb in used[n]) for n in names}
    total = {n: sum(len(rows) for _, rows, _ in used[n]) for n in names}
    lines = ["# Evidence-check threshold sensitivity: %s (exploratory, PROJECT_LOG 9zc)" % split, "",
             "Generated by `scripts/checker_sensitivity.py %s`. First submissions re-checked offline with one "
             "threshold moved at a time; nothing re-run, nothing scored. Papers with an input that matches "
             "`data/inputs_sha256.txt`: %d of %d (others skipped: their PDF supplement text differs)."
             % (split, len(texts), len(texts) + len(skipped)), "",
             "Rows sent back (share of rows checked):", "",
             "| setting | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    count = lambda n, s: sum(1 for p, rows, _ in used[n] for r in rows if check_row(r, texts[p], **s))
    frozen = {n: count(n, FROZEN) for n in names}
    for label, s in settings:
        cells = []
        for n in names:
            k = frozen[n] if s == FROZEN else count(n, s)
            cells.append("%d (%.1f%%)%s" % (k, 100 * k / total[n] if total[n] else 0,
                                            "" if s == FROZEN else ", %+d" % (k - frozen[n])))
        lines.append("| %s | %s |" % (label, " | ".join(cells)))
    lines += ["", "Recorded during the runs on the same papers: " + ", ".join(
        "%s %d of %d rows" % (n, recorded[n], total[n]) for n in names) +
        ". The frozen row must match these exactly.", "",
        "share: needed share of quote numbers found in the paper (looser 0.5, stricter 0.7). direct: tolerance "
        "for the value itself (0.1 / 0.025). compute: tolerance for a computed percent change or ratio (0.3 / 0.075)."]
    out = os.path.join(ROOT, "analysis", "test_scores" if split == "sample" else "", "checker_sensitivity_%s.md" % split)
    open(out, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("skipped:", " ".join(sorted(skipped)))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    inp = sys.argv[sys.argv.index("--inputs") + 1] if "--inputs" in sys.argv else os.path.join(ROOT, "data", "inputs")
    if "--inputs" in sys.argv:
        args = [a for a in args if a != inp]
    main(args[0] if args else "sample", inp)
