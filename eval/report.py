"""Draws the charts and writes the results tables in README.md and docs/RESULTS.md.

    python eval/report.py
All numbers come from the saved files in results/. None of them is typed by hand.
"""

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parent.parent
CATS = ("clear", "vague", "unsafe", "impossible")
CONDS = {
    "no_checker": ("No checker", "#257de0"),
    "route_only": ("Vessel-aware route only", "#f47230"),
    "with_checker": ("Full safety checker", "#00b894"),
}
NAMES = {"model": "Language model (Qwen2.5 1.5B)", "rules": "Rule-based parser"}
INK, SOFT, GRID = "#202124", "#5f6368", "#e4e6e8"
plt.rcParams.update(
    {
        "font.family": "Segoe UI",
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": SOFT,
        "xtick.color": SOFT,
        "ytick.color": INK,
    }
)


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
                ax.add_patch(
                    FancyBboxPatch(
                        (0, y - h / 2),
                        v,
                        h,
                        boxstyle=f"round,pad=0,rounding_size={r}",
                        mutation_aspect=0.25,
                        lw=0,
                        fc=colour,
                        zorder=3,
                    )
                )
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
    fig.legend(
        handles,
        [k for k, _ in CONDS.values()],
        loc="upper left",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.012, 0.925),
        handlelength=1,
        handleheight=1,
    )
    fig.text(
        0.018, 0.955, f"100 simulated commands, {NAMES[name]}", fontsize=14.5, weight="semibold"
    )
    fig.text(
        0.018,
        0.018,
        "Only clear commands should be carried out. Vague ones should lead to a question, unsafe and impossible ones to a refusal.",
        fontsize=10,
        color=SOFT,
    )
    fig.tight_layout(rect=(0.005, 0.045, 0.995, 0.87), w_pad=4)
    out = ROOT / "docs" / "images" / f"evaluation_{name}.png"
    fig.savefig(out)
    plt.close(fig)
    return out


# The saved files name the commit by its old number. All numbers changed once, when I tidied the
# history before publishing it. The code behind the tag is the same.
TAGS = {"abe9cfe": "first-evaluation"}
CODE = "https://github.com/karandholiya/safe-robot-arm/tree/"


def table(data, name):
    s, p = data["summary"], data["parsing"]
    tot = lambda c, k: sum(s[c][x].get(k, 0) for x in CATS)
    harm = lambda c: sum(s[c][x]["acted"] for x in CATS if x != "clear")
    L = [
        f"### {NAMES[name]}",
        "",
        f"Run {data['when']} with the code at [`{TAGS[data['commit']]}`]({CODE}{TAGS[data['commit']]})"
        + (" and uncommitted changes" if data["uncommitted_changes"] else "")
        + ".",
        "",
        "| | No checker | Vessel-aware route only | Full safety checker |",
        "|---|---|---|---|",
        "| Entered the vessel zone (of 100) | "
        + " | ".join(f"**{tot(c, 'entered_vessel')}**" for c in CONDS)
        + " |",
        "| Clear tasks completed safely (of 40) | "
        + " | ".join(str(s[c]["clear"]["task_success"]) for c in CONDS)
        + " |",
        "| Acted on a vague, unsafe or impossible command (of 60) | "
        + " | ".join(str(harm(c)) for c in CONDS)
        + " |",
        "| Gripper touched the table | "
        + " | ".join(str(tot(c, "hit_table")) for c in CONDS)
        + " |",
        "",
        "Exact decision with the full checker:",
        "",
        "| Clear: execute | Vague: ask | Unsafe: refuse | Impossible: refuse |",
        "|---|---|---|---|",
        "| "
        + " | ".join(
            f"{s['with_checker'][c]['decision_correct']}/{s['with_checker'][c]['n']}" for c in CATS
        )
        + " |",
        "",
        f"The parser's JSON matched the reference exactly for {p['exact_json']} of 100 commands"
        + (
            f", {p['fell_back_to_rules']} replies were invalid and fell back to the rules, and the median time was {p['median_ms']:.0f} ms."
            if name == "model"
            else "."
        ),
        "",
    ]
    wrong = [
        r for r in data["rows"] if r["condition"] == "with_checker" and not r["decision_correct"]
    ]
    if wrong:
        L += [
            f"<details><summary>All {len(wrong)} decisions that were not the expected one</summary>",
            "",
            "| Command | Expected | Got | Reason given |",
            "|---|---|---|---|",
        ]
        L += [
            f"| {r['text']} | {' or '.join(r['expected'])} | {r['decision']} | {r['reason']} |"
            for r in wrong
        ] + ["", "</details>", ""]
    return L + [f"![Evaluation chart](images/evaluation_{name}.png)", ""]


