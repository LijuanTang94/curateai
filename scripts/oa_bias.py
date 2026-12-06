"""How different is the OA sampling frame from the whole DrugAge? (entry-level and paper-level shares)

Usage: python scripts/oa_bias.py   (reads data/pub_years.json, a committed NCBI esummary snapshot)
"""
import collections
import csv
import json
import os
import statistics

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
rows = list(csv.DictReader(open(os.path.join(DATA, "drugage.csv"), encoding="utf-8", errors="replace")))
years = {k: v for k, v in json.load(open(os.path.join(DATA, "pub_years.json"))).items()}
idc = json.load(open(os.path.join(DATA, "idconv.json")))
s3 = json.load(open(os.path.join(DATA, "s3_listing.json")))
in_frame = {p for p, r in idc.items() if r.get("pmcid") and s3.get(r["pmcid"])}
test = {r["pubmed_id"] for r in csv.DictReader(open(os.path.join(DATA, "sample150.csv")))}

groups = {"all DrugAge": rows,
          "OA frame": [r for r in rows if r["pubmed_id"] in in_frame],
          "not in frame": [r for r in rows if r["pubmed_id"] not in in_frame],
          "test sample": list(csv.DictReader(open(os.path.join(DATA, "sample150.csv"))))}
top = [s for s, _ in collections.Counter(r["species"] for r in rows).most_common(4)]


def pct(xs, f):
    return 100 * sum(1 for x in xs if f(x)) / len(xs)


print("| group | entries | papers | median pub year | papers before 2005 | " +
      " | ".join(s.split()[0][0] + ". " + s.split()[1] for s in top) +
      " | other species | max given | ITP | median avg change |")
print("|" + "---|" * (9 + len(top)))
for name, rs in groups.items():
    papers = {r["pubmed_id"] for r in rs}
    ys = [years[p] for p in papers if years.get(p)]
    avg = [float(r["avg_lifespan_change_percent"]) for r in rs if r["avg_lifespan_change_percent"].strip()]
    print("| %s | %d | %d | %d | %.1f%% | %s | %.0f%% | %.0f%% | %.0f%% | %.1f |" % (
        name, len(rs), len(papers), statistics.median(ys), 100 * sum(y < 2005 for y in ys) / len(ys),
        " | ".join("%.0f%%" % pct(rs, lambda r, s=s: r["species"] == s) for s in top),
        pct(rs, lambda r: r["species"] not in top), pct(rs, lambda r: r["max_lifespan_change_percent"].strip() != ""),
        pct(rs, lambda r: r["ITP"] == "Yes"), statistics.median(avg)))
