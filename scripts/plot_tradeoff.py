"""Accuracy versus cost per condition (ANALYSIS_PLAN.md 9.5): one point per condition, two panels.

y : numeric-field accuracy (avg + max, primary), with a 95% bootstrap CI over papers (seed 7380, as metrics.py)
x : left, wall time per paper; right, cost per paper at API list price. Median and IQR of completed runs,
    from analysis/run_stats_<split>.csv (run scripts/run_stats.py first). No P95: see ANALYSIS_PLAN 9.5.
Hollow points: FT and NAV with the 9.4 first-submission replacement, if runs/<model>/<split>_<ft|nav>_firstsub/
exist (python scripts/run_stats.py sample --export-first). They reuse the main x position: a timed-out run has
no cost, and the replaced runs did time out.

Usage: python scripts/plot_tradeoff.py [split, default sample]
  writes analysis/figures/accuracy_cost_<split>.png and .pdf, and the same numbers as a table in .md
"""
import csv
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(__file__))
import evaluate as E  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
RUNS = os.path.join(ROOT, "runs", "claude-sonnet-5")
GOLD = {"sample": "sample150.csv", "dev": "dev30.csv"}
CONDITIONS = [("FT0", "_v3_clean"), ("FT", "_ft"), ("NAV", "_nav")]
FIELDS = ["avg", "max"]

# Categorical slots 1-3 of the reference palette (validated all-pairs for scatter); text stays in ink colours.
COLOR = {"FT0": "#2a78d6", "FT": "#eb6834", "NAV": "#1baf7a"}
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"


def accuracy(gold, run_dir, n_boot=2000, seed=7380):
    """Numeric accuracy and its 95% CI, resampling papers like metrics.compare."""
    scored = E.evaluate(gold, run_dir)
    cells = {}
    for g, s in zip(gold, scored):
        for f in FIELDS:
            if s[f].get("scored"):
                cells.setdefault(g["pmcid"], []).append(bool(s[f].get("primary", s[f]["status"] == "correct")))
    papers = sorted({g["pmcid"] for g in gold})
    flat = [x for p in papers for x in cells.get(p, [])]
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        s = [x for p in (rng.choice(papers) for _ in papers) for x in cells.get(p, [])]
        boots.append(sum(s) / len(s))
    boots.sort()
    return sum(flat) / len(flat), boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1], len(flat)


def spread(rows, key):
    xs = sorted(float(r[key]) for r in rows if r["status"] == "completed" and r[key] not in ("", "None"))
    q1, q2, q3 = statistics.quantiles(xs, n=4)
    return q2, q1, q3


def main(split):
    gold = E.load_gold(os.path.join(ROOT, "data", GOLD[split]))
    stats = list(csv.DictReader(open(os.path.join(ROOT, "analysis", "run_stats_%s.csv" % split))))
    points = []
    for name, suffix in CONDITIONS:
        rows = [r for r in stats if r["condition"] == name]
        acc = accuracy(gold, os.path.join(RUNS, split + suffix))
        first_dir = os.path.join(RUNS, split + suffix + "_firstsub")
        first = accuracy(gold, first_dir) if name != "FT0" and os.path.isdir(first_dir) else None
        points.append({"name": name, "acc": acc, "first": first, "seconds": spread(rows, "seconds"),
                       "cost": spread(rows, "cost_usd"),
                       "done": sum(r["status"] == "completed" for r in rows), "n": len(rows)})

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 9, "axes.edgecolor": GRID,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK})
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.5), sharey=True, facecolor=SURFACE)
    panels = [("seconds", "Wall time per paper (s)", "%.0f"),
              ("cost", "Cost per paper (USD, API list price)", "%.2f")]
    for ax, (key, xlabel, _) in zip(axes, panels):
        ax.set_facecolor(SURFACE)
        ax.grid(True, color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for p in points:
            x, x_lo, x_hi = p[key]
            y, y_lo, y_hi = p["acc"][:3]
            c = COLOR[p["name"]]
            if p["first"]:  # CI of the hollow point is in the .md table; drawn here it would sit on the main CI
                fy = p["first"][0]
                ax.plot(x, fy, "o", markersize=8, color=c, markerfacecolor=SURFACE, markeredgewidth=2, zorder=4)
            ax.errorbar(x, y, xerr=[[x - x_lo], [x_hi - x]], yerr=[[y - y_lo], [y_hi - y]], fmt="o",
                        markersize=8, color=c, markeredgecolor=SURFACE, markeredgewidth=1.5, elinewidth=1.5,
                        capsize=0, zorder=3)
            ax.annotate(p["name"], (x, y), xytext=(7, -11), textcoords="offset points", fontsize=9,
                        fontweight="bold", color=INK)
        ax.set_xlabel(xlabel)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    axes[0].set_ylabel("Numeric-field accuracy (avg + max)")
    handles = [plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=COLOR[p["name"]],
                          markeredgecolor=SURFACE, label=p["name"]) for p in points]
    handles += [plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=INK2, label="main result"),
                plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=INK2, markerfacecolor=SURFACE,
                           markeredgewidth=2, label="first submission instead of a timeout while fixing (9.4)")]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False, fontsize=8, labelcolor=INK2,
               handletextpad=0.3, columnspacing=1.2)
    n = points[0]["acc"][3]
    fig.text(0.015, 0.975, "Accuracy vs. cost, %s set" % ("test" if split == "sample" else split),
             fontsize=10, fontweight="bold", color=INK, va="top")
    fig.text(0.015, 0.92, "y: %d numeric fields, 95%% CI by paper bootstrap.   x: median and IQR over completed runs."
             % n, fontsize=8, color=INK2, va="top")
    fig.tight_layout(rect=(0, 0.07, 1, 0.88))

    out = os.path.join(ROOT, "analysis", "figures")
    os.makedirs(out, exist_ok=True)
    base = os.path.join(out, "accuracy_cost_%s" % split)
    fig.savefig(base + ".png", dpi=200, facecolor=SURFACE)
    fig.savefig(base + ".pdf", facecolor=SURFACE)

    pct = lambda a: "%.0f%% (%.0f–%.0f)" % (100 * a[0], 100 * a[1], 100 * a[2])
    lines = ["# Accuracy vs. cost: %s (table view of accuracy_cost_%s.png)" % (split, split), "",
             "Generated by `scripts/plot_tradeoff.py %s`. Accuracy: numeric fields (avg + max, primary), n %d, "
             "95%% CI by paper bootstrap (seed 7380). Time and cost: completed runs only, median [IQR]; cost at API "
             "list price (subscription, nothing billed)." % (split, n), "",
             "| condition | completed | accuracy | first submission (9.4) | seconds | cost USD |", "|---|---|---|---|---|---|"]
    for p in points:
        lines.append("| %s | %d/%d | %s | %s | %.0f [%.0f–%.0f] | %.2f [%.2f–%.2f] |" % (
            p["name"], p["done"], p["n"], pct(p["acc"]), pct(p["first"]) if p["first"] else "—",
            *p["seconds"], *p["cost"]))
    open(base + ".md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("wrote", os.path.relpath(base, ROOT) + ".{png,pdf,md}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sample")
