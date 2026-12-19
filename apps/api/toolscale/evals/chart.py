from __future__ import annotations

from pathlib import Path
from typing import Any

SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"


def line_chart(results: dict[str, Any], metric: str, title: str, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    scales = results["scales"]
    xs = [results["tool_counts"][s] for s in scales]
    fig, ax = plt.subplots(figsize=(8.5, 4.8), dpi=150)
    ax.set_facecolor("#ffffff")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(GRID)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    strategies = results["strategies"]
    ends = []
    for i, st in enumerate(strategies):
        ys = [results["selection"][s][st].get(metric, 0.0) for s in scales]
        color = SLOTS[i % len(SLOTS)]
        ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=5, label=st, markeredgecolor="#ffffff", markeredgewidth=1.2)
        ends.append((ys[-1], st, color))
    ends.sort()
    last = -1.0
    for y, st, color in ends:
        y_lab = max(y, last + 0.045)
        ax.annotate(f"{st} {y:.2f}", xy=(xs[-1], y), xytext=(8, (y_lab - y) * 300), textcoords="offset points", va="center", fontsize=8, color=TEXT)
        last = y_lab
    ax.set_xscale("log")
    ax.minorticks_off()
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{x:,}" for x in xs], color=TEXT2, fontsize=8)
    ax.tick_params(axis="y", colors=TEXT2, labelsize=8)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("tools in the registry (log scale)", color=TEXT2, fontsize=9)
    ax.set_ylabel(metric, color=TEXT2, fontsize=9)
    ax.set_title(title, color=TEXT, fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    fig.tight_layout()
    fig.subplots_adjust(right=0.8)
    fig.savefig(out)
    plt.close(fig)
