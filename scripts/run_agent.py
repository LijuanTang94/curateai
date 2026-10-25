"""Paper text -> LLM -> JSON list of lifespan experiments.

Prompt versions (CURATEAI_PROMPT, default v3):
  v2  single call; one avg field; evidence fields.
  v3  = v2 + (1) list EVERY tested dose/sex/strain/condition, even without numbers
           + (2) extra `condition` field; mean and median change reported separately
           + (3) automatic evidence check on every number, one retry call for rows that fail it.

Usage: python scripts/run_agent.py <split>
  split = pilot | dev | sample, optionally with suffix _wrongpaper (negative control: another paper)
          or _masked (memorisation control: the right paper with every number replaced by [NUM])
  CURATEAI_MODEL=claude-sonnet-5 for Claude (default qwen3:8b via Ollama)
  writes runs/<model>/<split>_<prompt version>/<gold pmcid>.json
"""
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

MODEL = os.environ.get("CURATEAI_MODEL", "qwen3:8b")
VERSION = os.environ.get("CURATEAI_PROMPT", "v3")
# "clean" (frozen default): our one-line system prompt, so behaviour comes only from our prompt;
# "claudecode": the CLI's own coding-assistant system prompt (dev v2/v3 were run with it; same dev scores).
SYSTEM_MODE = os.environ.get("CURATEAI_SYSTEM", "clean")
SYSTEM_CLEAN = "You extract structured data from scientific papers. Answer only from the document you are given."
NUM_CTX = 32768
IS_CLAUDE = MODEL.startswith("claude")
# local 32k context: ~20k tokens of paper; Claude has a long context, so effectively no truncation
MAX_CHARS = 600000 if IS_CLAUDE else 80000
MAX_OUT_TOKENS = 4096  # small models can loop on repeated rows; cap and salvage
SEED = 7380
ROOT = os.path.join(os.path.dirname(__file__), "..")
NR = "not reported"

FIELDS_V2 = ["compound", "species", "strain", "dosage", "sex",
             "average_lifespan_change_percent", "average_lifespan_evidence",
             "maximum_lifespan_change_percent", "maximum_lifespan_evidence"]
FIELDS_V3 = ["compound", "species", "strain", "dosage", "sex", "condition",
             "mean_lifespan_change_percent", "median_lifespan_change_percent", "average_lifespan_evidence",
             "maximum_lifespan_change_percent", "maximum_lifespan_evidence"]
FIELDS = FIELDS_V3 if VERSION == "v3" else FIELDS_V2
NUMERIC = {"mean_lifespan_change_percent": "average_lifespan_evidence",
           "median_lifespan_change_percent": "average_lifespan_evidence",
           "average_lifespan_change_percent": "average_lifespan_evidence",
           "maximum_lifespan_change_percent": "maximum_lifespan_evidence"}

SCHEMA = {
    "type": "object",
    "properties": {"experiments": {"type": "array", "items": {
        "type": "object",
        "properties": {f: {"type": "string"} for f in FIELDS},
        "required": FIELDS}}},
    "required": ["experiments"],
}

PROMPT_V2 = """You are curating a database of compounds that change lifespan in model organisms.
Read the paper below (main text, then supplementary material if available) and list EVERY experiment in which a compound (drug, extract, nutrient) was given
to an organism and its lifespan was measured. One entry per compound x species x strain x dosage x sex.

For each experiment return:
- compound: compound name as written in the paper
- species: Latin species name
- strain: strain or genotype of the organism
- dosage: dose with units
- sex: Male, Female, Hermaphrodite, Mixed, or Unknown
- average_lifespan_change_percent: percent change in mean/average lifespan vs control, a number like "14.2" or "-31"
- maximum_lifespan_change_percent: percent change in maximum lifespan vs control
- average_lifespan_evidence / maximum_lifespan_evidence: where the number comes from. Give the bracketed
  source label exactly as it appears in the document (e.g. [Table 2] or [Supplementary file mmc1.xlsx] +
  sheet name) followed by a short verbatim quote of the sentence or table row. If you computed the value,
  quote the treated and control numbers you used. Write "none" if the value is "not reported".

Use only what the paper states. If a value is not given in the text or tables, write "not reported".
Do not estimate values from figures. You may compute a percent change if the paper gives both the treated and
the control value: (treated - control) / control * 100.

PAPER:
"""

