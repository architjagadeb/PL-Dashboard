"""Stage 3, steps 1 and 2 (shrinkage, the fair cosine/PCA re-test, Mahalanobis and the Euclidean plus
cosine hybrid), on both exams, judged by the decision rule.

Every method here uses V1's 7 statistics (B0). Settings: 900 season minutes (V1's) and the automatic
30% threshold. Writes ml/eval/results/stage3-<run>.json and .md (git-ignored):
- the combined table (halves and cross-season MRR with 95% CIs, paired difference from V1, verdict);
- movers, stayers and mid-season movers on the cross-season exam;
- the shrinkage strength and hybrid blend weight each fold chose (tuned on training players only).

    uv run python -m ml.experiments.stage3
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from collections import defaultdict

import numpy as np

from ml.data import frames
from ml.eval import combined, crossseason, thresholds
from ml.eval.__main__ import RESULTS, SEED
from ml.experiments.shrinkage import ShrinkMethod, stage3_methods
from ml.experiments.step2 import HybridMethod, step2_methods

PAST_SEASON = "2025/26"
ORDER = ("v1_exact", "v1_shrunk_shared", "v1_shrunk_per_stat", "cosine_b0", "cosine_b0_shrunk", "pca_b0",
         "pca_b0_shrunk", "mahalanobis_b0", "mahalanobis_b0_shrunk", "hybrid_b0")
LABELS = {"v1_exact": "V1 exact", "v1_shrunk_shared": "V1 + shrinkage (one strength)",
          "v1_shrunk_per_stat": "V1 + shrinkage (per statistic)", "cosine_b0": "Cosine, V1's 7 stats",
          "cosine_b0_shrunk": "Cosine, V1's 7 stats + shrinkage", "pca_b0": "PCA then Euclidean, V1's 7 stats",
          "pca_b0_shrunk": "PCA then Euclidean, V1's 7 stats + shrinkage",
          "mahalanobis_b0": "Mahalanobis, V1's 7 stats", "mahalanobis_b0_shrunk": "Mahalanobis, V1's 7 stats + shrinkage",
          "hybrid_b0": "Euclidean + cosine hybrid, V1's 7 stats"}


def all_methods():
    return stage3_methods() + step2_methods()


def chosen(methods) -> dict:
    """Per shrinkage method: the settings its folds picked, by position."""
    out = {}
    for m in methods:
        if isinstance(m, (ShrinkMethod, HybridMethod)):
            by = defaultdict(list)
            for c in m.chosen:
                by[c["position"]].append(c["setting"])
            out[m.name] = {"mode": m.mode if isinstance(m, ShrinkMethod) else "alpha", "by_position": dict(by)}
    return out


def run(data: frames.MLData, seed: int = SEED) -> dict:
    settings = {"auto 30%": thresholds.automatic(0.3, len(data.final_gameweeks)), "900": 900.0}
    groups = None
    archive = frames.DEFAULT_DATABASE.parent / "raw" / "fpl"
    if archive.exists():
        groups = crossseason.club_groups(crossseason.join_dates(data, frames.DEFAULT_DATABASE, archive), PAST_SEASON)
    halves = {"thresholds": settings, "coverage": {}, "scores": [], "paired_vs_v1": []}
    cross = {"past_season": PAST_SEASON, "past_minutes": 900.0, "settings": {}}
    tuned = {"halves": {}, "cross": {}}
    for label, t in settings.items():
        methods = all_methods()
        part = thresholds.run(data, {label: t}, seed, methods)
        for key in ("scores", "paired_vs_v1"):
            halves[key] += part[key]
        halves["coverage"].update(part["coverage"])
        tuned["halves"][label] = chosen(methods)
        methods = all_methods()
        cross["settings"][f"{t:.0f}"] = crossseason.run_setting(data, PAST_SEASON, 900.0, t, methods, seed, groups)
        tuned["cross"][label] = chosen(methods)
    return {"halves": halves, "cross": cross, "tuned": tuned}


def group_table(cross: dict) -> str:
    lines = ["| Threshold | Group | Players | Method | MRR (95% CI) | Random | vs V1 |", "|---|---|---|---|---|---|---|"]
    for t, rows in cross["settings"].items():
        for g in crossseason.GROUPS[1:]:
            for m in ORDER:
                r = next((x for x in rows if x["position"] == g and x["method"] == m), None)
                if r is None:
                    continue
                d = r.get("mrr_vs_v1")
                vs = "" if m == "v1_exact" or d is None else f"{d['difference']:+.2f} ({d['ci'][0]:+.2f} to {d['ci'][1]:+.2f})"
                lines.append(f"| {t} | {g} | {r['queries']} | {LABELS[m]} | {r['mrr']:.2f} "
                             f"({r['ci']['mrr'][0]:.2f}–{r['ci']['mrr'][1]:.2f}) | {r['random_mrr']:.2f} | {vs} |")
    return "\n".join(lines)


def tuned_table(tuned: dict) -> str:
    lines = ["| Exam | Threshold | Method | GKP | DEF | MID | FWD |", "|---|---|---|---|---|---|---|"]
    for exam, by_t in tuned.items():
        for label, methods in by_t.items():
            for name, info in methods.items():
                unit = {"shared": "", "per_stat": "×", "alpha": ""}[info["mode"]]
                cells = []
                for pos in ("GKP", "DEF", "MID", "FWD"):
                    v = info["by_position"].get(pos, [])
                    cells.append(", ".join(f"{x:g}{unit}" for x in v) if v else "")
                lines.append(f"| {exam} | {label} | {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    data = frames.load(frames.DEFAULT_DATABASE)
    out = run(data)
    run_id = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    out["halves"]["run_id"] = out["cross"]["run_id"] = run_id
    text, verdicts = combined.build(out["halves"], out["cross"], ORDER, LABELS)
    md = "\n".join([text, "## Movers and stayers (cross-season exam)", "", group_table(out["cross"]), "",
                    "## Settings chosen per fold (tuned on training players only)", "",
                    "Shared: pseudo-minutes k. Per statistic: multiplier c on the empirical-Bayes strengths "
                    "(c = 1 is pure empirical Bayes; 0 switches shrinkage off). Hybrid: blend weight α "
                    "(1 = Euclidean, 0 = cosine).", "", tuned_table(out["tuned"]), ""])
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"stage3-{run_id}.json").write_text(json.dumps({**out, "verdicts": verdicts, "dataset": data.dataset},
                                                              indent=2, default=_json))
    (RESULTS / f"stage3-{run_id}.md").write_text(md)
    print(md)
    return 0


def _json(x):
    if isinstance(x, (np.integer, np.floating)):
        return x.item()
    return str(x)


if __name__ == "__main__":
    sys.exit(main())
