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

Numeric cells the two annotators traced to DrugAge's record or to our scoring rules, where the paper supports the agent's number, are counted correct. Categorical disagreements were not annotated.

- FT0: 22 cells flipped. Frozen: numeric 60%, categorical 85%, gap -24.9 (-33.0 to -17.4). Verified: numeric 69%, categorical 85%, gap -15.5 (-22.4 to -9.2)
- FT: 17 cells flipped. Frozen: numeric 49%, categorical 71%, gap -21.9 (-29.8 to -14.5). Verified: numeric 56%, categorical 71%, gap -14.9 (-21.7 to -8.5)
- NAV: 17 cells flipped. Frozen: numeric 46%, categorical 68%, gap -21.9 (-29.3 to -14.9). Verified: numeric 53%, categorical 68%, gap -14.9 (-21.1 to -8.9)
