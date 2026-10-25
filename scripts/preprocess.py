"""Build one agent-input document per paper: JATS main text + supplementary tables, with source labels.

main text      : PMC JATS XML (publisher-structured; tables kept as Markdown)
xlsx/xls/csv   : openpyxl / xlrd / csv  -> Markdown tables
docx           : python-docx (tables kept)
doc            : macOS textutil -> plain text
pdf            : Docling (layout + TableFormer + OCR), CPU; cached in data/supp_md/

Every block starts with a label such as [Table 2] or [Supplementary file mmc3.xlsx, sheet S2B]
so the agent can cite where each number came from.

Usage: .venv/bin/python scripts/preprocess.py            (all papers under data/papers/)
       .venv/bin/python scripts/preprocess.py PMC123...  (selected papers)
"""
import csv
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "data")
# per-file caps so one file (e.g. a 5 MB RNA-seq sheet) cannot swamp the input;
# files that mention lifespan/survival get a larger budget (a gold row sat at char ~70k of such a file)
MAX_SUPP_FILE_CHARS_LIFESPAN = 150000
MAX_SUPP_FILE_CHARS_OTHER = 30000
MAX_SUPP_TOTAL_CHARS = 400000
MAX_ROWS = 20000              # safety only; the real budget is characters (a gold row sat at row 833)
LIFESPAN_WORDS = ("lifespan", "life span", "survival", "longevity", "life expectancy")


# ---------- main text (JATS) ----------

def text(el):
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


def md_table(rows):
    rows = [[c.replace("|", "/").replace("\n", " ").strip() for c in r] for r in rows if any(c.strip() for c in r)]
    if not rows:
        return ""
    w = max(len(r) for r in rows)
    rows = [r + [""] * (w - len(r)) for r in rows]
    keep = [j for j in range(w) if any(r[j] for r in rows)]  # drop all-empty columns
    rows = [[r[j] for j in keep] for r in rows]
    w = len(keep)
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * w]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)


def jats_table(tw):
    rows = []
    for tr in tw.iter("tr"):
        rows.append([text(c) for c in tr if c.tag in ("td", "th")])
    return md_table(rows)


def jats_main(path):
    root = ET.parse(path).getroot()
    for el in root.iter():            # drop namespace prefixes (xlink:, mml:)
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    out = []
    title = root.find(".//article-meta/title-group/article-title")
    out.append("[Title] " + text(title))
    ab = root.find(".//article-meta/abstract")
    if ab is not None:
        out.append("[Abstract] " + text(ab))
    body = root.find(".//body")
    if body is None:
        body = ET.Element("body")

    def walk(node, section):
        for ch in node:
            if ch.tag in ("sec", "app", "app-group"):
                t = text(ch.find("title"))
                walk(ch, (section + " > " + t) if section else t)
            elif ch.tag == "p":
                # tables/figures can sit inside a <p>; emit them as their own blocks
                inner = [x for x in ch if x.tag in ("table-wrap", "fig")]
                for x in inner:
                    ch.remove(x)
                if text(ch):
                    out.append("[%s] %s" % (section or "Body", text(ch)))
                walk_nodes(inner, section)
            elif ch.tag in ("table-wrap", "fig"):
                walk_nodes([ch], section)
            elif ch.tag == "preformat":  # scanned back-issue articles: PMC puts the OCR full text here
                out.append("[%s] %s" % ("OCR full text" if ch.get("preformat-type") == "pmc-ocr-text"
                                        else (section or "Body"), "".join(ch.itertext()).strip()))

    def walk_nodes(nodes, section):
        for x in nodes:
            label = text(x.find("label")) or ("Table" if x.tag == "table-wrap" else "Figure")
            cap = text(x.find("caption"))
            if x.tag == "table-wrap":
                foot = text(x.find("table-wrap-foot"))
                out.append("[%s] %s\n%s%s" % (label, cap, jats_table(x), ("\n" + foot) if foot else ""))
            else:
                out.append("[%s caption] %s" % (label, cap))

    walk(body, "")
    # appendix-like sections in <back> can hold tables too (walk() skips ref-list, ack, fn-group)
    for back in root.iter("back"):
        walk(back, "Back")
    # many publishers put tables and figures in <floats-group> after the body, not inside it
    for grp in root.iter("floats-group"):
        walk_nodes([x for x in grp.iter() if x.tag in ("table-wrap", "fig")], "Floats")
    return "\n\n".join(out)


# ---------- supplementary files ----------

def sheet_rows_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        rows = []
        for i, r in enumerate(ws.iter_rows(values_only=True)):
            if i >= MAX_ROWS:
                break
            rows.append(["" if c is None else str(c) for c in r])
        yield ws.title, rows