PROMPT_V3 = """You are curating a database of compounds that change lifespan in model organisms.
Read the paper below (main text, then supplementary material if available) and list EVERY experiment in which
a compound (drug, extract, nutrient) was given to an organism and its lifespan was measured.

Make one entry per distinct combination of compound x species x strain x dosage x sex x condition.
List EVERY dose, sex, strain and condition that was tested for lifespan, including those for which the paper
gives no lifespan number (fill the numbers with "not reported"). Do not skip doses that had no effect.

For each experiment return:
- compound: compound name as written in the paper; if the paper uses an abbreviation, give the full name too
- species: Latin species name
- strain: strain or genotype of the organism
- dosage: dose with units exactly as in the paper. When reading a table, take units from the column or row
  header and check that the number of decimal places matches the table.
- sex: Male, Female, Hermaphrodite, Mixed, or Unknown. When a table groups rows under a sex heading, use that heading.
- condition: anything else that distinguishes this experiment from other rows with the same dose
  (temperature, diet or food bacteria, germ-free, age at start of treatment, treatment duration, replicate
  or cohort). Write "standard" if nothing distinguishes it.
- mean_lifespan_change_percent: percent change in MEAN (average) lifespan vs control
- median_lifespan_change_percent: percent change in MEDIAN lifespan vs control
  (report mean and median separately exactly as the paper gives them; never convert one into the other)
- maximum_lifespan_change_percent: percent change in maximum lifespan vs control
- average_lifespan_evidence / maximum_lifespan_evidence: where the numbers come from. Give the bracketed
  source label as it appears in the document (e.g. [Table 2] or [Supplementary file mmc1.xlsx] + sheet name)
  followed by a short verbatim quote of the sentence or table row, copying the numbers exactly. If you computed
  a value, quote the treated and control numbers you used. Write "none" if all the numbers are "not reported".

Numbers are strings like "14.2" or "-31". Use only what the paper states. If a value is not given in the text or
tables, write "not reported". Do not estimate values from figures. You may compute a percent change if the
paper gives both the treated and the control value: (treated - control) / control * 100.

PAPER:
"""

RETRY_V3 = """You extracted lifespan experiments from the paper below. An automatic check could not confirm the
numbers in the rows listed under ROWS TO RECHECK: either the quoted evidence does not appear in the paper, or
the reported number is neither in the quote nor computable from the numbers in it.

Re-read the paper and return a corrected version of EACH of these rows, in the same order, with the same fields.
Copy the evidence quote verbatim from the paper. If the value is not actually stated in the text or tables,
write "not reported" and evidence "none". Do not add other rows.

ROWS TO RECHECK:
{rows}

PAPER:
"""

PROMPT = PROMPT_V3 if VERSION == "v3" else PROMPT_V2


def bioc_text(path):
    d = json.load(open(path))
    d = d[0] if isinstance(d, list) else d
    parts = []
    for p in d["documents"][0]["passages"]:
        if p["infons"].get("section_type") in ("REF", "REFERENCES") or p["infons"].get("type") == "ref":
            continue
        t = p.get("text", "").strip()
        if t:
            parts.append(("[TABLE] " if p["infons"].get("type", "").startswith("table") else "") + t)
    return "\n".join(parts)


def call_claude(prompt):
    """Claude via the Claude Code CLI (subscription). Runs in a fresh empty dir with tools disabled,
    so the model sees only the prompt, never the gold files. No temperature/seed control here."""
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_OAUTH_TOKEN"}
    with tempfile.TemporaryDirectory() as d:
        cmd = ["claude", "-p", "--model", MODEL, "--output-format", "json",
               "--json-schema", json.dumps(SCHEMA), "--no-session-persistence",
               "--disallowedTools", "Bash Read Write Edit Glob Grep WebFetch WebSearch Agent NotebookEdit"]
        if SYSTEM_MODE == "clean":
            cmd += ["--system-prompt", SYSTEM_CLEAN]
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=d, env=env, timeout=1800)
    r = json.loads(p.stdout)
    if r.get("is_error"):
        raise RuntimeError(r.get("result"))
    u = r.get("usage", {})
    return {"message": {"content": json.dumps(r.get("structured_output"))},
            "prompt_eval_count": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            + u.get("cache_creation_input_tokens", 0),
            "eval_count": u.get("output_tokens"), "cost_usd": r.get("total_cost_usd"),
            "model_ids": sorted((r.get("modelUsage") or {}).keys())}


