"""Two non-LLM baselines, scored with the same evaluate.py. Both are GIVEN the gold compound name
(an advantage the agent does not get), so beating them is a conservative test.

prior : reads nothing. Every field = the most common value (species, sex, dosage) or the median
        (lifespan changes) among DrugAge entries whose papers are in none of pilot/dev/test.
regex : reads the same preprocessed paper as the agent. Uses only the sentences / table rows that mention
        the compound. Like the agent it lists MANY rows per compound, so the lenient "any row" metric gives
        both the same number of chances: one row per (species x dose) found, plus one row per lifespan
        percentage found (sign from increase/decrease words); capped at MAX_ROWS rows per compound.

Usage: python scripts/baseline.py prior|regex dev|sample|pilot
       writes runs/baseline_<name>/<split>_v1/<pmcid>.json
"""
import collections
import csv
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402
import run_agent as R  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
NR = "not reported"
LIFESPAN = re.compile(r"life\s*span|lifespan|longevity|survival|life expectancy", re.I)
PCT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*%")
DOWN = re.compile(r"decreas|reduc|shorten|lower|declin", re.I)
MAX_ROWS = 30
UNSEXED = {"elegans", "cerevisiae", "pombe", "briggsae", "manjavacas", "plicatilis", "anserina"}


def drugage():
    return list(csv.DictReader(open(os.path.join(ROOT, "data", "drugage.csv"), encoding="utf-8", errors="replace")))


def held_out_pmids():
    ids = {r["pubmed_id"] for r in json.load(open(os.path.join(ROOT, "data", "pilot10.json")))}
    for f in ("dev30.csv", "sample150.csv"):
        ids |= {r["pubmed_id"] for r in csv.DictReader(open(os.path.join(ROOT, "data", f)))}
    return ids


def row(compound, species, dosage, sex, mean, mx, ev=""):
    return {"compound": compound, "species": species, "strain": NR, "dosage": dosage, "sex": sex,
            "condition": "standard", "mean_lifespan_change_percent": mean, "median_lifespan_change_percent": NR,
            "average_lifespan_evidence": ev or "none", "maximum_lifespan_change_percent": mx,
            "maximum_lifespan_evidence": "none"}


# ---------- prior ----------

def prior_values():
    held = held_out_pmids()
    rows = [r for r in drugage() if r["pubmed_id"] not in held]
    mode = lambda k: collections.Counter(r[k] for r in rows if r[k].strip()).most_common(1)[0][0]
    med = lambda k: "%.1f" % statistics.median(float(r[k]) for r in rows if r[k].strip())
    return {"species": mode("species"), "sex": mode("gender"), "dosage": mode("dosage"),
            "avg": med("avg_lifespan_change_percent"), "max": med("max_lifespan_change_percent"), "n": len(rows)}


# ---------- regex ----------

def species_names():
    return sorted({r["species"] for r in drugage() if len(r["species"].split()) >= 2})


def blocks_with(doc, compound):
    """Sentences and table rows that mention the compound (any of its main tokens)."""
    toks = [t for t in E.tokens(compound) if len(t) > 3] or list(E.tokens(compound))
    units = re.split(r"(?<=[.!?])\s+|\n", doc)
    return [u for u in units if any(re.search(r"\b" + re.escape(t), u, re.I) for t in toks)]


def species_counts(text, names):
    counts = collections.Counter()
    for n in names:
        g, s = n.split()[0], n.split()[1]
        c = len(re.findall(r"\b%s\s+%s\b|\b%s\.\s*%s\b" % (g, s, g[0], s), text, re.I))
        if c:
            counts[n] = c
    return counts


def find_species(doc, units, names):
    """Species named near the compound, else the paper's most frequent species."""
    near = species_counts(" ".join(units), names)
    if near:
        return [n for n, _ in near.most_common(3)]
    whole = species_counts(doc, names)
    return [whole.most_common(1)[0][0]] if whole else [NR]


def find_doses(units):
    doses = collections.Counter()
    for u in units:
        for m in E.DOSE.finditer(E._unit_text(u)):
            doses[m.group(0).strip()] += 1
    return [d for d, _ in doses.most_common()] or [NR]


def find_pcts(units, want_max):
    """Every percentage in a lifespan sentence/row; the sign comes from increase/decrease words."""
    out = []
    for u in units:
        if not LIFESPAN.search(u) or (want_max != bool(re.search(r"maxim", u, re.I))):
            continue
        for m in PCT.finditer(u):
            v = float(m.group(1))
            out.append((("-%g" % v) if DOWN.search(u) else ("%g" % v), u[:200]))
    return out


def find_sex(units, species):
    if species != NR and species.split()[-1].lower() in UNSEXED:
        return "Unknown"
    text = " ".join(units).lower()
    m, f = len(re.findall(r"\bmales?\b", text)), len(re.findall(r"\bfemales?\b", text))
    return "Male" if m > f else "Female" if f > m else "Unknown"


def main(name, split):
    gold = R.load_gold(split)
    out_dir = os.path.join(ROOT, "runs", "baseline_" + name, split + "_v1")
    os.makedirs(out_dir, exist_ok=True)
    by_paper = collections.defaultdict(list)
    for g in gold:
        by_paper[g["pmcid"]].append(g)
    pv = prior_values() if name == "prior" else None
    names = species_names() if name == "regex" else None
    for pmcid, gs in by_paper.items():
        exps = []
        if name == "prior":
            exps = [row(g["compound_name"], pv["species"], pv["dosage"], pv["sex"], pv["avg"], pv["max"]) for g in gs]
        else:
            doc = R.paper_text(pmcid)
            for g in gs:
                units = blocks_with(doc, g["compound_name"])
                species = find_species(doc, units, names)
                doses = find_doses(units)
                means = find_pcts(units, want_max=False) or [(NR, "")]
                mxs = find_pcts(units, want_max=True) or [(NR, "")]
                rows = [row(g["compound_name"], sp, d, find_sex(units, sp), means[0][0], mxs[0][0], means[0][1])
                        for sp in species for d in doses]
                rows += [row(g["compound_name"], species[0], doses[0], find_sex(units, species[0]), m, x, ev)
                         for (m, ev), (x, _) in zip(means, mxs + [(NR, "")] * len(means))]
                exps.extend(rows[:MAX_ROWS])
        json.dump({"pmcid": pmcid, "model": "baseline_" + name, "experiments": exps},
                  open(os.path.join(out_dir, pmcid + ".json"), "w"), indent=1, ensure_ascii=False)
    if pv:
        print("prior values (from %d DrugAge entries outside pilot/dev/test):" % pv["n"], pv)
    print("wrote", len(by_paper), "papers to", out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
