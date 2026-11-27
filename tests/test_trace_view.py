"""trace_view on a hand-made run, without Claude. Run: python tests/test_trace_view.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import papers_server as P  # noqa: E402
import run_agent as R  # noqa: E402
import trace_view as T  # noqa: E402

NECTARINE = "PMC3090488"


def fake_run(d, calls, events=()):
    base = os.path.join(d, NECTARINE)
    json.dump({"pmcid": NECTARINE, "fed_pmcid": NECTARINE, "condition": "nav", "split_suffix": "", "experiments": []},
              open(base + ".json", "w"))
    with open(base + ".tools.jsonl", "w") as fh:
        for c in calls:
            fh.write(json.dumps(c) + "\n")
    with open(base + ".stream.jsonl", "w") as fh:
        for e in events:
            fh.write(json.dumps(e) + "\n")


def call(tool, args, limited=False):
    return {"i": 1, "t": 0, "ms": 0, "tool": tool, "args": args, "result_chars": 10, "limited": limited, "result_head": ""}


def test_seen_tracks_pages_and_searches():
    paper = P.Paper(R.paper_text(NECTARINE))
    table = next(it for it in paper.items if it["label"] == "Table 1")
    needle = table["lines"][-1][:30]
    with tempfile.TemporaryDirectory() as d:
        fake_run(d, [call("search", {"query": "nothing like this"})])
        assert not any(p["page_opened"] for p in T.seen(d, NECTARINE, needle))
        fake_run(d, [call("open_item", {"item_id": table["id"], "start": 0}),
                     call("search", {"query": needle[:12]})])
        places = [p for p in T.seen(d, NECTARINE, needle) if p["item"] == table["id"]]
        assert places and places[0]["page_opened"] and places[0]["found_by_search"] == [needle[:12]]
        fake_run(d, [call("open_item", {"item_id": table["id"], "start": 0}, limited=True)])
        assert not any(p["page_opened"] for p in T.seen(d, NECTARINE, needle))


def test_steps_pair_calls_with_log_lines():
    events = [{"type": "assistant", "message": {"content": [
        {"type": "thinking", "thinking": "", "signature": "x"},
        {"type": "text", "text": "Opening the table."},
        {"type": "tool_use", "name": "mcp__papers__open_item", "input": {"item_id": "t01"}},
        {"type": "tool_use", "name": "mcp__papers__python", "input": {"code": "print(1)"}}]}}]
    calls = [call("open_item", {"item_id": "t01"}), dict(call("python", {"code": "print(1)"}), result="1")]
    out = T.steps(calls, events)
    assert [s[0] for s in out] == ["note", "call", "call"]
    assert out[1][3]["tool"] == "open_item" and out[2][3]["result"] == "1"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(len(tests), "tests passed")