def sheet_rows_xls(path):
    import xlrd
    wb = xlrd.open_workbook(path)
    for ws in wb.sheets():
        yield ws.name, [[str(c) for c in ws.row_values(i)] for i in range(min(ws.nrows, MAX_ROWS))]


def docx_text(path):
    import docx
    d = docx.Document(path)
    out = [p.text for p in d.paragraphs if p.text.strip()]
    for i, t in enumerate(d.tables, 1):
        out.append("[table %d]\n%s" % (i, md_table([[c.text for c in row.cells] for row in t.rows])))
    return "\n\n".join(out)


_docling = None


def pdf_markdown(path, pmcid):
    cache = os.path.join(DATA, "supp_md", pmcid, os.path.basename(path) + ".md")
    if os.path.exists(cache):
        return open(cache).read()
    global _docling
    if _docling is None:
        from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption
        po = PdfPipelineOptions(do_ocr=True, do_table_structure=True)
        po.accelerator_options = AcceleratorOptions(device=AcceleratorDevice.CPU)  # MPS lacks float64
        _docling = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=po)})
    md = _docling.convert(path).document.export_to_markdown()
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    open(cache, "w").write(md)
    return md


def supp_blocks(pmcid, log):
    d = os.path.join(DATA, "supp", pmcid)
    if not os.path.isdir(d):
        return []
    blocks = []
    for fn in sorted(os.listdir(d)):
        p = os.path.join(d, fn)
        ext = fn.rsplit(".", 1)[-1].lower()
        try:
            if ext in ("xlsx", "xls"):
                gen = sheet_rows_xlsx(p) if ext == "xlsx" else sheet_rows_xls(p)
                body = "\n\n".join("[sheet %s]\n%s" % (name, md_table(rows)) for name, rows in gen)
            elif ext == "csv":
                rows = list(csv.reader(open(p, encoding="utf-8", errors="replace")))[:MAX_ROWS]
                body = md_table(rows)
            elif ext == "docx":
                body = docx_text(p)
            elif ext == "doc":
                body = subprocess.run(["textutil", "-convert", "txt", "-stdout", p],
                                      capture_output=True, text=True).stdout
            elif ext == "pdf":
                body = pdf_markdown(p, pmcid)
            else:
                continue
        except Exception as e:  # a broken supplement should not kill the paper
            log.append({"file": fn, "error": repr(e)[:200]})
            continue
        n = len(body)
        lifespan = any(w in body.lower() for w in LIFESPAN_WORDS)
        cap = MAX_SUPP_FILE_CHARS_LIFESPAN if lifespan else MAX_SUPP_FILE_CHARS_OTHER
        if n > cap:
            body = body[:cap] + "\n[... truncated ...]"
        log.append({"file": fn, "chars": n, "lifespan_related": lifespan, "truncated": n > cap})
        blocks.append("[Supplementary file %s]\n%s" % (fn, body))
    return blocks


def build(pmcid):
    xml = [f for f in os.listdir(os.path.join(DATA, "papers", pmcid)) if f.endswith(".xml")][0]
    main = jats_main(os.path.join(DATA, "papers", pmcid, xml))
    log = []
    supp, total = [], 0
    # If the total budget binds, keep lifespan-related files first (documented selection heuristic).
    blocks = sorted(supp_blocks(pmcid, log),
                    key=lambda b: (not any(w in b.lower() for w in LIFESPAN_WORDS), len(b)))
    for b in blocks:
        if total + len(b) > MAX_SUPP_TOTAL_CHARS:
            log.append({"dropped_block_chars": len(b)})
            continue
        supp.append(b)
        total += len(b)
    doc = "# MAIN TEXT\n\n" + main + ("\n\n# SUPPLEMENTARY MATERIAL\n\n" + "\n\n".join(supp) if supp else "")
    os.makedirs(os.path.join(DATA, "inputs"), exist_ok=True)
    open(os.path.join(DATA, "inputs", pmcid + ".md"), "w").write(doc)
    return {"pmcid": pmcid, "main_chars": len(main), "supp_chars": total, "files": log}


if __name__ == "__main__":
    ids = sys.argv[1:] or sorted(os.listdir(os.path.join(DATA, "papers")))
    manifest_path = os.path.join(DATA, "inputs_manifest.json")
    manifest = json.load(open(manifest_path)) if os.path.exists(manifest_path) else {}
    for pmcid in ids:
        m = build(pmcid)
        manifest[pmcid] = m
        json.dump(manifest, open(manifest_path, "w"), indent=1)
        print(pmcid, "main", m["main_chars"], "supp", m["supp_chars"],
              "trunc", sum(1 for f in m["files"] if f.get("truncated")),
              "err", sum(1 for f in m["files"] if "error" in f), flush=True)