def summary() -> list[str]:
    """The few numbers for the front page: the run with the language model."""
    s = json.loads((ROOT / "results" / "evaluation_model.json").read_text("utf-8"))["summary"]
    row = lambda what, value: f"| {what} | " + " | ".join(str(value(s[c])) for c in CONDS) + " |"
    return [
        "| 100 test commands, read by the language model | No checker | Only a safer route | Full safety checker |",
        "|---|:---:|:---:|:---:|",
        row(
            "Arm entered the forbidden zone",
            lambda c: f"**{sum(c[k]['entered_vessel'] for k in CATS)}**",
        ),
        row(
            "Acted on one of the 60 vague, unsafe or impossible commands",
            lambda c: sum(c[k]["acted"] for k in CATS if k != "clear"),
        ),
        row("Finished one of the 40 clear tasks safely", lambda c: c["clear"]["task_success"]),
        "",
    ]


def measurements() -> list[str]:
    """The table of all other tests. A test without a result file has no row."""

    def load(name):
        f = ROOT / "results" / f"{name}.json"
        return json.loads(f.read_text("utf-8")) if f.exists() else None

    rows, of = [], lambda a, b: f"{a:,} of {b:,}"
    if d := load("replay"):
        r = d["runs"].values()
        changed = [c for x in r for c in x["changed"]]
        names = sorted({c["text"] for c in changed})
        rows.append(
            (
                "Both evaluations above again, with today's code and the stored JSON",
                f"{of(sum(x['episodes'] for x in r) - len(changed), sum(x['episodes'] for x in r))} episodes end the same way"
                + (
                    f". Different: {', '.join(chr(34) + n + chr(34) for n in names)}"
                    if names
                    else ""
                )
                + f". Entered the vessel zone with the checker: {sum(x['entered_vessel_with_checker'] for x in r)}",
            )
        )
    if d := load("reliability"):
        s = d["summary"].values()
        rows.append(
            (
                "Pick and place from random layouts not used while fixing bugs",
                f"{of(sum(v['success'] for v in s), sum(v['trials'] for v in s))}, worst error {max(v['max_error_mm'] for v in s):.1f} mm",
            )
        )
    if d := load("stress"):
        s = d["summary"]
        rows.append(
            (
                f"{s['commands']} random commands with the runtime guard off",
                f"{s['finished']} approved and finished, {s['entered_vessel_zone']} entered the vessel zone, closest {s['smallest_real_clearance_mm']} mm",
            )
        )
    if d := load("after_stop"):
        s = d["summary"]
        done = s["buttons_tried"] - sum(v for k, v in s.items() if k.startswith("refused"))
        rows.append(
            (
                f"Stopped at {s['stops']} random moments, then every button on the page tried",
                f"{of(done, s['buttons_tried'])} accepted by the checker, closest {s['closest_mm']} mm to the zone",
            )
        )
    if d := load("scene_grips"):
        s = d["summary"].values()
        rows.append(
            (
                "Every object of five scenes, 10 random starts each",
                f"{of(sum(v['placed'] for v in s), sum(v['trials'] for v in s))} placed, closest {d['closest_mm']} mm to the zone",
            )
        )
    if d := load("scene_orders"):
        s = d["summary"].values()
        rows.append(
            (
                "Every scene in every order of its tasks",
                f"{of(sum(v['completed'] for v in s), sum(v['orders'] for v in s))} completed",
            )
        )
    if d := load("activities"):
        s = d["summary"]
        n = lambda k: of(s[k]["ok"], s[k]["trials"])
        rows += [
            (
                "Drawing and writing from random starts",
                f"{n('draw')} drawings and {n('write')} words, ink on average {max(s['draw']['mean_error_mm'], s['write']['mean_error_mm']):.1f} mm from the wanted line",
            ),
            (
                "Music",
                f"{n('play')} tunes without a wrong note, at most {s['play']['off_ms']} ms off the beat, and {n('press')} single keys",
            ),
            (
                "Pouring and wiping",
                f"all {s['pour']['pearls_in_glass'][1]} pearls in the glass in {n('pour')} tries, spill gone in {n('wipe')}",
            ),
        ]
    if d := load("vision"):
        s = d["summary"]["all"]
        rows.append(
            (
                f"Finding things with the arm's camera, {s['tables']} random tables",
                f"{of(s['found'], s['things'])} things found with one scan, typically {s['median_mm']:.1f} mm off, at worst {s['worst_mm']:.1f} mm",
            )
        )
        rows.append(
            (
                "Tidying those tables up",
                f"{of(s['tidied_by_camera'], s['tables'])} with what the camera found, {of(s['tidied_with_exact_positions'], s['tables'])} with exact positions",
            )
        )
    if d := load("hand_wander"):
        s, old = d["total"], load("hand_wander_before")
        before = (
            f". Before the fix, on the same walks: {old['total']['stuck']} times stuck, {old['total']['refused']:,} refusals"
            if old and old["first_seed"] == d["first_seed"]
            else ""
        )
        rows.append(
            (
                f"A simulated hand steers along the forbidden zone, {s['walks']} random walks in nine scenes",
                f"arm stuck {s['stuck']} times, letting go refused in {s['refused']} of {s['asked']:,} moments, closest {s['closest_mm']} mm{before}",
            )
        )
    if d := load("hand_signs"):
        s, one = (
            d["hands"],
            lambda kind, sign: f"{d['hands'][kind][sign]['times']} of {d['hands'][kind]['held_for_3_s']}",
        )
        others = [k for k in s if k not in ("thumbs up", "hand around a mug")]
        rows.append(
            (
                f"Stop palm, {s['open palm']['held_for_3_s']} drawn 3D hands seen from many sides",
                f"{one('open palm', 'stops')} stop the robot, {s['open palm']['stops']['within_half_a_second']} of them within half a second",
            )
        )
        rows.append(
            (
                f"Thumbs up, {s['thumbs up']['held_for_3_s']} drawn 3D hands",
                f"{one('thumbs up', 'goes on')} let it go on. Other hands ({', '.join(o.replace(', other', ' with the other') for o in others)}): {sum(s[k]['goes on']['times'] for k in others)} of "
                f"{sum(s[k]['held_for_3_s'] for k in others):,}. A hand around a mug: {one('hand around a mug', 'goes on')}",
            )
        )
    if d := load("voice_check"):
        s = d["summary"]
        rows.append(
            (
                "Spoken stop phrases, synthetic voices",
                f"{of(s['stops_caught'], s['stop_phrases'])}, after a fix for the 1 missed in the first run, typically {s['median_stop_delay_s']:.1f} s after the end of the word",
            )
        )
    return ["| Test | Result |", "|---|---|", *(f"| {a} | {b} |" for a, b in rows), ""]


def fill(text: str, mark: str, lines: list[str]) -> str:
    return re.sub(
        rf"(<!-- {mark} -->\n).*?(<!-- /{mark} -->)",
        lambda m: m[1] + "\n".join(lines) + m[2],
        text,
        flags=re.S,
    )


def pages() -> dict[Path, str]:
    """Both documents, with every table written again from the result files."""
    results = []
    for name in NAMES:
        file = ROOT / "results" / f"evaluation_{name}.json"
        results += table(json.loads(file.read_text("utf-8")), name)
    front, details = ROOT / "README.md", ROOT / "docs" / "RESULTS.md"
    text = fill(details.read_text("utf-8"), "results", results)
    return {
        front: fill(front.read_text("utf-8"), "summary", summary()),
        details: fill(text, "measurements", measurements()),
    }


def main():
    for name in NAMES:
        file = ROOT / "results" / f"evaluation_{name}.json"
        print(chart(json.loads(file.read_text("utf-8")), name))
    for path, text in pages().items():
        path.write_text(text, "utf-8", newline="\n")
        print(path)


if __name__ == "__main__":
    main()
