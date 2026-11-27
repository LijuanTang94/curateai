"""Score agent output against DrugAge gold, field by field.

Rules (fixed before the test run; see EVAL_RULES.md):
- Leave-one-out alignment. Each field is scored on the agent rows picked by the OTHER key fields, so a wrong
  dose shows up as a dosage error instead of silently removing the entry:
      species  <- compound + dosage + sex        dosage <- compound + species + sex
      sex      <- compound + species + dosage    strain <- compound + species + dosage + sex
      avg/max  <- compound + species + dosage + sex
  A key the gold leaves empty is not used. Compound is always required.
- No row picked -> "not_found" for that field.
- species / dosage / sex / strain: rows picked by the other keys are usually DIFFERENT experiments (e.g. all
  doses of the compound), so the field is correct if the gold value is among them, wrong if it is not.
- avg / max: aligned on compound + species + dosage + sex, then strain as a SOFT key (keep the rows whose strain
  matches the gold if there are any; otherwise keep all, so "wild type" vs "N2" cannot lose the entry).
  Rows that say "not reported" do not contradict a row that gives a number. If the remaining rows give
  DIFFERENT numbers (same dose, different temperature or bacteria) the field is "ambiguous" and gets a LOWER
  bound (every number given is right) and an UPPER bound (some number given is right).
  PRIMARY (reported as the headline number): when numbers conflict, the agent's own main experiment is taken,
  chosen WITHOUT looking at the gold value: the row whose condition is "standard", then the row whose strain
  matches the gold, then the first row listed.
  The alignment never looks at the field being scored.
  Exception (EVAL_RULES 8A): when another DrugAge entry shares this entry's paper, compound, species, strain,
  dose, sex, age at initiation and treatment duration, the gold cannot say which experiment it is, so PRIMARY
  takes the upper bound. `primary_first` keeps the old pick for the sensitivity analysis.
- A gold dose that does not parse or parses to 0 is treated as empty (EVAL_RULES 8B): not used for alignment,
  and the dosage field is not scored.
- Gold empty -> the field is not scored. For lifespan numbers we record whether the agent abstained or gave a
  number ("check": to be adjudicated by hand as hallucination vs gold omission).
- avg is correct if it matches the agent's mean OR median change (DrugAge's "average" is either), within
  max(half a unit of the gold's last decimal, min(0.5, 10% of |gold|)) percentage points. v2 outputs have a single avg field.
- MARGINAL (secondary, for comparing with one-row baselines): aligned on the compound ONLY; a field is correct
  if any row of that compound has the gold value. Lenient by design; the main metric is the one above.
- 95% CIs: bootstrap over papers (entries from the same paper are not independent), 2000 resamples, seed 7380.

Usage: python scripts/evaluate.py <run dir> <gold file: data/pilot10.json | data/dev30.csv | data/sample150.csv>
"""
import collections
import csv
import json
import os
import random
import re
import sys

NR = "not reported"
NUM = re.compile(r"-?\d+(?:\.\d+)?")
ROMAN = {"i", "ii", "iii", "iv", "v", "vi"}
STOP = {"extract", "hydrochloride", "hcl", "acid", "the", "of", "and", "sodium", "salt"}


GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ω": "omega", "κ": "kappa"}


def norm(s):
    s = (s or "").lower()
    for k, v in GREEK.items():
        s = s.replace(k, " " + v + " ")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def tokens(s):
    # single letters are chemistry prefixes (L-, D-, S-, N-) except Roman numerals ("Glyceollin I" != "II")
    return {t for t in norm(s).split() if (len(t) > 1 or t in ROMAN) and t not in STOP}


def _tok_eq(a, b):
    # long tokens may differ by a typo in the gold ("Lovastin" vs "Lovastatin"); short tokens must be exact
    if a == b:
        return True
    import difflib
    return min(len(a), len(b)) >= 6 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def _subset(a, b):
    return all(any(_tok_eq(x, y) for y in b) for x in a)


def compound_match(gold, pred):
    g, p = tokens(gold), tokens(pred)
    return bool(g) and bool(p) and (_subset(g, p) or _subset(p, g))


def species_match(gold, pred):
    g, p = norm(gold).split(), norm(pred).split()
    if len(g) >= 2 and len(p) >= 2:
        return g[1] == p[1] and p[0][:1] == g[0][:1]  # "C elegans" == "Caenorhabditis elegans"
    return bool(g) and bool(p) and g[-1] == p[-1]


def nums(s):
    return [float(x) for x in NUM.findall(s or "")]


