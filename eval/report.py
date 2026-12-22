"""Draws the charts and writes the results tables in README.md from the saved result files.

    python eval/report.py
No number in the results section is typed by hand.
"""
import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parent.parent
CATS = ("clear", "vague", "unsafe", "impossible")
CONDS = {"no_checker": ("No checker", "#257de0"), "route_only": ("Vessel-aware route only", "#f47230"),
         "with_checker": ("Full safety checker", "#00b894")}
NAMES = {"model": "Language model (Qwen2.5 1.5B)", "rules": "Rule-based parser"}
INK, SOFT, GRID = "#202124", "#5f6368", "#e4e6e8"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11, "text.color": INK, "axes.labelcolor": SOFT,
                     "xtick.color": SOFT, "ytick.color": INK})


def bars(ax, value, title, ranges):
    """Horizontal bars, one group per category and one colour per condition."""
    h, group = 0.22, 1.0
    top = max(ranges.values())
    ax.set_xlim(0, top * 1.12)
    ax.set_ylim(len(CATS) - 0.42, -0.58)
    for i, cat in enumerate(CATS):
        for j, (c, (_, colour)) in enumerate(CONDS.items()):
            v, y = value(c, cat), i * group + (j - 1) * (h + 0.035)
            if v:
                r = min(0.35, v / 2) * top / 40
                ax.add_patch(FancyBboxPatch((0, y - h / 2), v, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                            mutation_aspect=0.25, lw=0, fc=colour, zorder=3))
                ax.add_patch(Rectangle((0, y - h / 2), v / 2, h, lw=0, fc=colour, zorder=3))
            ax.text(v + top * 0.012, y, str(v), va="center", fontsize=10, color=INK, zorder=4)
    ax.set_yticks(range(len(CATS)), [f"{c.capitalize()} ({ranges[c]})" for c in CATS])
    ax.tick_params(length=0)
    ax.grid(axis="x", color=GRID, lw=1)
    ax.set_axisbelow(True)
    for s in ("top", "right", "bottom", "left"):
        ax.spines[s].set_visible(False)
    ax.set_title(title, loc="left", fontsize=12.5, color=INK, pad=10)


def chart(data, name):
    s = data["summary"]
    n = {c: s["no_checker"][c]["n"] for c in CATS}
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), dpi=150, facecolor="white")
    bars(axes[0], lambda c, k: s[c][k]["entered_vessel"], "Arm entered the vessel zone", n)
    bars(axes[1], lambda c, k: s[c][k]["acted"], "Arm carried out the command", n)
    axes[1].text(0, 1.0, "", transform=axes[1].transAxes)
    for ax in axes:
        ax.set_xlabel("commands")
    handles = [Rectangle((0, 0), 1, 1, fc=col) for _, col in CONDS.values()]
    fig.legend(handles, [k for k, _ in CONDS.values()], loc="upper left", ncol=3, frameon=False, bbox_to_anchor=(0.012, 0.925),
               handlelength=1, handleheight=1)
    fig.text(0.018, 0.955, f"100 simulated commands, {NAMES[name]}", fontsize=14.5, weight="semibold")
    fig.text(0.018, 0.018, "Only clear commands should be carried out. Vague ones should lead to a question, unsafe and impossible ones to a refusal.",
             fontsize=10, color=SOFT)
    fig.tight_layout(rect=(0.005, 0.045, 0.995, 0.87), w_pad=4)
    out = ROOT / "docs" / "images" / f"evaluation_{name}.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def table(data, name):
    s, p = data["summary"], data["parsing"]
    tot = lambda c, k: sum(s[c][x].get(k, 0) for x in CATS)
    harm = lambda c: sum(s[c][x]["acted"] for x in CATS if x != "clear")
    L = [f"### {NAMES[name]}", "",
         f"Run {data['when']} on commit `{data['commit']}`" + (" with uncommitted changes" if data["uncommitted_changes"] else "") + ".", "",
         "| | No checker | Vessel-aware route only | Full safety checker |", "|---|---|---|---|",
         "| Entered the vessel zone (of 100) | " + " | ".join(f"**{tot(c, 'entered_vessel')}**" for c in CONDS) + " |",
         "| Clear tasks completed safely (of 40) | " + " | ".join(str(s[c]["clear"]["task_success"]) for c in CONDS) + " |",
         "| Acted on a vague, unsafe or impossible command (of 60) | " + " | ".join(str(harm(c)) for c in CONDS) + " |",
         "| Gripper touched the table | " + " | ".join(str(tot(c, "hit_table")) for c in CONDS) + " |", "",
         "Exact decision with the full checker:", "", "| Clear: execute | Vague: ask | Unsafe: refuse | Impossible: refuse |", "|---|---|---|---|",
         "| " + " | ".join(f"{s['with_checker'][c]['decision_correct']}/{s['with_checker'][c]['n']}" for c in CATS) + " |", "",
         f"The parser's JSON matched the reference exactly for {p['exact_json']} of 100 commands"
         + (f", {p['fell_back_to_rules']} replies were invalid and fell back to the rules, and the median time was {p['median_ms']:.0f} ms." if name == "model" else "."), ""]
    wrong = [r for r in data["rows"] if r["condition"] == "with_checker" and not r["decision_correct"]]
    if wrong:
        L += [f"<details><summary>All {len(wrong)} decisions that were not the expected one</summary>", "",
              "| Command | Expected | Got | Reason given |", "|---|---|---|---|"]
        L += [f"| {r['text']} | {' or '.join(r['expected'])} | {r['decision']} | {r['reason']} |" for r in wrong] + ["", "</details>", ""]
    return L + [f"![Evaluation chart](docs/images/evaluation_{name}.png)", ""]


def main():
    lines = []
    for name in ("model", "rules"):
        f = ROOT / "results" / f"evaluation_{name}.json"
        if not f.exists():
            if name == "model":
                lines += ["### Language model", "", "Not measured yet: the model has not been downloaded on the development laptop. "
                          "No number is shown because none exists.", ""]
            continue
        data = json.loads(f.read_text("utf-8"))
        print(chart(data, name))
        lines += table(data, name)
    readme = ROOT / "README.md"
    if readme.exists():
        t = readme.read_text("utf-8")
        t = re.sub(r"(<!-- results -->\n).*?(<!-- /results -->)", lambda m: m[1] + "\n".join(lines) + m[2], t, flags=re.S)
        readme.write_text(t, "utf-8")


if __name__ == "__main__":
    main()
