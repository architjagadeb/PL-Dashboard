"""uv run python -m ml.forecast.followups: range calibration and the two-part minutes model (aggregates only).

Writes ml/eval/results/forecast-followups-<run>.json and .md (git-ignored).
"""

from __future__ import annotations

import datetime as dt
import json
import sys

import numpy as np
import pandas as pd

from ml.data import frames
from ml.eval.__main__ import RESULTS
from ml.forecast import baselines as b
from ml.forecast import calibration as cal
from ml.forecast import features as feat
from ml.forecast import models as m
from ml.forecast import twopart as tp
from ml.forecast.__main__ import LABELS

FIRST_ORIGIN = m.FIRST_TRAIN_ORIGIN + b.HORIZON     # 6: the first origin with any finished training window


def pct(x: float) -> str:
    return "–" if x != x else f"{x:.0%}"


def calibration_table(q: pd.DataFrame) -> tuple[list[str], dict]:
    c = cal.calibrate(q)
    g = cal.calibrate(q, by=("regular",))[["lo_cal", "hi_cal"]].rename(columns={"lo_cal": "lo_grp", "hi_cal": "hi_grp"})
    c = c.join(g)
    scored = c[c["lo_cal"].notna() & c["lo_grp"].notna() & (c["origin"] >= m.FIRST_TEST_ORIGIN)]
    lines = ["| Target | Pairs | Margin added (range units) | Before: all | Before: regulars | After: all | After: regulars "
             "| Regulars and others calibrated separately: all | … regulars |",
             "|---|---|---|---|---|---|---|---|---|"]
    payload = {}
    for t in m.HEADLINE + [t for t in m.TARGETS if t not in m.HEADLINE]:
        part = scored[scored["target"] == t]
        if part.empty:
            continue
        reg = part[part["regular"].astype(bool)]
        row = {"pairs": len(part), "margin": float(part["margin"].mean()),
               "before": (cal.coverage(part, "lo", "hi"), cal.coverage(reg, "lo", "hi")),
               "after": (cal.coverage(part, "lo_cal", "hi_cal"), cal.coverage(reg, "lo_cal", "hi_cal")),
               "after_by_group": (cal.coverage(part, "lo_grp", "hi_grp"), cal.coverage(reg, "lo_grp", "hi_grp"))}
        payload[t] = row
        star = "" if t in m.HEADLINE else " *"
        lines.append(f"| {LABELS[t]}{star} | {row['pairs']} | {row['margin']:+.2f} | {pct(row['before'][0])} | "
                     f"{pct(row['before'][1])} | {pct(row['after'][0])} | {pct(row['after'][1])} | "
                     f"{pct(row['after_by_group'][0])} | {pct(row['after_by_group'][1])} |")
    origins = sorted(scored["origin"].unique())
    return lines, {"origins": [int(o) for o in origins], "targets": payload}


