# Speaker script

For the deck https://claude.ai/artifact/XaSv17XN8RT7oDhjDYEgXu (CurateAI talk v2, 15 slides). Slide targets add up to 10 minutes 35 seconds, about 11 minutes with the hand-over: Lijuan about 5.5 minutes (slides 1–8), Yuemeng about 5 minutes (slides 9–15), with one hand-over after slide 8. Every number below is in the report or in `analysis/`; say it as written. Bold words are the ones to stress. If time is short, cut the lines marked *(optional)*, then slide 7.

The thread through the whole talk is the instructor’s hypothesis: **the model reads names better than numbers.** Blue on the slides is always a name (qualitative), orange is always a number (quantitative).

---

## Lijuan

### Slide 1 · Title (20 s)

Hi everyone. I’m Lijuan, and this is Yuemeng. Our instructor’s hypothesis was that a language model reads **qualitative information, like names, better than quantitative information, like numbers.** We tested that on DrugAge, a hand-curated database of lifespan-extending compounds. Every record mixes both kinds of field, like this one.

### Slide 2 · The hypothesis (40 s)

The hypothesis splits each record in two. **Qualitative fields**, compound and species, where the answer is a name the paper states. **Quantitative fields**, average and maximum lifespan change, where the answer is a number, usually in a table or computed from one. The prediction: high agreement on the left, low on the right. We tested it on **150 random entries** from 97 open-access papers, under three ways of reading the paper, and froze every scoring rule before we looked at the test set.

### Slide 3 · What we built (50 s)

Here is what we built. Each paper goes in as plain text, with its supplements. The model reads it in one of three ways: **FT0** gets the full text in one call; **FT** also gets a Python tool and a submit tool; **NAV** gets only the paper ID and has to **list, open and search the sections itself**, with Python too. Whatever the condition, it returns one row per experiment, and **every number must quote where it came from.** A check sends back numbers it cannot match to their quote, once. Then each field is scored against DrugAge. Here is a real row: the agent read two survival times from Table 1, computed **plus 61.50 percent**, and DrugAge says 61.5, so it is scored correct.

### Slide 4 · How we sample and score (45 s)

How do we keep the comparison honest? We drew **150 test entries at random** from DrugAge, only from open-access papers, with a fixed seed and at most three per paper, and kept 30 others for tuning. Scoring is **field by field**, with half a point of tolerance on numbers, and when the agent lists several values we score its own main experiment. Confidence intervals come from a **paired bootstrap over papers.** Three controls were built to fail if anything leaked. And the order matters: we tuned on the dev set, **froze and pushed the rules on November 28, and scored the test set exactly once.**

### Slide 5 · Numbers trail names (45 s)

Here is the main result. In every condition, the quantitative fields, in orange, sit well below the qualitative fields, in blue. The gap is **24.9 points** when the model reads the full text in one call, and **21.9 points** in both tool-using conditions. **None of the three intervals comes anywhere near zero.** The hypothesis holds.

### Slide 6 · Field by field (40 s)

Broken down by field, the pattern is the same everywhere. In each of the three conditions, **both name fields score above both lifespan fields.** Dose, which is a number but usually written as a label, sits in between. A simple regex baseline gets at most 2 percent on the lifespan fields, so the model is doing real work, but numbers are where it falls short.

### Slide 7 · Without timeouts (40 s)

One worry is that the tool agents lost points simply by timing out. So we looked only at the **84 papers all three conditions finished.** There the conditions are close to each other, but the gap between names and numbers is still **23 to 26 points.** It also holds when we drop the cells whose database value we could not verify.

### Slide 8 · Why numbers are harder (45 s)

Why are numbers harder? Look at where the answer sits. When the number is **written in the main text**, the model gets **92 percent.** But only 13 of the 214 numbers are like that. When the number is **only in a table or supplement**, agreement drops to **50 percent**, and when it is not written anywhere and has to be worked out, it is 57 percent. *(optional) The groups are small and the intervals wide, so treat this as an explanation, not a separate result.*

