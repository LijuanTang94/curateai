"""Download the data for the committed splits: DrugAge and every pilot, dev and test paper.

1. Download DrugAge (HAGR) CSV and check it is the 2024-11 release the splits were drawn from.
2. Keep the committed split files (data/pilot10.json, data/dev30.csv, data/sample150.csv). They are in git, so a
   fresh clone has them and nothing is redrawn: a newer DrugAge release must not silently change the test set.
   Only if data/sample150.csv is missing is the test sample drawn again (steps 3-5).
3. Map every PubMed ID to a PMCID (PMC ID Converter API).
4. List which PMCIDs exist in the PMC Open Access S3 bucket (pmc-oa-opendata).
5. Draw the sample: seed 7380, max 3 entries per paper, pilot papers excluded.
6. Download each split paper's JATS XML + supplementary tables (pdf/xlsx/xls/docx/doc/csv) from that bucket.

How the three splits were drawn on 2026-09-23 (all from DrugAge 2024-11, shuffle entries with a seed, walk the list):
  pilot  entries whose PMID has any PMCID;          seed 7380, 1 per paper, first 10
  test   ... whose paper is in the S3 bucket, pilot papers excluded;          seed 7380, max 3 per paper, first 150
  dev    ... whose paper is in the S3 bucket, pilot and test papers excluded; seed 7381, max 3 per paper, first 30
PMC changes over time, so the PMCID map and bucket listing of that day are kept in data/idconv.json and
data/s3_listing.json (committed); --check-splits uses them and fetches only if they are missing.

Usage: python scripts/fetch_data.py                  (writes to data/, git-ignored apart from the split files)
       python scripts/fetch_data.py --check-splits   (redraws all three splits and compares; writes nothing)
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
import sys
import zipfile

DRUGAGE_ROWS = 3423  # the 2024-11 release every split was drawn from
SEED = 7380
N = 150
CAP_PER_PAPER = 3
DEV_SEED, DEV_N = 7381, 30
PILOT_N = 10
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


def draw(rows, pm2pmc, seed, n, cap, exclude=()):
    frame = [r for r in rows if r["pubmed_id"] in pm2pmc and r["pubmed_id"] not in exclude]
    random.seed(seed)
    random.shuffle(frame)
    per_paper, sample = collections.Counter(), []
    for r in frame:
        if per_paper[r["pubmed_id"]] >= cap:
            continue
        per_paper[r["pubmed_id"]] += 1
        sample.append(dict(r, pmcid=pm2pmc[r["pubmed_id"]]))
        if len(sample) == n:
            break
    return sample


def draw_sample(rows, pm2pmc):
    return draw(rows, pm2pmc, SEED, N, CAP_PER_PAPER, PILOT_PMIDS)


def frame_maps(rows):
    """(PMID -> PMCID for any PMC record, PMID -> PMCID for papers in the S3 bucket), from the 2026-09-23 snapshots."""
    idc_path, lst_path = os.path.join(DATA, "idconv.json"), os.path.join(DATA, "s3_listing.json")
    if os.path.exists(idc_path):
        any_pmc = {p: r["pmcid"] for p, r in json.load(open(idc_path)).items() if r.get("pmcid")}
    else:
        print("no data/idconv.json: asking the PMC ID Converter today, which may differ from 2026-09-23",
              file=sys.stderr)
        any_pmc = pmid_to_pmcid(sorted({r["pubmed_id"] for r in rows}))
    if os.path.exists(lst_path):
        listing = json.load(open(lst_path))
    else:
        print("no data/s3_listing.json: listing the S3 bucket today", file=sys.stderr)
        with cf.ThreadPoolExecutor(8) as ex:
            listing = dict(ex.map(s3_listing, sorted(set(any_pmc.values()))))
    return any_pmc, {p: c for p, c in any_pmc.items() if listing.get(c)}


def check_splits(rows):
    """Redraw pilot, test and dev from the snapshots and compare entry by entry with the committed files."""
    any_pmc, in_s3 = frame_maps(rows)
    row_of = {(r["pubmed_id"], r["compound_name"], r["species"], r["strain"], r["dosage"], r["gender"],
               r["avg_lifespan_change_percent"]): r["row_id"] for r in rows}
    pilot = draw(rows, any_pmc, SEED, PILOT_N, 1)
    test = draw_sample(rows, in_s3)
    dev = draw(rows, in_s3, DEV_SEED, DEV_N, CAP_PER_PAPER, PILOT_PMIDS | {r["pubmed_id"] for r in test})
    ok = True
    for name, drawn in (("pilot10.json", pilot), ("sample150.csv", test), ("dev30.csv", dev)):
        path = os.path.join(DATA, name)
        kept = json.load(open(path)) if name.endswith(".json") else list(csv.DictReader(open(path)))
        kept_ids = [row_of.get((r["pubmed_id"], r["compound_name"], r["species"], r["strain"], r["dosage"],
                                r["gender"], r["avg_lifespan_change_percent"])) for r in kept]
        same = kept_ids == [r["row_id"] for r in drawn]
        ok &= same
        print("%-14s %s (%d entries)" % (name, "same entries, same order" if same else "DIFFERENT", len(kept)))
    return ok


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


def redraw_sample(rows, path):
    pm2pmc = pmid_to_pmcid(sorted({r["pubmed_id"] for r in rows}))
    with cf.ThreadPoolExecutor(8) as ex:
        listing = dict(ex.map(s3_listing, sorted(set(pm2pmc.values()))))
    pm2pmc = {p: c for p, c in pm2pmc.items() if listing.get(c)}
    sample = draw_sample(rows, pm2pmc)
    with open(path, "w") as f:
        w = csv.DictWriter(f, fieldnames=list(sample[0].keys()))
        w.writeheader()
        w.writerows(sample)


def split_papers():
    """{split name: sorted PMCIDs} for every committed split file that exists."""
    out = {}
    for name in ("pilot10.json", "dev30.csv", "sample150.csv"):
        path = os.path.join(DATA, name)
        if not os.path.exists(path):
            print("missing %s (restore it from git; --check-splits shows how it was drawn)" % name, file=sys.stderr)
            continue
        entries = json.load(open(path)) if name.endswith(".json") else list(csv.DictReader(open(path)))
        out[name] = sorted({r["pmcid"] for r in entries})
    return out


def main():
    os.makedirs(DATA, exist_ok=True)
    rows = load_drugage()
    if len(rows) != DRUGAGE_ROWS:
        print("WARNING: data/drugage.csv has %d entries, not the %d of the 2024-11 release the splits come from. "
              "Scoring reads the whole file (EVAL_RULES section 8 A), so results can change; use the 2024-11 "
              "release to reproduce them." % (len(rows), DRUGAGE_ROWS), file=sys.stderr)
    sample_path = os.path.join(DATA, "sample150.csv")
    if not os.path.exists(sample_path):
        print("data/sample150.csv is missing: drawing the test sample again from this DrugAge release",
              file=sys.stderr)
        redraw_sample(rows, sample_path)
    splits = split_papers()
    ids = sorted({c for cs in splits.values() for c in cs})
    with cf.ThreadPoolExecutor(8) as ex:
        listing = dict(ex.map(s3_listing, ids))
    missing = [c for c in ids if not listing[c]]
    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda c: download(c, listing[c]), [c for c in ids if listing[c]]))
    for name, cs in splits.items():
        print("%s: %d papers" % (name, len(cs)))
    if missing:
        print("not in the PMC Open Access bucket:", " ".join(missing), file=sys.stderr)


if __name__ == "__main__":
    if "--check-splits" in sys.argv[1:]:
        sys.exit(0 if check_splits(load_drugage()) else 1)
    main()