def call(prompt):
    if IS_CLAUDE:
        return call_claude(prompt)
    body = {"model": MODEL, "stream": False, "format": SCHEMA, "think": False,
            "options": {"num_ctx": NUM_CTX, "num_predict": MAX_OUT_TOKENS, "temperature": 0, "seed": SEED},
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=1800))


def parse(raw):
    """Parse the model's JSON; if it was cut off, keep every complete experiment object. Dedupe rows."""
    try:
        exps = json.loads(raw)["experiments"]
        complete = True
    except (json.JSONDecodeError, KeyError, TypeError):
        exps, complete = [], False
        for m in re.finditer(r"\{[^{}]*\}", raw):
            try:
                exps.append(json.loads(m.group()))
            except json.JSONDecodeError:
                pass
    seen, out = set(), []
    for e in exps:
        k = json.dumps(e, sort_keys=True)
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out, complete, len(exps)


# ---------- improvement (3): automatic evidence check ----------

NUMTOK = re.compile(r"(?<![\w.])[-−–]?\d+(?:\.\d+)?")


def _nums(s):
    return [float(x.replace("−", "-").replace("–", "-")) for x in NUMTOK.findall(s or "")]


def _is_number(v):
    return bool(v) and v.strip().lower() != NR and bool(_nums(v))


def check_row(row, doc):
    """Returns a list of problems for the numeric fields of one row (empty list = passes).
    A number passes if its evidence quote (a) shares its numbers with the paper text and
    (b) contains the number itself, or two numbers from which it is computed as a percent change."""
    problems = []
    dose = _nums(row.get("dosage", ""))
    if dose and not _num_in_doc(dose[0], doc, NUMTOK.findall(row.get("dosage", ""))[0]):
        problems.append("dosage: number not found in paper")
    for field, ev_field in NUMERIC.items():
        v = row.get(field)
        if field not in row or not _is_number(v):
            continue
        ev = row.get(ev_field, "")
        val = _nums(v)[0]
        ev_nums = _nums(re.sub(r"\[[^\]]*\]", " ", ev))  # ignore numbers inside the source label
        if not ev or ev.strip().lower() == "none" or not ev_nums:
            problems.append(field + ": no evidence")
            continue
        ev_raw = NUMTOK.findall(re.sub(r"\[[^\]]*\]", " ", ev))
        found = [n for n, raw in zip(ev_nums, ev_raw) if _num_in_doc(n, doc, raw)]
        if len(found) < max(1, 0.6 * len(ev_nums)):
            problems.append(field + ": quoted numbers not found in paper")
            continue
        if any(abs(n - val) <= 0.05 for n in ev_nums):
            continue
        pos = [n for n in ev_nums if n > 0]
        if any(abs((a - b) / b * 100 - val) <= 0.15 for a in pos for b in pos if a != b):
            continue
        if any(abs((a - 1) * 100 - val) <= 0.15 for a in pos if 0 < a < 5):  # ratio form, e.g. 1.14
            continue
        problems.append(field + ": value not in quote and not computable from it")
    return problems


_DOC_NUMS = {}


def _doc_numbers(doc):
    """Sorted absolute values of every number in the document (cached per document)."""
    key = id(doc)
    if key not in _DOC_NUMS:
        _DOC_NUMS.clear()
        _DOC_NUMS[key] = sorted({abs(x) for x in _nums(doc)})
    return _DOC_NUMS[key]


def _num_in_doc(n, doc, raw=None):
    """True if some number in the paper rounds to n at n's own precision
    (spreadsheets store 27.379500207 and the model quotes 27.38)."""
    import bisect
    dec = len(raw.split(".")[1]) if raw and "." in raw else (len(("%g" % abs(n)).split(".")[1]) if "." in ("%g" % abs(n)) else 0)
    tol = 0.5 * 10 ** -dec + 1e-9
    xs = _doc_numbers(doc)
    i = bisect.bisect_left(xs, abs(n) - tol)
    return i < len(xs) and xs[i] <= abs(n) + tol


