# 9.4 sensitivity analysis and NAV step limit (exploratory, after the test was scored)

Yuemeng, 2026-11-28. Scored once with the frozen rules (438f4cb), after 9z. Everything here is exploratory: the
main result stays as in 9z (a timed-out paper is `not_found`, `AGENT_DESIGN.md` section 6).

## 1. First submission instead of a timeout while fixing

13 runs submitted once, had rows sent back by the evidence check, and hit the 600 s limit while fixing
(FT 7, NAV 6). Their first submission is in `*.stream.jsonl`. Here each of them replaces the timed-out run;
rows that failed the check keep a `_failed_check` mark, as the server does on a second submission.

Rebuild and score:

```bash
python scripts/run_stats.py sample --export-first      # runs/claude-sonnet-5/sample_{ft,nav}_firstsub/
python scripts/evaluate.py runs/claude-sonnet-5/sample_ft_firstsub data/sample150.csv
python scripts/evaluate.py runs/claude-sonnet-5/sample_nav_firstsub data/sample150.csv
python scripts/metrics.py compare runs/claude-sonnet-5/sample_ft runs/claude-sonnet-5/sample_ft_firstsub data/sample150.csv
```

Raw output: `eval_claude-sonnet-5_sample_{ft,nav}_firstsub.txt`, `compare_firstsub.txt`, `firstsub_detail.txt`.

**Accuracy, 150 entries, primary (95% CI)**

| field | FT0 | FT | FT, first submission | NAV | NAV, first submission |
|---|---|---|---|---|---|
| compound | 93% | 80% | 87% | 77% | 85% |
| avg (n 149) | 58% (47–68) | 46% (36–57) | 51% (41–62) | 45% (35–56) | 50% (39–60) |
| max (n 65) | 65% (49–79) | 55% (39–72) | 66% (51–80) | 48% (31–65) | 58% (42–75) |

**Paired bootstrap (by paper, `metrics.py compare`), B − A in points**

| A → B | numeric (avg + max, n 214) | names (compound + species, n 300) |
|---|---|---|
| FT → FT, first submission | +6.5 (+0.9 to +14.1) | +7.0 (+1.9 to +13.8) |
| NAV → NAV, first submission | +6.5 (+0.0 to +14.5) | +7.3 (+1.9 to +14.1) |
| FT0 → FT, first submission | −4.2 (−9.6 to +0.4) | −6.7 (−13.8 to −0.7) |
| FT0 → NAV, first submission | −7.5 (−13.6 to −2.1) | −9.7 (−16.7 to −3.7) |
| FT, first → NAV, first | −3.3 (−7.2 to +0.0) | −3.0 (−6.0 to −0.6) |

(9z for comparison: FT − FT0 numeric −10.7, names −13.7; NAV − FT numeric −3.3, names −3.3.)

**Only the entries of the replaced papers**

| | papers | entries | numeric: FT0 | numeric: first submission | names: FT0 | names: first submission |
|---|---|---|---|---|---|---|
| FT | 7 | 14 | 13/25 | 12/25 | 25/28 | 19/28 |
| NAV | 6 | 12 | 14/24 | 14/24 | 23/24 | 21/24 |

What it says:
- The timeouts while fixing hid about 6.5 numeric points in both FT and NAV. On those papers the first
  submission was about as accurate on numbers as FT0 on the same entries; the main result counts them as 0.
- With them back, FT is no longer clearly below FT0 on numbers (−4.2, CI includes 0), but still on names.
  NAV stays below FT0. What is left is mostly the papers that timed out **before** any checked submission:
  FT 3 (PMC3135594, PMC6548519, PMC6925072), NAV 5 (the same three plus PMC4328591, PMC5242296). These are
  long papers (62k–340k characters) and have no answer to put back.
- FT vs NAV hardly moves (−3.3 numeric either way): the timeouts hit both about equally.
- Read with 9za: the 600 s limit was set on dev, where FT saw truncated text, and FT0 had no real time limit.
  This analysis shows how much of the FT0 − FT gap that asymmetry explains; it does not make the comparison clean.

## 2. NAV runs that hit the 40-call limit (9za point 5)

| paper | chars | limit hit at | refused calls after the limit | outcome | effect |
|---|---|---|---|---|---|
| PMC3449239 | 49,562 | 52 s (26 opens, 13 searches, 0 Python) | 11 | completed, 8 rows | **hurt**: never reached the 25 mM rows of Table S3; the gold row is missing, avg wrong (FT0 and FT right). Several rows say "not reported" for doses it had not opened |
| PMC3955372 | 198,724 | 141 s | 6 | completed, 76 rows | none visible: avg wrong in all three conditions |
| PMC4270464 | 223,464 | 43 s (35 opens) | 2 | completed, 27 rows | none: right, like FT0 and FT |
| PMC4328591 | 108,446 | 260 s | 1 | timed out before submitting | FT timed out on this paper as well |

- The limit binds early (43–260 s of 600): on these papers NAV spends its 40 calls on reading, and Python counts
  against the same budget, so after the limit it can neither read nor compute.
- Agents kept calling tools after the limit (1–11 refused calls) before submitting.
- 1 of 4 shows a clear loss (missing rows it never got to read). With n = 4 this is a case list, not a rate.