MOLAR = {"pm": 1e-6, "nm": 1e-3, "µm": 1.0, "mm": 1e3, "m": 1e6}  # -> µM
DOSE = re.compile(r"(\d+(?:\.\d+)?)\s*(pm|nm|[uµ]m|mm|m|ppm|mg/kg|g/kg|mg/ml|[uµ]g/ml|mg/l|g/l|%)(?![a-z])", re.I)


def _unit_text(s):
    s = (s or "").replace("μ", "µ").replace("−", "-").replace("·", " ")
    s = re.sub(r"(mg|µg|ug|g)\s*(ml|l)\s*-\s*1", r"\1/\2", s, flags=re.I)          # "1.5 mg mL-1" -> mg/ml
    s = re.sub(r"(\d)\s*mg\s*(?:\w+\s*)?/\s*kg\s*(?:of\s*)?(food|diet|chow)", r"\1 ppm", s, flags=re.I)  # mg/kg food = ppm
    return s


def dose(s):
    """(value, unit) of the first dose in a string; molar units converted to µM.
    DrugAge sometimes stores a fraction with no unit ("0.0001" = 0.01%): a bare number is read as a fraction."""
    s = _unit_text(s)
    if re.fullmatch(r"\s*\d*\.\d+\s*", s or ""):
        return float(s) * 100, "%"
    m = DOSE.search(s)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower().replace("u", "µ")
    if u in MOLAR:
        return v * MOLAR[u], "µM"
    return v, u


def gold_dose_usable(gold):
    """EVAL_RULES 8B: a gold dose that does not parse or parses to 0 ("0.00%", "1 gr") is treated as empty."""
    d = dose(gold)
    return d is not None and d[0] != 0


def dosage_match(gold, pred):
    g, p = dose(gold), dose(pred)
    return g is not None and p is not None and g[1] == p[1] and abs(g[0] - p[0]) <= 0.01 * max(abs(g[0]), 1e-9)


SEX = {"male": "male", "males": "male", "female": "female", "females": "female", "unknown": "unknown",
       "hermaphrodite": "unknown", "mixed": "mixed", "both": "mixed", "not reported": "unknown", "": "unknown"}


def sex_match(gold, pred):
    # DrugAge writes "Unknown" for hermaphrodite/unsexed organisms; any non-specific answer agrees with it
    g, p = SEX.get(norm(gold), norm(gold)), SEX.get(norm(pred), norm(pred))
    if g == "unknown":
        return p in ("unknown", "mixed")
    return g == p


def strain_match(gold, pred):
    g, p = norm(gold), norm(pred)
    if not g or not p:
        return False
    if len(g) <= 3:  # short strain names ("s", "N2") must match a whole word, not a substring
        return g in p.split()
    return g in p or p in g or g.replace(" ", "") in p.replace(" ", "")


def tol(gold_str):
    # gold rounding (half a unit of its last decimal), plus up to 0.5 points, but never more than 10% of a small gold
    dec = len(gold_str.split(".")[1]) if "." in gold_str else 0
    return max(0.5 * 10 ** -dec, min(0.5, 0.1 * abs(float(gold_str))))


def is_num(v):
    return bool(v) and norm(v) != norm(NR) and bool(nums(v))


def avg_values(e):
    vals = [e.get(k) for k in ("mean_lifespan_change_percent", "median_lifespan_change_percent",
                               "average_lifespan_change_percent")]
    return [nums(v)[0] for v in vals if is_num(v)]


def score_avg(gold, e):
    vals = avg_values(e)
    if not gold:
        return "check" if vals else "abstain_ok"
    if not vals:
        return "missed"
    return "correct" if any(abs(v - float(gold)) <= tol(gold) for v in vals) else "wrong"


def score_max(gold, e):
    v = e.get("maximum_lifespan_change_percent")
    if not gold:
        return "check" if is_num(v) else "abstain_ok"
    if not is_num(v):
        return "missed"
    return "correct" if abs(nums(v)[0] - float(gold)) <= tol(gold) else "wrong"


KEYS = {
    "species": lambda g, e: species_match(g["species"], e.get("species")),
    "dosage": lambda g, e: dosage_match(g["dosage"], e.get("dosage")),
    "sex": lambda g, e: sex_match(g["gender"], e.get("sex")),
    "strain": lambda g, e: strain_match(g["strain"], e.get("strain")),
}
GOLDCOL = {"species": "species", "dosage": "dosage", "sex": "gender", "strain": "strain"}
ALIGN_ON = {"species": ["dosage", "sex"], "dosage": ["species", "sex"], "sex": ["species", "dosage"],
            "strain": ["species", "dosage", "sex"], "avg": ["species", "dosage", "sex"],  # + soft strain
            "max": ["species", "dosage", "sex"]}