def verify_and_retry(exps, doc):
    """Check every row; send the failing rows back once. Returns (rows, log)."""
    bad = [(i, check_row(e, doc)) for i, e in enumerate(exps)]
    bad = [(i, p) for i, p in bad if p]
    log = {"rows_checked": len(exps), "rows_failed": len(bad), "problems": [p for _, p in bad]}
    if not bad:
        return exps, log
    rows_json = json.dumps([exps[i] for i, _ in bad], indent=1, ensure_ascii=False)
    r = call(RETRY_V3.format(rows=rows_json) + doc[:MAX_CHARS])
    fixed, _, _ = parse(r["message"]["content"])
    log["retry_cost_usd"] = r.get("cost_usd")
    log["retry_rows_returned"] = len(fixed)
    out = list(exps)
    if len(fixed) == len(bad):
        for (i, _), f in zip(bad, fixed):
            out[i] = dict(f, _retried=True, _failed_check=check_row(f, doc))
    else:  # model did not return one row per flagged row: keep originals, but mark them
        for i, p in bad:
            out[i] = dict(exps[i], _failed_check=p)
    log["rows_still_failing"] = sum(1 for e in out if e.get("_failed_check"))
    return out, log


# ---------- data ----------

def paper_text(pmcid):
    """Preprocessed input (JATS main text + supplementary, see preprocess.py); BioC main text as fallback."""
    p = os.path.join(ROOT, "data", "inputs", pmcid + ".md")
    if os.path.exists(p):
        return open(p).read()
    return bioc_text(os.path.join(ROOT, "data", "fulltext", pmcid + ".json"))


def mask_numbers(text):
    """Memorisation control: every number in the paper becomes [NUM], so any lifespan value the model
    still writes down cannot have been read from the document."""
    return re.sub(r"\d+(?:[.,]\d+)*", "[NUM]", text)


def gold_file(split):
    base = split.replace("_wrongpaper", "").replace("_masked", "")
    return {"pilot": "pilot10.json", "dev": "dev30.csv", "sample": "sample150.csv"}[base]


def load_gold(split):
    f = os.path.join(ROOT, "data", gold_file(split))
    return json.load(open(f)) if f.endswith(".json") else list(csv.DictReader(open(f)))


def load_items(split):
    """Returns (gold pmcid, pmcid whose text is fed). *_wrongpaper = negative control: each gold entry
    is paired with a different paper (fixed rotation by one), so agreement should collapse to ~0."""
    ids = sorted({r["pmcid"] for r in load_gold(split)})  # *_masked: right paper, numbers masked (see main)
    fed = ids[1:] + ids[:1] if split.endswith("_wrongpaper") else ids
    return list(zip(ids, fed))


def main(split):
    tag = "%s_%s" % (split, VERSION) + ("_clean" if SYSTEM_MODE == "clean" else "")
    out_dir = os.path.join(ROOT, "runs", MODEL.replace(":", "_"), tag)
    os.makedirs(out_dir, exist_ok=True)
    for gold_id, fed_id in load_items(split):
        out = os.path.join(out_dir, gold_id + ".json")
        if os.path.exists(out):
            continue
        text = paper_text(fed_id)
        masked = split.endswith("_masked")
        if masked:
            text = mask_numbers(text)
        truncated = len(text) > MAX_CHARS
        t0 = time.time()
        r = call(PROMPT + text[:MAX_CHARS])
        exps, complete, n_raw = parse(r["message"]["content"])
        vlog = None
        if VERSION == "v3" and not masked:  # with no numbers left every row would fail the check
            exps, vlog = verify_and_retry(exps, text)
        json.dump({"pmcid": gold_id, "fed_pmcid": fed_id, "model": MODEL, "model_ids": r.get("model_ids"),
                   "prompt_version": VERSION, "system_prompt": SYSTEM_MODE,
                   "chars": len(text), "truncated": truncated,
                   "prompt_tokens": r.get("prompt_eval_count"), "seconds": round(time.time() - t0, 1),
                   "output_tokens": r.get("eval_count"), "cost_usd": r.get("cost_usd"),
                   "json_complete": complete, "n_rows_raw": n_raw, "verification": vlog,
                   "raw": r["message"]["content"], "experiments": exps},
                  open(out, "w"), indent=1, ensure_ascii=False)
        print(gold_id, "chars", len(text), "rows", n_raw, "->", len(exps),
              "verify", None if vlog is None else (vlog["rows_failed"], vlog.get("rows_still_failing", 0)),
              "sec", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "pilot")
