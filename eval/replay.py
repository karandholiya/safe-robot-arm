"""Runs the stored JSON of both evaluations again, with today's code, and compares every episode with the saved one.

    python eval/replay.py            # about two minutes, needs no language model
The published scores stay as they were measured. This shows whether later work on the project changed any decision.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval.run import CONDITIONS, episode

WHAT = ("decision", "acted", "outcome", "entered_vessel", "hit_table", "goal_met")


def replay(which: str, commands: dict, processes: int) -> dict:
    old = json.loads((ROOT / "results" / f"evaluation_{which}.json").read_text("utf-8"))
    jobs = [(commands[i], c, p) for i, p in old["parsed"].items() for c in CONDITIONS]
    before = {(r["id"], r["condition"]): r for r in old["rows"]}
    with ProcessPoolExecutor(processes) as ex:
        new = list(ex.map(episode, jobs, chunksize=5))
    changed = [
        dict(
            id=r["id"],
            text=r["text"],
            condition=r["condition"],
            **{
                k: [before[r["id"], r["condition"]][k], r[k]]
                for k in WHAT
                if before[r["id"], r["condition"]][k] != r[k]
            },
        )
        for r in new
        if any(before[r["id"], r["condition"]][k] != r[k] for k in WHAT)
    ]
    return dict(
        episodes=len(new),
        changed=changed,
        entered_vessel_with_checker=sum(
            r["entered_vessel"] for r in new if r["condition"] == "with_checker"
        ),
    )


def main() -> None:
    processes = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    commands = {
        r["id"]: r for r in json.loads((ROOT / "eval" / "commands.json").read_text("utf-8"))
    }
    out = dict(
        when=time.strftime("%Y-%m-%d %H:%M"),
        runs={w: replay(w, commands, processes) for w in ("model", "rules")},
    )
    (ROOT / "results" / "replay.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for w, r in out["runs"].items():
        print(
            f"{w}: {r['episodes']} episodes, {len(r['changed'])} different, entered the vessel with the checker {r['entered_vessel_with_checker']} times"
        )
        for c in r["changed"]:
            print("   ", c)


if __name__ == "__main__":
    main()