def main() -> int:
    data = frames.load(frames.DEFAULT_DATABASE)
    gw = frames.gameweek_frame(data.matches, data.stat_codes)
    sched = feat.schedule(frames.DEFAULT_DATABASE, data.dataset["latest_final_season_id"],
                          frames.DEFAULT_DATABASE.parent / "raw" / "fpl")
    base = m.baseline_rows(gw)

    # 1. Calibration of the quantile models' ranges.
    q, _ = m.evaluate(gw, data.matches, sched, first=FIRST_ORIGIN, importance=False)
    cal_lines, cal_payload = calibration_table(q)

    # 2. Two-part minutes model.
    two, steps = tp.evaluate(gw, data.matches, sched, first=FIRST_ORIGIN)
    two_c = cal.calibrate(two, by=("regular",))
    test = two_c[two_c["origin"] >= m.FIRST_TEST_ORIGIN]
    q_min = q[(q["target"] == "minutes") & (q["origin"] >= m.FIRST_TEST_ORIGIN)]
    variants = {"two-part, expected": test.assign(forecast=test["expected"]),
                "two-part, median": test.assign(forecast=test["median"])}
    rows, payload2 = [], {}
    for name, v in variants.items():
        vb = m.compare(v, {k: base[k] for k in b.KINDS})[0]
        vq = m.compare(v, {"quantile model": q_min})[0]
        payload2[name] = {"vs_baselines": vb.__dict__, "vs_quantile": vq.__dict__}
        rows.append((name, vb, vq))
    qb = m.compare(q_min, {k: base[k] for k in b.KINDS})[0]
    later = test[test["lo_cal"].notna()]
    later_reg = later[later["regular"].astype(bool)]
    cov2 = {"before": (cal.coverage(later, "lo", "hi"), cal.coverage(later_reg, "lo", "hi")),
            "after": (cal.coverage(later, "lo_cal", "hi_cal"), cal.coverage(later_reg, "lo_cal", "hi_cal")),
            "pairs": len(later)}

    s_test = steps[steps["origin"] >= m.FIRST_TEST_ORIGIN]
    played = (s_test["minutes_gw"] > 0).to_numpy()
    p = s_test["p_play"].to_numpy()
    ref = s_test["played_share_last5"].to_numpy()
    rel = tp.reliability(p, played)
    by_step = {int(k): (tp.brier(g["p_play"].to_numpy(), (g["minutes_gw"] > 0).to_numpy()),
                        tp.brier(g["played_share_last5"].to_numpy(), (g["minutes_gw"] > 0).to_numpy()))
               for k, g in s_test.groupby("step")}

    run_id = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    L = [f"# Forecast follow-ups {run_id}", "", "## 1. Range calibration (quantile models)", "",
         f"Origins {cal_payload['origins'][0]}–{cal_payload['origins'][-1]} (origin 8 has no finished earlier "
         "forecast to calibrate from). Same rows before and after. Target 80%.", "", *cal_lines, "",
         "## 2. Two-part minutes model", "",
         f"Origins {m.FIRST_TEST_ORIGIN}–{int(test.origin.max())}, 3-gameweek minutes. MAE on the pairs all compared methods share.", "",
         "| Forecast | Pairs | MAE | Better baseline (MAE) | Diff vs it (95% CI) | Better? | Quantile model MAE | Diff vs it (95% CI) | Better? |",
         "|---|---|---|---|---|---|---|---|---|"]
    L.append(f"| Quantile model (current) | {qb.pairs} | {qb.mae['model']:.2f} | {qb.better_baseline} ({qb.mae[qb.better_baseline]:.2f}) | "
             f"{qb.diff:+.2f} ({qb.ci[0]:+.2f} to {qb.ci[1]:+.2f}) | {'yes' if qb.better else 'no'} | – | – | – |")
    for name, vb, vq in rows:
        L.append(f"| {name} | {vb.pairs} | {vb.mae['model']:.2f} | {vb.better_baseline} ({vb.mae[vb.better_baseline]:.2f}) | "
                 f"{vb.diff:+.2f} ({vb.ci[0]:+.2f} to {vb.ci[1]:+.2f}) | {'yes' if vb.better else 'no'} | "
                 f"{vq.mae['quantile model']:.2f} | {vq.diff:+.2f} ({vq.ci[0]:+.2f} to {vq.ci[1]:+.2f}) | {'yes' if vq.better else 'no'} |")
    L += ["", f"Two-part range coverage, origins {int(later.origin.min())}–{int(later.origin.max())} ({cov2['pairs']} pairs): "
          f"before calibration {pct(cov2['before'][0])} all / {pct(cov2['before'][1])} regulars; "
          f"after {pct(cov2['after'][0])} / {pct(cov2['after'][1])}.", "",
          "### Is the \"plays\" probability calibrated?", "",
          f"{len(p)} player-gameweeks. Brier score (0 perfect): model {tp.brier(p, played):.3f}, "
          f"reference (share of last 5 gameweeks played) {tp.brier(ref, played):.3f}. "
          f"Average gap between forecast and observed share: {tp.calibration_error(p, played):.1%}.", "",
          "| Forecast probability | Player-gameweeks | Mean forecast | Actually played |", "|---|---|---|---|"]
    for idx, r in rel.iterrows():
        L.append(f"| {idx} | {int(r['rows'])} | {r['forecast']:.0%} | {r['happened']:.0%} |")
    L += ["", "| Step | Brier, model | Brier, reference |", "|---|---|---|"]
    for k, (bm, br) in by_step.items():
        L.append(f"| {k} gameweek{'s' if k > 1 else ''} ahead | {bm:.3f} | {br:.3f} |")
    text = "\n".join(L) + "\n"
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = {"run_id": run_id, "dataset": data.dataset, "calibration": cal_payload, "two_part": payload2,
           "quantile_vs_baselines": qb.__dict__, "two_part_coverage": cov2,
           "plays": {"brier": tp.brier(p, played), "brier_reference": tp.brier(ref, played),
                     "calibration_error": tp.calibration_error(p, played), "by_step": by_step,
                     "reliability": rel.reset_index().to_dict("records")}}
    (RESULTS / f"forecast-followups-{run_id}.json").write_text(json.dumps(out, indent=2, default=str))
    (RESULTS / f"forecast-followups-{run_id}.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