def constrains(g, k):
    # gold "Unknown" sex still constrains; empty dose/strain and an unusable gold dose do not
    if k == "sex":
        return True
    if k == "dosage":
        return gold_dose_usable(g["dosage"])
    return bool(g[GOLDCOL[k]].strip())


def picked(g, exps, keys):
    rows = [e for e in exps if compound_match(g["compound_name"], e.get("compound"))]
    for k in keys:
        if constrains(g, k):
            rows = [e for e in rows if KEYS[k](g, e)]
    return rows


INDISTINCT_KEY = ["pubmed_id", "compound_name", "species", "strain", "dosage", "gender",
                  "age_at_initiation", "treatment_duration"]


def indistinct_keys(drugage_path=os.path.join(os.path.dirname(__file__), "..", "data", "drugage.csv")):
    """EVAL_RULES 8A: keys shared by two or more DrugAge entries, judged from DrugAge alone."""
    c = collections.Counter(tuple(r[k].strip() for k in INDISTINCT_KEY) for r in csv.DictReader(open(drugage_path)))
    return {k for k, n in c.items() if n > 1}


def primary_row(g, rows):
    """The agent's main experiment among rows that give a number; never looks at the gold value."""
    std = [e for e in rows if norm(e.get("condition")) in ("standard", "")
           or norm(e.get("condition")).startswith("standard")]
    rows2 = std or rows
    if g["strain"].strip():
        rows2 = [e for e in rows2 if strain_match(g["strain"], e.get("strain"))] or rows2
    return rows2[0]


def score_field(g, exps, field, indistinct=False):
    rows = picked(g, exps, ALIGN_ON[field])
    if field in ("avg", "max"):
        gold = g["avg_lifespan_change_percent" if field == "avg" else "max_lifespan_change_percent"].strip()
        if not rows:
            return {"status": "not_found", "scored": bool(gold)}
        if g["strain"].strip():
            same = [e for e in rows if strain_match(g["strain"], e.get("strain"))]
            rows = same or rows
        f = score_avg if field == "avg" else score_max
        cats = [f(gold, e) for e in rows]
        given = [c for c in cats if c not in ("missed", "abstain_ok")]  # rows that state a number
        if not given:
            st = "missed" if gold else "abstain_ok"
            return {"status": st, "scored": bool(gold), "n_rows": len(rows), "lower": False, "upper": False}
        if not gold:
            return {"status": "check", "scored": False, "n_rows": len(rows)}
        lower, upper = all(c == "correct" for c in given), any(c == "correct" for c in given)
        num_rows = [e for e, c in zip(rows, cats) if c not in ("missed", "abstain_ok")]
        first = f(gold, primary_row(g, num_rows)) == "correct"
        return {"status": "correct" if lower else ("ambiguous" if upper else "wrong"), "scored": True,
                "n_rows": len(rows), "n_numbers": len(given), "lower": lower, "upper": upper,
                "primary": upper if indistinct else first, "primary_first": first}
    if not constrains(g, field):
        return {"status": "gold_empty", "scored": False}
    if not rows:
        return {"status": "not_found", "scored": True}
    ok = [KEYS[field](g, e) for e in rows]
    if field in ("species", "dosage", "sex", "strain"):
        return {"status": "correct" if any(ok) else "wrong", "scored": True, "n_rows": len(rows),
                "lower": any(ok), "upper": any(ok)}
    return {"status": "correct" if all(ok) else ("wrong" if not any(ok) else "ambiguous"), "scored": True,
            "n_rows": len(rows), "lower": all(ok), "upper": any(ok)}


FIELDS = ["compound", "species", "dosage", "sex", "strain", "avg", "max"]


def evaluate(gold, run_dir):
    out, same = [], indistinct_keys()
    for g in gold:
        indistinct = tuple(g[k].strip() for k in INDISTINCT_KEY) in same
        f = os.path.join(run_dir, g["pmcid"] + ".json")
        exps = (json.load(open(f)).get("experiments") or []) if os.path.exists(f) else []
        r = {"pmid": g["pubmed_id"], "pmcid": g["pmcid"], "compound_name": g["compound_name"], "n_pred": len(exps),
             "compound": {"status": "correct" if any(compound_match(g["compound_name"], e.get("compound"))
                                                     for e in exps) else "not_found", "scored": True}}
        r["indistinct"] = indistinct
        for fld in FIELDS[1:]:
            r[fld] = score_field(g, exps, fld, indistinct)
        r["entry_found"] = bool(picked(g, exps, ["species", "dosage", "sex"]))
        r["marginal"] = marginal(g, exps)
        r["n_rows_with_number"] = sum(1 for e in exps if avg_values(e) or is_num(e.get("maximum_lifespan_change_percent")))
        out.append(r)
    return out


