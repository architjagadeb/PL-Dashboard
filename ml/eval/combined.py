"""Combined table: the two exams side by side, judged by the decision rule (ML_ROADMAP Stage 3).

Reads the latest threshold-experiment results (the halves exam, at each product threshold) and the
latest cross-season results, and writes one table per threshold:

    rows      random, then every method run on both exams;
    halves    MRR with its 95% CI on the odd/even split (each player found from his other half);
    cross     MRR with its 95% CI, last season's profile → this season's pool;
    vs V1     the paired MRR difference from V1 on the same players, with its 95% CI;
    verdict   the decision rule, applied mechanically (``verdict``).

The headline metric is MRR: it uses the full rank, so it is the most sensitive of the five. R@1/5/10
and the top-10 overlap are in each exam's own results file.

    uv run python -m ml.eval.combined [--halves <thresholds json>] [--cross <crossseason json>]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from ml.eval.__main__ import RESULTS

ORDER = ("v1_exact", "v1_all_features", "v1_football", "cosine", "pca_euclidean")
LABELS = {"v1_exact": "V1 exact", "v1_all_features": "V1 all stats",
          "v1_football": "V1 all stats minus composites and team stats", "cosine": "Cosine",
          "pca_euclidean": "PCA then Euclidean"}
SPLIT = "odd_even"


@dataclass
class Exam:
    mrr: float
    ci: tuple[float, float]
    diff: float | None = None          # paired MRR difference from V1
    diff_ci: tuple[float, float] | None = None


def verdict(method: Exam, v1: Exam, other: Exam, other_v1: Exam) -> str:
    """The decision rule (ML_ROADMAP section 5, "Decision rule"), applied to one method:

    - "adopt candidate": higher MRR than V1 on both exams; on at least one exam the method's 95% CI
      lies wholly above V1's (no overlap); and on neither is it clearly worse (paired difference
      interval wholly below zero).
    - "exams disagree": clearly better on one exam (paired interval wholly above zero) and lower than V1
      on the other, or clearly worse on one and higher on the other.
    - "no: not separated from V1": higher on both, but no exam separates it from V1.
    - "no": anything else (no gain).

    "Clearly" uses the paired difference, the more sensitive test; the adoption bar uses the
    non-overlapping intervals the owner set, which is stricter.
    """
    exams = ((method, v1), (other, other_v1))
    higher = [m.mrr > b.mrr for m, b in exams]
    clearly_better = [m.diff_ci is not None and m.diff_ci[0] > 0 for m, _ in exams]
    clearly_worse = [m.diff_ci is not None and m.diff_ci[1] < 0 for m, _ in exams]
    if all(higher) and not any(clearly_worse):
        separated = any(m.ci[0] > b.ci[1] for m, b in exams)
        return "adopt candidate" if separated else "no: not separated from V1"
    for i in (0, 1):
        if (clearly_better[i] and not higher[1 - i]) or (clearly_worse[i] and higher[1 - i]):
            return "exams disagree"
    return "no"


def _latest(prefix: str) -> Path:
    files = sorted(RESULTS.glob(f"{prefix}-*.json"))
    if not files:
        raise SystemExit(f"no {prefix} results in {RESULTS}: run python -m ml.eval.{prefix} first")
    return files[-1]


def halves_exam(payload: dict, threshold: str) -> tuple[dict[str, Exam], dict]:
    rows = {s["method"]: s for s in payload["scores"]
            if s["split"] == SPLIT and s["threshold"] == threshold and s["position"] == "ALL"}
    paired = {p["method"]: p for p in payload["paired_vs_v1"]
              if p["split"] == SPLIT and p["threshold"] == threshold and p["position"] == "ALL"}
    out = {m: Exam(r["mrr"], tuple(r["ci"]["mrr"]),
                   paired[m]["mrr_difference"] if m in paired else None,
                   tuple(paired[m]["ci"]) if m in paired else None) for m, r in rows.items()}
    any_row = next(iter(rows.values()))
    return out, {"players": any_row["players"], "random_mrr": any_row["random_mrr"],
                 "covered": payload["coverage"][threshold]["ALL"]}


def cross_exam(payload: dict, minutes: float) -> tuple[dict[str, Exam], dict]:
    rows = [r for r in payload["settings"][f"{minutes:.0f}"] if r["position"] == "ALL"]
    out = {r["method"]: Exam(r["mrr"], tuple(r["ci"]["mrr"]),
                             r.get("mrr_vs_v1", {}).get("difference"),
                             tuple(r["mrr_vs_v1"]["ci"]) if "mrr_vs_v1" in r else None) for r in rows}
    return out, {"queries": rows[0]["queries"], "random_mrr": rows[0]["random_mrr"]}


def table(halves: dict, cross: dict, h_meta: dict, c_meta: dict, order=ORDER, labels=LABELS) -> tuple[list[str], list[dict]]:
    ci = lambda e: f"{e.mrr:.2f} ({e.ci[0]:.2f}–{e.ci[1]:.2f})"  # noqa: E731
    vs = lambda e: "" if e.diff is None else f"{e.diff:+.2f} ({e.diff_ci[0]:+.2f} to {e.diff_ci[1]:+.2f})"  # noqa: E731
    lines = ["| Method | Halves MRR (95% CI) | Halves vs V1 | Cross-season MRR (95% CI) | Cross-season vs V1 | Wins on both |",
             "|---|---|---|---|---|---|",
             f"| Random | {h_meta['random_mrr']:.2f} | | {c_meta['random_mrr']:.2f} | | |"]
    verdicts = []
    for m in order:
        if m not in halves or m not in cross:
            continue
        h, c = halves[m], cross[m]
        v = "(baseline)" if m == "v1_exact" else verdict(h, halves["v1_exact"], c, cross["v1_exact"])
        verdicts.append({"method": m, "verdict": v})
        lines.append(f"| {labels[m]} | {ci(h)} | {vs(h) if m != 'v1_exact' else ''} | {ci(c)} "
                     f"| {vs(c) if m != 'v1_exact' else ''} | {v} |")
    return lines, verdicts


def build(halves_payload: dict, cross_payload: dict, order=ORDER, labels=LABELS) -> tuple[str, dict]:
    out, record = [f"# Combined exams: halves {halves_payload['run_id']}, cross-season {cross_payload['run_id']}", "",
                   "MRR: 1 = always ranked first. Halves: odd/even gameweeks, all positions. Cross-season: "
                   f"{cross_payload['past_season']} season totals ({cross_payload['past_minutes']:.0f}+ minutes) → "
                   "this season's pool. Verdict: the decision rule (ML_ROADMAP section 5)."], {}
    for label, minutes in halves_payload["thresholds"].items():
        if f"{minutes:.0f}" not in cross_payload["settings"]:
            continue
        h, hm = halves_exam(halves_payload, label)
        c, cm = cross_exam(cross_payload, minutes)
        lines, verdicts = table(h, c, hm, cm, order, labels)
        title = f"{minutes:.0f} season minutes" + (f" ({label})" if label != f"{minutes:.0f}" else "")
        out += ["", f"## {title}", "",
                f"Halves: {hm['players']} players (of {hm['covered']} covered). Cross-season: {cm['queries']} players.", "",
                *lines]
        record[label] = verdicts
    return "\n".join(out) + "\n", record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ml.eval.combined", description=__doc__.splitlines()[0])
    ap.add_argument("--halves", type=Path)
    ap.add_argument("--cross", type=Path)
    args = ap.parse_args(argv)
    hp, cp = args.halves or _latest("thresholds"), args.cross or _latest("crossseason")
    text, record = build(json.loads(hp.read_text()), json.loads(cp.read_text()))
    stem = RESULTS / f"combined-{json.loads(hp.read_text())['run_id']}"
    stem.with_suffix(".md").write_text(text)
    stem.with_suffix(".json").write_text(json.dumps({"halves": hp.name, "cross": cp.name, "verdicts": record}, indent=2))
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
