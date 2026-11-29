"""Tool tests without Claude (AGENT_DESIGN.md section 9, step 1). Run: python tests/test_papers_server.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import papers_server as P  # noqa: E402
import run_agent as R  # noqa: E402

NECTARINE = "PMC3090488"
DEV_PAPERS = [NECTARINE, "PMC5741975"]  # both dev; PMC5741975 also has supplementary tables (7 xls)


def paper(pmcid):
    return P.Paper(R.paper_text(pmcid))


def test_parts_rejoin_to_the_paper():
    for pmcid in DEV_PAPERS:
        p = paper(pmcid)
        assert "\n".join(it["text"] for it in p.items) == p.text, pmcid
        assert len({it["id"] for it in p.items}) == len(p.items)


def test_nectarine_has_table_1():
    p = paper(NECTARINE)
    assert any(it["label"] == "Table 1" and it["kind"] == "table" for it in p.items)
    assert "Table 1" in p.list_contents()


def test_open_item_pages_without_losing_text():
    p = paper(NECTARINE)
    it = max(p.items, key=lambda x: len(x["text"]))
    got, start = "", 0
    while True:
        out = p.open_item(it["id"], start)
        body = out.split("\n", 1)[1]
        if "\n(more: call open_item(" in body:
            body, more = body.rsplit("\n(more: call open_item(", 1)
            got += body
            start = int(more.split("start=")[1].rstrip(")"))
        else:
            got += body
            break
    assert got == it["text"]
    assert "unknown id" in p.open_item("zz99")


def test_search_reports_item_ids():
    p = paper(NECTARINE)
    out = p.search("nectarine")
    ids = {it["id"] for it in p.items}
    lines = [l for l in out.split("\n") if not l.startswith("(")]
    assert lines and all(l.split(" ", 1)[0] in ids for l in lines)
    assert "17.6" not in p.text  # the gold is only computable from Table 1, so the agent has to calculate it


def test_python_tool():
    assert P.run_python("print((20-17)/17*100)").startswith("17.6")
    assert "timed out" in P.run_python("while True: pass")
    assert "no output" in P.run_python("x = 1")


def row(**kw):
    r = {f: "not reported" for f in P.FIELDS}
    r.update(compound="Nectarine", species="Drosophila melanogaster", strain="Canton S", dosage="4%", sex="Male",
             condition="standard", average_lifespan_evidence="none", maximum_lifespan_evidence="none", uncertainty="none")
    r.update(kw)
    return r


def test_submit_format_check_and_one_retry():
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "sub.json")
        s = P.Session(paper(NECTARINE), out_path=out, log_path=os.path.join(d, "log.jsonl"))
        assert "not accepted" in s.submit([{"compound": "x"}])
        bad = row(mean_lifespan_change_percent="99.9", average_lifespan_evidence="[Table 1] 123.4 vs 456.7")
        first = s.submit([bad])
        assert "could not be matched" in first and not os.path.exists(out)
        assert s.submit([bad]) == "submitted"
        saved = json.load(open(out))
        assert saved["submit_attempts"] == 2 and saved["experiments"][0]["_failed_check"]
        assert s.submit([bad]) == "already submitted"


def test_submit_clean_rows_pass_first_time():
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "sub.json")
        s = P.Session(paper(NECTARINE), out_path=out)
        assert s.submit([row()]) == "submitted"


def test_step_limit():
    s = P.Session(paper(NECTARINE), step_limit=2)
    for _ in range(2):
        assert "step limit" not in s.call("search", {}, lambda: "ok")
    assert "step limit reached" in s.call("search", {}, lambda: "ok")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(len(tests), "tests passed")