> **Hand-over:** “Yuemeng, over to you.”

---

## Yuemeng

### Slide 9 · Wrong but close (40 s)

Thanks. When the agent gets a number wrong, the error is small: a **median of 2.8 points** in FT0. Half or more of the wrong numbers carry **no stated uncertainty.** And our evidence check, which sends back numbers it cannot match to their quote, was mostly satisfied by **changing the quote, not the number.** Errors like these would pass into a database unnoticed.

### Slide 10 · Controls (40 s)

Before trusting the gap, we checked that it measures reading. Given the **wrong paper**, agreement is **zero** on every field. With **every number masked**, only 1 of 4,390 rows produced a lifespan number. And when we **edited the gold number inside the paper**, the agent followed the edit in 15 of 16 completed runs, and the original database value never came back. The agent reads the paper; **it does not recall DrugAge.**

### Slide 11 · Tools did not help (45 s)

Did tools help with numbers? Navigating the paper made **no measurable difference** compared with full text plus Python: minus 3.3 points, with an interval that crosses zero. FT scored below FT0, but most of that is the time limit: when each timeout is replaced by its first submission, the difference shrinks to 4.2 points and its interval crosses zero. Either way, **the gap between names and numbers stayed at about 22 points.**

### Slide 12 · The database’s share (50 s)

We then read every disagreement against the paper. Of the **99 quantitative cells** where the agent gave a number that DrugAge disagreed with, **42 trace to how DrugAge recorded the experiment**: replicates averaged without saying so, a sign reversed, a strain mislabelled. 25 trace to our own frozen scoring rules. **Only 4 were the agent’s error.** So the gap is real, but part of it is the database’s, and the model’s real difficulty is finding and computing numbers in tables, as Lijuan showed.

### Slide 13 · Every correction shrinks the gap (50 s)

After the frozen scoring we ran three exploratory checks, to see how much of the gap is real. Counting **any number within 10 points** as correct shrinks the FT0 gap from 24.9 to **16.9 points**. **Scoring against the papers** instead of DrugAge, where both of us traced a cell to the database or our scorer, shrinks it to **15.5.** Neither removes it, and **no interval comes near zero.** Breaking the gap down, about 16 of the 25 points are numbers the agent got wrong or did not give, and about 8 are entries where it did not match the experiment. *(optional) One caveat: the second correction only touches numeric cells, because we did not annotate categorical disagreements.*

### Slide 14 · Conclusion (45 s)

So **the instructor’s hypothesis holds.** Numbers trail names by 22 to 25 points in every condition, every name field beats every lifespan field, and **about 15 points survive every check we ran.** Tools did not close it. The refinement is about why: the model struggles to **find and compute numbers that sit in tables and supplements**, its wrong numbers are close and unflagged, and **part of the raw gap is the database’s own recording.** Anyone automating curation should check numbers against the paper, and check the database too.

### Slide 15 · Limitations and next steps (40 s)

We want to be clear about what we can claim. We measure **agreement with DrugAge, not correctness**, and part of that gap is the database. Some numbers were never in the agent’s input. Each condition ran once, with one model, on open-access papers, which skew towards worms. And the Python tool was not isolated; we checked all 527 of its calls and saw no access to the gold data, so we say **no access was observed**, not that it was impossible. Each limit points to a next step. **Thank you, and we’re happy to take questions.**

---

## Delivery notes

- Say numbers exactly as on the slide; do not round “24.9” to “25” or “no difference found” to “the same”.
- Keep two phrases, because they match the evidence: “we found no difference” (not “they are equal”), and “no access was observed” (not “impossible”).
- The colors carry the argument: point at blue for names and orange for numbers on slides 5 to 8.
- If asked whether the gap is “real”: yes, it holds in every condition and every check; the refinement on slide 12 is about how much of it is the model and how much the database.
- If asked about something your partner built, answer briefly, then hand over: “Yuemeng ran that analysis; Yuemeng, do you want to add?”
