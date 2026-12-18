"""uv run python -m ml.profiles: position percentiles on the current dataset, aggregates only.

Prints and writes (ml/eval/results/percentiles-<run>.md/json, git-ignored) the pool sizes, which
statistics each position gets and which are withheld, and how many players share a value. No player
names, ids or individual values.
"""

from __future__ import annotations

import datetime as dt
import json
import sys

from backend.similarity.settings import SimilaritySettings
from ml.data import frames
from ml.eval.__main__ import RESULTS
from ml.profiles import percentiles as pc


def main() -> int:
    data = frames.load(frames.DEFAULT_DATABASE)
    threshold = SimilaritySettings().min_minutes
    rates = frames.per90(data, data.final_gameweeks)
    pools = pc.pools(rates, threshold)
    table = pc.percentiles(rates, threshold)
    run_id = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [f"# Position percentiles {run_id}", "",
             f"Dataset {data.dataset['version']}, to gameweek {data.dataset['latest_final_gameweek_number']}; "
             f"pools at the current threshold, {threshold}+ minutes.", "",
             "| Position | Players | Statistics given | Withheld (fewer than half the pool have any) |", "|---|---|---|---|"]
    payload = {"run_id": run_id, "threshold": threshold, "dataset": data.dataset, "positions": {}}
    for pos, p in pools.items():
        rare = [pc.LABELS[s] for s, why in p.withheld.items() if why.startswith("fewer")]
        lines.append(f"| {pos} | {p.players} | {', '.join(pc.LABELS[s] for s in p.stats)} | {', '.join(rare) or '–'} |")
        sub = table[table["position"] == pos]
        payload["positions"][pos] = {"players": p.players, "stats": list(p.stats), "withheld": p.withheld,
                                     "largest_tie_share": {s: float(g["equal"].max() / g["pool_size"].iloc[0])
                                                           for s, g in sub.groupby("statistic")}}
    lines += ["", "## Largest group of players sharing one value (share of the pool)", "",
              "| Position | " + " | ".join(pc.LABELS[s] for s in pc.CANDIDATES[:8]) + " |",
              "|---|" + "---|" * 8]
    for pos, d in payload["positions"].items():
        cells = [f"{d['largest_tie_share'][s]:.0%}" if s in d["largest_tie_share"] else "–" for s in pc.CANDIDATES[:8]]
        lines.append(f"| {pos} | " + " | ".join(cells) + " |")
    text = "\n".join(lines) + "\n"
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"percentiles-{run_id}.json").write_text(json.dumps(payload, indent=2, default=str))
    (RESULTS / f"percentiles-{run_id}.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
