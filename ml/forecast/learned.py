"""uv run python -m ml.forecast.learned: learned quantile forecasts against the baselines (aggregates only).

Runs the model twice: with every feature, and without FPL fixture difficulty (whose archived values
may have been revised after early gameweeks; features.py). Writes ml/eval/results/forecast-learned-<run>
.json and .md (git-ignored).
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

from ml.data import frames
from ml.eval.__main__ import RESULTS
from ml.forecast import baselines as b
from ml.forecast import features as feat
from ml.forecast import models as m
from ml.forecast.__main__ import LABELS

GROUPS = {"minutes_last": "recent minutes", "minutes_last3": "recent minutes", "minutes_last5": "recent minutes",
          "minutes_season": "season minutes", "played_share_last5": "how often he plays",
          "full_share_last5": "how often he plays", "starts_last5": "starts", "starts_share_season": "starts",
          "gameweeks_in_league": "time in the league", "position": "position",
          "window_fixtures": "fixtures in the window", "window_home": "home fixtures",
          "window_difficulty": "FPL fixture difficulty"}


def group(feature: str) -> str:
    if feature in GROUPS:
        return GROUPS[feature]
    stat, _, span = feature.partition("_p90_")
    return f"{LABELS[stat].replace(' per 90', '')} per 90 ({'last 5' if span == 'last5' else 'season'})"


def importance_table(imps: dict) -> dict[str, list[tuple[str, float]]]:
    out = {}
    for t, s in imps.items():
        g = s.groupby(s.index.map(group)).sum()
        g = g[g > 0]
        share = (g / g.sum()).sort_values(ascending=False) if g.sum() > 0 else g
        out[t] = [(k, float(v)) for k, v in share.head(4).items()]
    return out


def main() -> int:
    data = frames.load(frames.DEFAULT_DATABASE)
    gw = frames.gameweek_frame(data.matches, data.stat_codes)
    sched = feat.schedule(frames.DEFAULT_DATABASE, data.dataset["latest_final_season_id"],
                          frames.DEFAULT_DATABASE.parent / "raw" / "fpl")
    base = m.baseline_rows(gw)
    runs = {}
    for name, drop in (("all features", ()), ("without fixture difficulty", ("window_difficulty",))):
        model, imps = m.evaluate(gw, data.matches, sched, drop=drop)
        runs[name] = (m.compare(model, base), imps)
    cmp_all, imps = runs["all features"]
    cmp_nofdr = {c.target: c for c in runs["without fixture difficulty"][0]}
    run_id = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [f"# Learned forecasts against the baselines {run_id}", "",
             f"Test origins {m.FIRST_TEST_ORIGIN}–{int(gw.gameweek_number.max()) - b.HORIZON}; each trained on windows "
             "finished by its origin. MAE on the same pairs for all three. Difference: model minus the better "
             "baseline, 95% CI by bootstrap over players. Coverage of the 80% range: all players / regulars "
             "(60+ minutes in 3 of the last 5 gameweeks, judged at the origin).", "",
             "| Target | Pairs | MAE last 5 | MAE season | MAE model | Model − better baseline | Better? | "
             "Coverage last 5 | Coverage season | Coverage model | Without difficulty |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = m.HEADLINE + [t for t in m.TARGETS if t not in m.HEADLINE]
    by_t = {c.target: c for c in cmp_all}
    for t in order:
        c = by_t.get(t)
        if c is None:
            continue
        cov = lambda k: f"{c.coverage[k][0]:.0%} / {c.coverage[k][1]:.0%}"  # noqa: E731
        nf = cmp_nofdr.get(t)
        nf_txt = "" if nf is None else f"{nf.mae['model']:.2f}, {nf.diff:+.2f} ({nf.ci[0]:+.2f} to {nf.ci[1]:+.2f})"
        star = "" if t in m.HEADLINE else " *"
        lines.append(f"| {LABELS[t]}{star} | {c.pairs} | {c.mae['last5']:.2f} | {c.mae['season']:.2f} | "
                     f"{c.mae['model']:.2f} | {c.diff:+.2f} ({c.ci[0]:+.2f} to {c.ci[1]:+.2f}) vs {c.better_baseline} | "
                     f"{'yes' if c.better else 'no'} | {cov('last5')} | {cov('season')} | {cov('model')} | {nf_txt} |")
    lines += ["", "\\* kept in the table, not a headline target.", "", "## What the models lean on (permutation importance, "
              "median model, share of the total)", ""]
    for t, top in importance_table(imps).items():
        lines.append(f"- **{LABELS[t]}:** " + "; ".join(f"{k} {v:.0%}" for k, v in top))
    text = "\n".join(lines) + "\n"
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = {"run_id": run_id, "dataset": data.dataset,
               "comparisons": {name: [c.__dict__ for c in cs] for name, (cs, _) in runs.items()},
               "importance": importance_table(imps)}
    (RESULTS / f"forecast-learned-{run_id}.json").write_text(json.dumps(payload, indent=2, default=str))
    (RESULTS / f"forecast-learned-{run_id}.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