def marginal(g, exps):
    rows = [e for e in exps if compound_match(g["compound_name"], e.get("compound"))]
    out = {}
    for f in ("species", "dosage", "sex", "strain"):
        if constrains(g, f):
            out[f] = any(KEYS[f](g, e) for e in rows)
    for f, col, fn in (("avg", "avg_lifespan_change_percent", score_avg), ("max", "max_lifespan_change_percent", score_max)):
        if g[col].strip():
            out[f] = any(fn(g[col].strip(), e) == "correct" for e in rows)
    return out


def rate(rows, fld, bound):
    s = [r[fld] for r in rows if r[fld].get("scored")]
    if not s:
        return None, 0
    return sum(bool(x.get(bound, x["status"] == "correct")) for x in s) / len(s), len(s)


def cluster_ci(rows, fn, n_boot=2000, seed=7380):
    papers = sorted({r["pmcid"] for r in rows})
    by = {p: [r for r in rows if r["pmcid"] == p] for p in papers}
    rng = random.Random(seed)
    vals = []
    for _ in range(n_boot):
        v = fn([r for p in (rng.choice(papers) for _ in papers) for r in by[p]])
        if v is not None:
            vals.append(v)
    vals.sort()
    return (vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]) if vals else (None, None)


def summary(rows):
    lines = ["| field | n scored | correct: lower | **primary** | upper | 95% CI of primary | not found | wrong | missed | ambiguous |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for fld in FIELDS:
        lo, n = rate(rows, fld, "lower")
        up, _ = rate(rows, fld, "upper")
        pr, _ = rate(rows, fld, "primary")
        if n == 0:
            continue
        ci = cluster_ci(rows, lambda s: rate(s, fld, "primary")[0])
        sc = [r[fld] for r in rows if r[fld].get("scored")]
        cnt = lambda st: sum(x["status"] == st for x in sc)
        lines.append("| %s | %d | %.0f%% | **%.0f%%** | %.0f%% | %s | %d | %d | %d | %d |" % (
            fld, n, 100 * lo, 100 * pr, 100 * up,
            "%.0f–%.0f%%" % (100 * ci[0], 100 * ci[1]) if ci[0] is not None else "-",
            cnt("not_found"), cnt("wrong"), cnt("missed"), cnt("ambiguous")))
    ind = sum(r["indistinct"] for r in rows)
    sens = []
    for fld in ("avg", "max"):
        dist = [r for r in rows if not r["indistinct"]]
        pd, nd = rate(dist, fld, "primary")
        pf, _ = rate(rows, fld, "primary_first")
        if nd:
            sens.append("%s: distinguishable only %.0f%% (n %d), first-row primary on all %.0f%%" % (fld, 100 * pd, nd, 100 * pf))
    lines.append("")
    lines.append("gold indistinguishable within DrugAge: %d/%d entries (primary = upper). " % (ind, len(rows)) + "; ".join(sens))
    lines.append("")
    lines.append("marginal (compound-only alignment, lenient): " + ", ".join(
        "%s %.0f%%" % (f, 100 * sum(r["marginal"][f] for r in rows if f in r["marginal"]) /
                       max(1, sum(f in r["marginal"] for r in rows)))
        for f in ("species", "dosage", "sex", "strain", "avg", "max")))
    ab = [r[f] for r in rows for f in ("avg", "max") if not r[f].get("scored") and r[f]["status"] != "not_found"]
    lines.append("")
    lines.append("gold empty, entry found: abstained %d, gave a number (to check by hand) %d" % (
        sum(x["status"] == "abstain_ok" for x in ab), sum(x["status"] in ("check", "ambiguous") for x in ab)))
    lines.append("entries found (compound+species+dosage+sex): %d/%d" % (sum(r["entry_found"] for r in rows), len(rows)))
    lines.append("agent rows giving a lifespan number: %d of %d rows (in a *_masked run every such number is invented)"
                 % (sum(r["n_rows_with_number"] for r in rows), sum(r["n_pred"] for r in rows)))
    return "\n".join(lines)


def load_gold(path):
    return json.load(open(path)) if path.endswith(".json") else list(csv.DictReader(open(path)))


if __name__ == "__main__":
    run_dir, gold_path = sys.argv[1], sys.argv[2]
    rows = evaluate(load_gold(gold_path), run_dir)
    json.dump(rows, open(os.path.join(run_dir, "eval.json"), "w"), indent=1, ensure_ascii=False)
    for r in rows:
        print(r["pmid"], r["compound_name"][:22].ljust(22),
              " ".join("%s=%s" % (f, r[f]["status"]) for f in FIELDS))
    print()
    print(summary(rows))
