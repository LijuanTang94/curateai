# Speaker script

For the deck https://claude.ai/artifact/N62JshgpGGJ4MK7A1KfV64. About 9.5 minutes at about 130 words a minute: Lijuan about 4.5 minutes (slides 1–6, 12), Yuemeng about 5 minutes (slides 7–11, 13), which leaves half a minute of slack. Every number below is in the report or in `analysis/`; say it as written. Bold words are the ones to stress. If time is short, cut the lines marked *(optional)*.

---

## Lijuan

### Slide 1 · Title (15 s)

Hi everyone. I’m Lijuan, and this is Yuemeng. Our project asks a simple question: **can an AI agent do the job of a human database curator?** We tested it on a real scientific database, field by field.

### Slide 2 · The problem (45 s)

DrugAge is a hand-curated database of compounds that extend lifespan. For every experiment in a paper, experts record the compound, species, strain, dose and sex, and the **percent change in average and maximum lifespan**, like this lithium record. Keep it in mind; we come back to it.

People have proposed automating this with language models. That rests on an assumption nobody had tested: that an agent that finds the right passage will **report the right value**. The trouble is that a model’s wrong numbers look exactly as precise as its right ones. Nothing in the output tells you which is which.

Our instructor predicted an asymmetry: the names will be nearly right, but the **numbers**, the ones that decide whether a compound works, will be unreliable.

### Slide 3 · Research question (40 s)

So this is our question. On 150 randomly sampled DrugAge entries, **how much lower is the agreement on numeric fields than on categorical fields**? And does an agent that navigates the paper itself narrow or widen that gap?

We compare three conditions that differ only in how the model reads the paper. **FT0** gets the full text in one call. **FT** gets the full text plus a Python tool. **NAV** gets only the paper ID, and has to list, open and search the sections itself.

### Slide 4 · Method (40 s)

We drew 150 test entries from 97 open-access papers at random, with a fixed seed, at most three per paper, and kept 30 separate entries for tuning.

Everything else is held constant: the same model, Claude Sonnet 5, the same prompt, and the same evidence check. The agent sees only the paper and its supplements. Every number it reports must **quote the paper**, and a check sends back numbers it cannot match to the quote.

### Slide 5 · Scoring (40 s)

Scoring is field by field. Each field is matched on the entry’s other fields, so a wrong dose counts against the dose only. Numbers get a tolerance of half a point.

One honest complication: **25 entries**, 17 percent, are indistinguishable from another entry of the same paper in DrugAge, so for those any matching value counts.

Most important: we **froze all the rules before we looked at the test set**, and scored it exactly once. When we later found problems in the rules, we did not change them; we report them as limitations.

### Slide 6 · Result 1 (50 s)

Here is the main result. **The asymmetry holds.** In every condition, the numeric fields, in orange, sit well below the categorical fields, in blue: **22 to 25 points**. In FT0 the gap is **24.9 points**, with a 95% confidence interval from minus 33.0 to minus 17.4.

For comparison, a non-LLM regex baseline gets at most 2 percent on numeric fields, so the model is doing real work. But the numbers that matter most are the weak part.

You can also see that the two tool-using conditions are lower than FT0. Yuemeng will explain why.

> **Hand-over:** “Yuemeng, over to you.”

---

## Yuemeng

### Slide 7 · Result 2 (50 s)

Thanks. First, **navigating did not help.** NAV and FT differ by 3.3 points on numeric fields, and the confidence interval runs from minus 11.8 to plus 4.5, so **we found no difference**.

FT scored 10.7 points below FT0. But look at why: FT and NAV **timed out** on 10 and 11 papers, and every entry in a timed-out paper counts as not found. On the **84 papers that all three conditions finished**, numeric agreement was 62, 60 and 57 percent, much closer.

FT0 had no comparable time limit, so this is a comparison of whole pipelines, not of the Python tool alone. *(optional)* If we replace each timeout with the agent’s first submission, the gap between FT and FT0 shrinks to about 4 points.

