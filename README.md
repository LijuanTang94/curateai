# CurateAI

**Can an Agent Reproduce a Hand-Curated Scientific Database?** CSYE 7380 final project, Lijuan Tang and Yuemeng Zheng.

DrugAge is a hand-curated database of lifespan-extending compounds. We give Claude Sonnet 5 the open-access source paper of a DrugAge entry and ask it to fill in the same fields the curators did (compound, species, strain, dose, sex, percent change in average and maximum lifespan), then score every field against DrugAge. Three conditions differ only in how the model reads the paper:

| Condition | Run directory | What the model gets |
|---|---|---|
| FT0 | `runs/claude-sonnet-5/<split>_v3_clean/` | the full text in one call |
| FT | `runs/claude-sonnet-5/<split>_ft/` | the full text plus a Python tool and a submit tool |
| NAV | `runs/claude-sonnet-5/<split>_nav/` | only the paper ID, plus tools to list, open and search its sections |

Research question: on 150 randomly sampled DrugAge entries with open-access papers, how much lower is the model's agreement on quantitative lifespan fields than on categorical fields, and does navigating the paper narrow or widen that gap? The report is `report/REPORT_DRAFT.md` (PDF: `report/REPORT_DRAFT.pdf`).

## Data sources

| Source | What we use | How it is obtained |
|---|---|---|
| [DrugAge](https://genomics.senescence.info/drugs/) (Human Ageing Genomic Resources), release 2024-11, 3,423 entries | the gold values | `scripts/fetch_data.py` downloads `dataset.zip` and warns if the row count is not 3,423 |
| [PMC Open Access](https://pmc.ncbi.nlm.nih.gov/tools/openftlist/) subset, S3 bucket `pmc-oa-opendata` | article XML and supplementary files for every pilot, dev and test paper | `scripts/fetch_data.py` (PMID to PMCID through the NCBI ID converter, then the S3 bucket) |
| NCBI ID converter and S3 listing, snapshot of 2026-09-23 | to redraw and check the splits | committed as `data/idconv.json` and `data/s3_listing.json` |
| NCBI esummary publication years, snapshot of 2026-09-24 | open-access sampling bias (`OA_BIAS.md`) | committed as `data/pub_years.json` |

Papers, supplements, the DrugAge CSV and the preprocessed inputs are not committed; `fetch_data.py` and `preprocess.py` recreate them. What is committed in `data/`: the split files (`pilot10.json`, `dev30.csv`, `sample150.csv`), their strata and probe lists, the snapshots above, and `inputs_sha256.txt`, the hashes of the exact inputs the runs used.

Splits (drawn 2026-09-23 from DrugAge 2024-11; details at the top of `fetch_data.py`):

- test: 150 entries from 97 papers in the S3 bucket, seed 7380, at most 3 per paper, pilot papers excluded
- dev: 30 entries, seed 7381, pilot and test papers excluded
- pilot: 10 entries, seed 7380, one per paper

## Repository layout

| Path | Contents |
|---|---|
| `scripts/` | download, preprocessing, the three conditions, baselines, scoring, analysis, annotation tools; `scripts/pilot/` holds the two September pilot screening scripts (PILOT_SCREEN.md), which no result in the report uses |
| `runs/` | raw output of every run; `baseline_prior/` and `baseline_regex/` hold the two non-LLM baselines |
| `analysis/` | scoring output (`test_scores/`), run statistics and figures |
| `annotation/` | annotation guide, label exports, agreement and discussion records, web annotation bench (`web/`) |
| `tests/` | unit tests that do not call Claude |
| `report/` | report draft and PDF, slide outline |
| `EVAL_RULES.md`, `ANALYSIS_PLAN.md` | scoring rules and analysis plan, frozen before the test set was scored (in Chinese) |
| `AGENT_DESIGN.md`, `OA_BIAS.md`, `PROJECT_LOG.md` | agent design, open-access sampling bias, and a dated log of every decision (in Chinese) |

## Setup

Python 3.13 on macOS or Linux.

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-lock.txt   # all 124 packages at the versions that produced the inputs; includes Docling and torch
                                       # requirements.txt pins only the 7 direct dependencies
python scripts/fetch_data.py        # DrugAge and all pilot, dev and test papers into data/
python scripts/preprocess.py        # article XML and supplements -> data/inputs/<PMCID>.md
```

- `fetch_data.py` never redraws a split that is already in the repository. `python scripts/fetch_data.py --check-splits` redraws all three from the committed snapshots and compares them entry by entry, without writing anything.
- Preprocessing PDF supplements depends on the PDF and OCR stack. With `requirements-lock.txt`, a clean clone on 2026-12-05 re-created 130 of the 135 inputs byte for byte; of the other 5, three differ only in whitespace, one because the file PMC serves has changed since September (PMC1566629), and one has the same words in a different order (PMC5766080). With `requirements.txt` alone, newer PDF libraries change 42 inputs. To check your inputs against the ones the runs used: `cd data/inputs && shasum -a 256 -c ../inputs_sha256.txt`. Rescoring does not need the inputs.
- On a Mac, from a fresh clone: installing takes about 30 seconds with a warm pip cache, downloading about 1 minute, preprocessing the 135 papers 12 to 40 minutes (about 12 in one clean run, 39 in another on 2026-12-08), mostly OCR of PDF supplements.

## Reproduce the results

There are two levels. **Rescoring** uses only the raw outputs in `runs/` and never calls a model; every number in the report comes from this level. **Rerunning the model** needs a logged-in `claude` CLI and usage quota, and its output will not be identical, because the CLI does not expose temperature or seed.

### Rescore (no model calls)

```bash
python scripts/evaluate.py runs/claude-sonnet-5/sample_v3_clean data/sample150.csv   # FT0
python scripts/evaluate.py runs/claude-sonnet-5/sample_ft data/sample150.csv         # FT
python scripts/evaluate.py runs/claude-sonnet-5/sample_nav data/sample150.csv        # NAV
python scripts/evaluate.py runs/baseline_regex/sample_v1 data/sample150.csv          # regex baseline
python scripts/evaluate.py runs/baseline_prior/sample_v1 data/sample150.csv          # prior baseline
```

Use `dev` instead of `sample` and `data/dev30.csv` for the dev set. `evaluate.py` needs only `data/drugage.csv` and `runs/`. `metrics.py` on the FT and NAV runs, `checker_sensitivity.py` and the tests also read the preprocessed papers in `data/inputs/`, to tell numbers printed in a paper from numbers the agent computed.

### Where each result in the report comes from

| Report result | Command | Output in the repository |
|---|---|---|
| Table 1: per-field agreement with 95% CIs | `evaluate.py` and `metrics.py` as above, per condition | `analysis/test_scores/eval_*.txt`, `metrics_sample_*.txt` |
| Numeric vs categorical gap within each condition (paper bootstrap) | `python scripts/exploratory_gap.py --out analysis/exploratory/gap_analyses.md`, section 0 (reproduces the frozen numbers in PROJECT_LOG 9z) | `analysis/exploratory/gap_analyses.md` |
| FT vs FT0, NAV vs FT (paired bootstrap) | `python scripts/metrics.py compare <run A> <run B> data/sample150.csv` | `analysis/test_scores/compare_*.txt` |
| Timeouts and the 84 papers all three finished | from the `evaluate.py` output (PROJECT_LOG 9z); no separate script | `analysis/test_scores/timeout_impact.txt` |
| Wrong-paper and masked-number controls | `evaluate.py` on `runs/claude-sonnet-5/sample_wrongpaper_v3_clean` and `sample_masked_v3_clean` | `analysis/test_scores/eval_*wrongpaper*.txt`, `eval_*masked*.txt` |
| Edited-gold probe | `python scripts/metrics.py runs/claude-sonnet-5/sample_probe_<ft\|nav> data/sample150.csv --probe data/sample150_probe.csv` | printed; per-probe detail from the scoring session (PROJECT_LOG 9z) in `analysis/test_scores/probe_detail.txt` |
| Sent-back rows, uncertainty, code use, run cost and time | `python scripts/run_stats.py sample` | `analysis/run_stats_sample.md`, `.csv` |
| First-submission sensitivity | `python scripts/run_stats.py sample --export-first`, then `evaluate.py` and `metrics.py compare` on the `*_firstsub` runs | `analysis/test_scores/compare_firstsub.txt`, `sensitivity_firstsub.md` |
| Evidence-check thresholds | `python scripts/checker_sensitivity.py sample` | `analysis/test_scores/checker_sensitivity_sample.md`; it re-checks only papers whose input matches `data/inputs_sha256.txt`, so with re-created inputs it can cover fewer papers (93 of 96 in a clean clone on 2026-12-08) and the counts differ slightly; its frozen row still matches the run records on those papers |
| Annotation: agreement, error categories, fault, failing step | `python scripts/annotation_stats.py` | `annotation/annotation_stats.md`, `annotation/test_*_agreement.md` |
| Figures (used in the slides) | `python scripts/plot_fields.py sample`, `python scripts/plot_tradeoff.py sample` | `analysis/figures/`; the `.md` next to each figure lists the plotted numbers, and the image files can differ by a few pixels with another matplotlib version |
| Exploratory follow-ups to the gap: tolerance curve, outcome split, paper-verified rescoring, scoring symmetry, corrected gold, entry found | `python scripts/exploratory_gap.py --out analysis/exploratory/gap_analyses.md` (reads `annotation/corrected_gold.csv`, the DrugAge cells both annotators checked against the papers) | `analysis/exploratory/gap_analyses.md` |
| Entry-level labeling: why an entry was not found in a condition | `python scripts/entry_prefill.py --out annotation/entry_prefill.csv`, then `python scripts/entry_sheets.py make --cond FT0` for one blank sheet per annotator and `python scripts/entry_sheets.py agree --cond FT0` once both are filled; or label on the web bench's guided page (`entry_sheets.py web --cond FT0` writes `annotation/web/entry_ft0.json` for `annotation/web/entry.html`; its export goes to `annotation/labels/entry_ft0_{lijuan,yuemeng}.json`, which `agree` reads first; `web --cond FT` and `--cond NAV` add FT0's agreed paper-side answer to each row, and the page takes `?cond=FT` / `?cond=NAV`); rules in `annotation/ENTRY_GUIDE.md` | `annotation/entry_prefill.csv`, `annotation/entry_ft0_{lijuan,yuemeng}.xlsx`, `annotation/entry_{ft0,ft,nav}_agreement.md` |
| Lenient vs strict compound match (exploratory, PROJECT_LOG 9zn) | `python scripts/compound_strict_check.py --out analysis/exploratory/compound_strict.md` | `analysis/exploratory/compound_strict.md` |
| Open-access sample vs all of DrugAge | `python scripts/oa_bias.py` | `OA_BIAS.md` |

### Rerun the model (optional)

```bash
CURATEAI_MODEL=claude-sonnet-5 python scripts/run_agent.py dev     # FT0
CURATEAI_MODEL=claude-sonnet-5 python scripts/run_tool_agent.py ft dev    # FT
CURATEAI_MODEL=claude-sonnet-5 python scripts/run_tool_agent.py nav dev   # NAV
```

- Set `CURATEAI_MODEL=claude-sonnet-5` for `run_agent.py`; without it the script uses a local Ollama `qwen3:8b`. `run_tool_agent.py` always runs Claude Sonnet 5 but also needs the variable: without it FT cuts the paper at 80,000 characters, which is what truncated the first dev FT runs (PROJECT_LOG 9za). `run_test_batch.py` sets it.
- Our runs used Claude Code CLI 2.1.311. Run from a normal terminal: inside a Claude Code sandbox the CLI cannot read its login.
- Existing outputs are skipped; delete `<PMCID>.json` to rerun one paper.
- For the test set use `sample` instead of `dev`. Controls and probes are split suffixes: `sample_masked`, `sample_wrongpaper` (`run_agent.py`) and `sample_probe` (`run_tool_agent.py`, after `python scripts/make_probe.py data/sample150.csv`).
- The full test set takes several hours and hits subscription limits; `python scripts/run_test_batch.py <ft0|tools|controls|probes>` queues the runs and waits out the limits.

## Tests

```bash
python -m pytest        # 31 tests, no Claude calls, about 10 seconds
```

`tests/test_evaluate.py` (21 tests) pins the frozen scoring rules of `EVAL_RULES.md` on hand-made rows and needs no data. The other 10 test the paper tools and the trace viewer and need two preprocessed dev papers: run the setup above, or at least `python scripts/preprocess.py PMC3090488 PMC5741975`.

## Error annotation

Two annotators labelled each numeric cell the scorer did not mark correct, independently, on a web bench (`annotation/web/`): error category, whose error it is (agent, DrugAge, the paper, or the scoring rule), the first failing step (locate, read, compute, report), whether the paper supports the agent's number, and whether the gold value can be verified in the paper. The guide is `annotation/ANNOTATION_GUIDE.md` (opens with an English summary). Labels before discussion are in `annotation/labels/test_numeric99_{lijuan,yuemeng}.json`, the agreed labels in `test_numeric99_final.json`, and the discussion in `annotation/test_numeric99_discussion.md`.

To see what the agent did for one paper or one labelled row:

```bash
python scripts/trace_view.py show runs/claude-sonnet-5/dev_nav PMC2603168      # every tool call in order
python scripts/trace_view.py seen runs/claude-sonnet-5/dev_nav PMC2603168 "Where significant, PG"
python scripts/trace_row.py 67                                                  # one test_numeric99 row
```

The tool calls are the record; the agent's own notes are only a hint, and its reasoning is not saved.

## Contributions

<!-- Keep in line with the report's Contributions; update before submission. -->

| | Lijuan Tang | Yuemeng Zheng |
|---|---|---|
| Question and design | research question, pilot, the three conditions and the controls (`ANALYSIS_PLAN.md`) | design review; raised that FT0 vs FT differs in more than the Python tool and that the time budgets are asymmetric (PROJECT_LOG 9za) |
| Data | sampling, download, preprocessing (`fetch_data.py`, `preprocess.py`), input hashes, split check from the 2026-09-23 snapshot | reproduction fixes (no redraw, download of all three splits, tests on dev papers), verified the README in a clean environment (PR #2) |
| Model runs | FT0 pipeline (`run_agent.py`); tool agent and run scripts (`papers_server.py`, `run_tool_agent.py`, `run_test_batch.py`); all dev and test runs | 32-point review of the agent code; found the truncated dev FT runs and the unsandboxed Python tool (PROJECT_LOG 9y, 9zc) |
| Scoring and controls | scoring rules and code (`EVAL_RULES.md`, `evaluate.py`, `metrics.py`), baselines, wrong-paper and masked controls, probes; test scoring and condition comparisons | confirmed the scoring changes D1–D4 (PROJECT_LOG 9x) |
| Run behaviour and cost (ANALYSIS_PLAN 9.4, 9.5) | reruns to check | completion, timeouts, cost, sent-back rows (`run_stats.py`); first-submission sensitivity; accuracy–cost figure (`plot_tradeoff.py`); evidence-check thresholds (`checker_sensitivity.py`); found the FT0 cost that left out retries |
| Annotation (ANALYSIS_PLAN 9.1–9.3, 9.7) | annotation tool, guide, web bench and tutorial; independent labelling of all 99 cases (44 distinct cells) + 20 audit cells and the discussion | independent labelling of all 99 cases (44 distinct cells) + 20 audit cells and the discussion; the rules adopted as guide 9b.10–16; the scorer and DrugAge issues found while labelling (PROJECT_LOG 9zi) |
| Report, slides, presentation | report; slides; presents slides 1–8 | Next steps; slides; presents slides 9–15; the README reproduction steps |

## Use of AI tools

<!-- Draft: each author checks their own paragraph before submission. -->

**Object of study.** Claude Sonnet 5 is the model this project measures, in all three conditions. A local Qwen3 8B was tried only in the pilot. Error labels that Claude produced for its own runs were sealed as a third-party reference and do not enter the results (`annotation/sealed/` is not committed); every label in the report was made by the two authors.

**As a working assistant.**

- **Yuemeng** used Claude Code (Claude Opus 5.5) to understand the code, write the analysis scripts (`run_stats.py`, `plot_tradeoff.py`, `checker_sensitivity.py`), change `fetch_data.py`, the tests and the README, check code and run logs, and draft log entries and report paragraphs. These commits carry a `Co-Authored-By: Claude` trailer. Every number was checked against the run records, and Lijuan reran the scripts to confirm them (PR #4, #5).
- **Lijuan** used Claude Code (Claude Opus 5.5) to write and debug the data pipeline, the three conditions, scoring, the annotation tools and the web bench (`fetch_data.py`, `preprocess.py`, `run_agent.py`, `papers_server.py`, `run_tool_agent.py`, `run_test_batch.py`, `evaluate.py`, `metrics.py`, `annotate.py` and others); to run and monitor the dev and test runs; to check run records and scoring output; and to draft the project log, analysis plan, annotation guide and tutorial. The research question, the experimental design and the scoring rules were the authors' decisions, and every number was checked against the run records. Lijuan's commits do not carry a `Co-Authored-By` trailer, but all of the work above used Claude Code.

Both authors are responsible for everything submitted and can explain every design decision in it.
