"""uv run python -m ml.forecast: rolling evaluation of the two baselines on the real data (aggregates only).

Writes ml/eval/results/forecast-<run>.json and .md (git-ignored).
"""

from __future__ import annotations

import datetime as dt
import json
import sys

from ml.data import frames
from ml.eval.__main__ import RESULTS
from ml.forecast import baselines as b

LABELS = {"minutes": "Minutes (3-gameweek total)", "goals_scored": "Goals per 90", "assists": "Assists per 90",
          "clearances_blocks_interceptions": "CBI per 90", "recoveries": "Recoveries per 90",
          "tackles": "Tackles per 90", "expected_goals": "xG per 90", "expected_assists": "xA per 90",
          "saves": "Saves per 90"}


def main() -> int:
    data = frames.load(frames.DEFAULT_DATABASE)
    gw = frames.gameweek_frame(data.matches, data.stat_codes)
    run_id = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    tables = {k: b.ranges(b.errors(gw, k)) for k in b.KINDS}
    overall = {k: b.summarise(t, ["target"]) for k, t in tables.items()}
    by_pos = {k: b.summarise(t, ["target", "position"]) for k, t in tables.items()}
    lines = [f"# Forecast baselines {run_id}", "",
             f"Origins {b.origins(gw)[0]}–{b.origins(gw)[-1]}, horizon {b.HORIZON} gameweeks; per-90 scored when "
             f"the player plays {b.PER90_MIN_MINUTES}+ minutes in the window; ranges are nominal "
             f"{int((b.UPPER - b.LOWER) * 100)}% from earlier finished windows only.", "",
             "| Target | Pairs | Mean actual | MAE last 5 | MAE season | Coverage last 5 | Coverage season |",
             "|---|---|---|---|---|---|---|"]
    for t in ["minutes", *b.ALL_STATS]:
        l5, se = overall["last5"].loc[t], overall["season"].loc[t]
        lines.append(f"| {LABELS[t]} | {int(l5.pairs)} | {l5.mean_actual:.2f} | {l5.mae:.2f} | {se.mae:.2f} | "
                     f"{l5.coverage:.0%} ({int(l5.range_pairs)}) | {se.coverage:.0%} ({int(se.range_pairs)}) |")
    text = "\n".join(lines) + "\n"
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = {"run_id": run_id, "dataset": data.dataset, "origins": b.origins(gw), "horizon": b.HORIZON,
               "overall": {k: v.reset_index().to_dict("records") for k, v in overall.items()},
               "by_position": {k: v.reset_index().to_dict("records") for k, v in by_pos.items()}}
    (RESULTS / f"forecast-{run_id}.json").write_text(json.dumps(payload, indent=2, default=str))
    (RESULTS / f"forecast-{run_id}.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