### Slide 8 · Controls (40 s)

Next, the controls, each of which should fail if our setup were broken.

Given the **wrong paper**, agreement is **zero** on every field, so nothing leaks from the database. With **every number masked**, only 1 of 4,390 rows produced a lifespan number. And when we **edited the gold number inside the paper**, the original value never came back, 0 of 9, while the edited value appeared in 15 of 16 completed runs. The agent reads the paper, **not its memory of DrugAge.**

### Slide 9 · Result 3 (40 s)

Now the evidence check. About **one in three** first submissions were sent back. But most of the fixed rows passed by **changing the quote, not the number**: 83 of 121 in FT, 120 of 157 in NAV.

And the wrong numbers were **close**, a median error of 2 to 3 points, and half or more stated no uncertainty. These are exactly the errors that would slip into a database unnoticed. So **passing the check is not the same as being right.**

### Slide 10 · Error analysis (60 s)

Finally, why do the numbers disagree? We both independently labelled all **99 numeric cells** where the agent gave a number that disagreed with DrugAge. Before discussion we agreed on 70 of 99 categories, kappa 0.64, and 67 of 99 fault assignments, kappa 0.56. Then we settled the rest together.

The result surprised us. Only **4 of the 99 were the agent’s error**. **42** came from DrugAge’s own record; for example, 14 are averages over several replicates that the database records as a single experiment without saying so. **25** came from our own frozen scoring rules, like rounding and how the main answer is picked. 25 we could not assign, 12 of them because a supplement was missing from our input. And in an audit of 20 cells scored correct, we confirmed **all 20**.

### Slide 11 · Four cases (45 s)

Here is what those labels look like, read against the papers. In **14 cells**, the paper reports each replicate separately and DrugAge records **one unlabelled average**; the agent reported each replicate correctly. In one paper DrugAge **reversed the sign**: diamide at 2.5 millimolar is minus 1.46 percent in the supplement and plus 1.46 in the database. The **lithium record from slide 2** comes from supplementary figure S1B, which is w1118 males, but DrugAge records Dahomey and unknown sex, so our scorer drops the agent’s correct row. And the agent’s own errors look like this: it **averaged five minocycline replicates into 39.6 percent**, a value the paper never states.

> **Hand-over:** “Lijuan will sum up what this means.”

---

## Lijuan

### Slide 12 · Significance (40 s)

So, three takeaways.

First, **the field that matters most is the weakest one**, and its errors are small and unflagged.

Second, **tools and navigation did not fix that.** The real constraints were time, and an evidence check the agent can satisfy by changing the quote.

Third, **the gold standard has errors too.** Where the agent disagreed with DrugAge, the database’s own record explained 42 of 99 cells, and the agent only 4. Anyone using DrugAge as ground truth should know that.

> **Hand-over:** “Yuemeng will close with our limitations.”

---

## Yuemeng

### Slide 13 · Limitations and next steps (40 s)

We want to be clear about what we can claim. We measure **agreement with DrugAge, not correctness**. Some numbers were never in the agent’s input. Our evidence check is a heuristic: it ignores sign and cannot catch omissions. The Python tool was not isolated; we checked all 527 of its calls and none touched the repository, the gold data or the network, so we say **no access was observed**, not that it was impossible. And each condition ran once, with one model.

Next, we would sandbox the tool, check each row against its experiment, give the agent the survival-curve figures, repeat runs, and go beyond the open-access subset.

Everything, every run, rule and label, is in our repository. **Thank you, and we’re happy to take questions.**

---

## Delivery notes

- Say numbers exactly as on the slide; do not round “24.9” to “25” or “no difference found” to “the same”.
- Two phrases to keep, because they match the evidence: “we found no difference” (not “they are equal”), and “no access was observed” (not “impossible”).
- Point at the chart on slides 6 and 10 while speaking; the colors are blue for categorical, orange for numeric and for the agent.
- If asked about something your partner built, answer briefly, then hand over: “Yuemeng ran that analysis; Yuemeng, do you want to add?”
