# Exploratory follow-ups to H1 (after the frozen test scoring)

## 0. Reproduce the frozen H1 gap

- FT0: numeric 60%, categorical 85%, gap -24.9 (-33.0 to -17.4)
- FT: numeric 49%, categorical 71%, gap -21.9 (-29.8 to -14.5)
- NAV: numeric 46%, categorical 68%, gap -21.9 (-29.3 to -14.9)

## 1. Tolerance curve

Numeric fields rescored with an absolute tolerance of k points (never tighter than the gold's rounding). Categorical fields are unchanged. The frozen rule is min(0.5, 10% of |gold|).

| tolerance | FT0 numeric | FT numeric | NAV numeric | FT0 gap | FT gap | NAV gap |
|---|---|---|---|---|---|---|
| 0.5 points | 60% | 49% | 46% | -24.9 (-33.0 to -17.4) | -21.9 (-29.8 to -14.5) | -21.9 (-29.3 to -14.9) |
| 1 points | 62% | 51% | 48% | -22.5 (-29.9 to -15.1) | -20.1 (-27.6 to -12.9) | -20.0 (-27.2 to -13.3) |
| 2 points | 65% | 53% | 50% | -19.7 (-26.8 to -12.9) | -17.7 (-24.7 to -10.9) | -17.7 (-24.3 to -11.5) |
| 3 points | 66% | 54% | 50% | -18.3 (-25.3 to -12.0) | -17.3 (-24.1 to -10.5) | -17.2 (-23.8 to -11.1) |
| 5 points | 67% | 54% | 51% | -17.8 (-24.8 to -11.3) | -16.8 (-23.6 to -10.1) | -16.3 (-22.7 to -10.4) |
| 10 points | 68% | 55% | 52% | -16.9 (-23.6 to -10.7) | -15.9 (-22.5 to -9.3) | -15.8 (-22.3 to -10.0) |

## 2. What happened to each scored field (frozen scoring)

- FT0 numeric (n = 214): correct 128 (60%), no entry found 46 (21%), wrong value 24 (11%), no number given 11 (5%), no entry (timeout) 5 (2%)
- FT0 categorical (n = 300): correct 254 (85%), no entry found 40 (13%), no entry (timeout) 6 (2%)
- FT numeric (n = 214): correct 105 (49%), no entry found 42 (20%), no entry (timeout) 40 (19%), wrong value 18 (8%), no number given 9 (4%)
- FT categorical (n = 300): correct 213 (71%), no entry (timeout) 50 (17%), no entry found 37 (12%)
- NAV numeric (n = 214): correct 98 (46%), no entry (timeout) 46 (21%), no entry found 45 (21%), wrong value 17 (8%), no number given 8 (4%)
- NAV categorical (n = 300): correct 203 (68%), no entry (timeout) 56 (19%), no entry found 41 (14%)

## 3. Paper-verified rescoring (numeric side only)

Numeric cells the two annotators traced to DrugAge's record or to our scoring rules, where the paper supports the agent's number, are counted correct. Where DrugAge averaged replicate experiments (`replicates_merged` in `annotation/corrected_gold.csv`), the agent's number is one replicate, so counting those cells means any replicate counts; they are shown separately. Categorical disagreements were not annotated.

- FT0: frozen numeric 60%, categorical 85%, gap -24.9 (-33.0 to -17.4). Verified, replicate averages left as scored (14 cells flipped): numeric 65%, categorical 85%, gap -19.2 (-27.0 to -12.1). Also any replicate counts (22 cells flipped): numeric 69%, categorical 85%, gap -15.5 (-22.4 to -9.2)
- FT: frozen numeric 49%, categorical 71%, gap -21.9 (-29.8 to -14.5). Verified, replicate averages left as scored (13 cells flipped): numeric 54%, categorical 71%, gap -16.8 (-24.0 to -10.4). Also any replicate counts (17 cells flipped): numeric 56%, categorical 71%, gap -14.9 (-21.7 to -8.5)
- NAV: frozen numeric 46%, categorical 68%, gap -21.9 (-29.3 to -14.9). Verified, replicate averages left as scored (13 cells flipped): numeric 51%, categorical 68%, gap -16.7 (-23.4 to -10.6). Also any replicate counts (17 cells flipped): numeric 53%, categorical 68%, gap -14.9 (-21.1 to -8.9)

## 4. Scoring symmetry

Categorical fields count as correct when the gold value is among the agent rows aligned on the other keys; numeric fields are judged on the agent's main row. Each variant below makes the numeric side at least as lenient as the categorical side.

| variant | FT0 | FT | NAV |
|---|---|---|---|
| frozen | 60% vs 85%, -24.9 (-33.0 to -17.4) | 49% vs 71%, -21.9 (-29.8 to -14.5) | 46% vs 68%, -21.9 (-29.3 to -14.9) |
| numeric: any aligned row counts | 64% vs 85%, -21.1 (-29.1 to -14.0) | 52% vs 71%, -19.1 (-26.5 to -12.5) | 49% vs 68%, -18.6 (-25.5 to -12.2) |
| both sides: compound-only alignment, any row counts (marginal) | 77% vs 93%, -16.7 (-24.3 to -10.0) | 64% vs 80%, -16.0 (-23.0 to -9.4) | 59% vs 77%, -17.8 (-24.9 to -11.1) |

## 5. Rescored against a corrected gold

The 8 DrugAge cells listed as recording errors in `annotation/corrected_gold.csv` (7 entries) get the value, or for 4 of them the dose, strain or sex, both annotators checked in the paper, and every condition is rescored on those cells. Cells DrugAge left empty become scored cells. Cells where DrugAge averaged replicate experiments are not changed: DrugAge recorded no wrong number there. Experiments DrugAge left out (1 listed as `missing_entry`) are outside the sample and not scored.

| condition | cells rescored | of which newly scored | wrong -> correct | correct -> wrong | gap |
|---|---|---|---|---|---|
| FT0 | 8 | 2 | 5 | 0 | numeric 62%, categorical 85%, gap -22.2 (-29.8 to -15.2) |
| FT | 8 | 2 | 4 | 0 | numeric 51%, categorical 71%, gap -19.6 (-26.9 to -12.9) |
| NAV | 8 | 2 | 2 | 0 | numeric 47%, categorical 68%, gap -20.4 (-27.6 to -13.7) |

## 6. Entry found or not

An entry is found when some agent row matches its compound, species, dose and sex. Numeric fields are aligned on exactly these keys, and species is aligned on compound, dose and sex, so a found entry has its species right by construction. The categorical score therefore mostly measures finding the entry.

| condition | entries found | numeric, found entries | categorical, found entries | numeric, all | categorical, all |
|---|---|---|---|---|---|
| FT0 | 114/150 (76%) | 79% (n 163) | 100% (n 228) | 60% | 85% |
| FT | 93/150 (62%) | 80% (n 132) | 100% (n 186) | 49% | 71% |
| NAV | 88/150 (59%) | 80% (n 123) | 100% (n 176) | 46% | 68% |
