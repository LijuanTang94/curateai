"""Rebuild the CurateAI sample from scratch.

1. Download DrugAge (HAGR) CSV.
2. Map every PubMed ID to a PMCID (PMC ID Converter API).
3. List which PMCIDs exist in the PMC Open Access S3 bucket (pmc-oa-opendata).
4. Draw the sample: seed 7380, max 3 entries per paper, pilot papers excluded.
5. Download each sampled paper's JATS XML + supplementary tables (pdf/xlsx/xls/docx/doc/csv).

Usage: python scripts/fetch_data.py   (writes to data/, which is git-ignored)
"""
import collections
import concurrent.futures as cf
import csv
import io
import json
import os
import random
import re
import subprocess
import zipfile

SEED = 7380
N = 150
CAP_PER_PAPER = 3
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
DRUGAGE_URL = "https://genomics.senescence.info/drugs/dataset.zip"
IDCONV = "https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/?tool=curateai&format=json&ids="
S3 = "https://pmc-oa-opendata.s3.amazonaws.com/"
SUPP_EXT = ("pdf", "xlsx", "xls", "docx", "doc", "csv")
# Papers used in the 10-entry pilot; tuned on, so never evaluated on.
PILOT_PMIDS = {
    "24399048", "29579097", "26620638", "33008901", "27549339",
    "25628774", "27312235", "31474368", "24764514", "19883616",
}


def curl(url, out=None):
    cmd = ["curl", "-sSL", "--retry", "3", "--max-time", "600", url]
    if out:
        subprocess.run(cmd + ["-o", out], check=True)
        return None
    return subprocess.run(cmd, capture_output=True, check=True).stdout


def load_drugage():
    path = os.path.join(DATA, "drugage.csv")
    if not os.path.exists(path):
        zipfile.ZipFile(io.BytesIO(curl(DRUGAGE_URL))).extract("drugage.csv", DATA)
    rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    for i, r in enumerate(rows):
        r["row_id"] = i
    return rows


def pmid_to_pmcid(pmids):
    out = {}
    for i in range(0, len(pmids), 50):
        recs = json.loads(curl(IDCONV + ",".join(pmids[i:i + 50])))["records"]
        for rec in recs:
            if rec.get("pmcid"):
                out[str(rec["pmid"])] = rec["pmcid"]
    return out


def s3_listing(pmcid):
    xml = curl(S3 + "?list-type=2&prefix=%s." % pmcid).decode()
    keys = re.findall(r"<Key>([^<]+)</Key>", xml)
    if not keys:
        return pmcid, []
    latest = sorted({k.split("/")[0] for k in keys})[-1]
    return pmcid, [k for k in keys if k.startswith(latest + "/")]


def draw_sample(rows, pm2pmc):
    frame = [r for r in rows if r["pubmed_id"] in pm2pmc and r["pubmed_id"] not in PILOT_PMIDS]
    random.seed(SEED)
    random.shuffle(frame)
    per_paper, sample = collections.Counter(), []
    for r in frame:
        if per_paper[r["pubmed_id"]] >= CAP_PER_PAPER:
            continue
        per_paper[r["pubmed_id"]] += 1
        sample.append(dict(r, pmcid=pm2pmc[r["pubmed_id"]]))
        if len(sample) == N:
            break
    return sample


def download(pmcid, keys):
    for k in keys:
        fn = k.split("/")[-1]
        ext = fn.rsplit(".", 1)[-1].lower()
        own = fn.startswith(pmcid)
        if own and ext == "xml":
            sub = "papers"
        elif not own and ext in SUPP_EXT:
            sub = "supp"
        else:
            continue
        d = os.path.join(DATA, sub, pmcid)
        os.makedirs(d, exist_ok=True)
        if not os.path.exists(os.path.join(d, fn)):
            curl(S3 + k, os.path.join(d, fn))


def main():
    os.makedirs(DATA, exist_ok=True)
    rows = load_drugage()
    pm2pmc = pmid_to_pmcid(sorted({r["pubmed_id"] for r in rows}))
    with cf.ThreadPoolExecutor(8) as ex:
        listing = dict(ex.map(s3_listing, sorted(set(pm2pmc.values()))))
    pm2pmc = {p: c for p, c in pm2pmc.items() if listing.get(c)}
    sample = draw_sample(rows, pm2pmc)
    with open(os.path.join(DATA, "sample150.csv"), "w") as f:
        w = csv.DictWriter(f, fieldnames=list(sample[0].keys()))
        w.writeheader()
        w.writerows(sample)
    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda c: download(c, listing[c]), sorted({r["pmcid"] for r in sample})))
    print("entries", len(sample), "papers", len({r["pmcid"] for r in sample}))


if __name__ == "__main__":
    main()
