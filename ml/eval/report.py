"""Markdown report of a harness run: one table per split and threshold. Aggregates only (BR-11)."""

from __future__ import annotations

POSITIONS = ("GKP", "DEF", "MID", "FWD", "ALL")


def _f(x: float) -> str:
    return f"{x:.2f}"


def table(scores: list[dict], split: str, minutes: int) -> str:
    rows = [s for s in scores if s["split"] == split and s["min_minutes"] == minutes]
    methods = list(dict.fromkeys(s["method"] for s in rows))
    lines = ["| Method | Pos | n | R@1 (95% CI) | R@5 | R@10 | MRR | Top-10 overlap |",
             "|---|---|---|---|---|---|---|---|"]
    for pos in POSITIONS:
        here = [s for s in rows if s["position"] == pos]
        if not here:
            continue
        r = here[0]
        lines.append(f"| *random* | {pos} | {r['players']} | {_f(_k(r['random_recall'], 1))} "
                     f"| {_f(_k(r['random_recall'], 5))} | {_f(_k(r['random_recall'], 10))} | {_f(r['random_mrr'])} | |")
        for m in methods:
            s = next((x for x in here if x["method"] == m), None)
            if s is None:
                continue
            lo, hi = s["recall1_ci"]
            lines.append(f"| {m} | {pos} | {s['players']} | {_f(_k(s['recall'], 1))} ({_f(lo)}–{_f(hi)}) "
                         f"| {_f(_k(s['recall'], 5))} | {_f(_k(s['recall'], 10))} | {_f(s['mrr'])} | {_f(s['overlap'])} |")
    return "\n".join(lines)


def _k(d: dict, k: int) -> float:
    return d[k] if k in d else d[str(k)]


def markdown(payload: dict) -> str:
    d = payload["dataset"]
    out = [f"# Self-retrieval harness run {payload['run_id']}",
           "",
           f"Dataset {d['version']} ({d['latest_final_season_id']}, gameweeks to {d['latest_final_gameweek_number']}); "
           f"seed {payload['seed']}; {payload['folds']} folds over players for learned methods; "
           f"top-{payload['overlap_k']} overlap; git {payload['git_commit'] or 'n/a'}.",
           "R@k: share of queries whose own other-half profile ranks in the top k (both directions). "
           "MRR: mean of 1/rank. Overlap: Jaccard of the 10 nearest others in each half. "
           "95% CI: bootstrap over players. *random*: the expectation for a random ranking."]
    for split, halves in payload["splits"].items():
        for minutes in sorted({s["min_minutes"] for s in payload["scores"]}):
            out += ["", f"## {split}, {minutes}+ minutes per half",
                    f"Half A gameweeks {halves['half_a']}; half B {halves['half_b']}.", "",
                    table(payload["scores"], split, minutes)]
    paired = payload.get("paired_vs_v1", [])
    if paired:
        out += ["", "## MRR difference from v1_exact on the same players (95% bootstrap CI over players)",
                "Positive: the method ranks players' own other-half profile higher than V1 does. "
                "An interval that excludes 0 is marked *.", ""]
        for split in payload["splits"]:
            for minutes in sorted({p["min_minutes"] for p in paired}):
                rows = [p for p in paired if p["split"] == split and p["min_minutes"] == minutes]
                methods = list(dict.fromkeys(p["method"] for p in rows))
                out += [f"**{split}, {minutes}+**", "", "| Method | " + " | ".join(POSITIONS) + " |",
                        "|---|" + "---|" * len(POSITIONS)]
                for m in methods:
                    cells = []
                    for pos in POSITIONS:
                        p = next((x for x in rows if x["method"] == m and x["position"] == pos), None)
                        if p is None:
                            cells.append("")
                            continue
                        lo, hi = p["ci"]
                        star = "*" if lo > 0 or hi < 0 else ""
                        cells.append(f"{p['mrr_difference']:+.2f} ({lo:+.2f} to {hi:+.2f}){star}")
                    out.append(f"| {m} | " + " | ".join(cells) + " |")
                out.append("")
    dropped = {(s["method"], s["position"], tuple(s["dropped"])) for s in payload["scores"] if s["dropped"]}
    if dropped:
        out += ["", "Features dropped for no variation in a half: "
                + "; ".join(f"{m} {p}: {', '.join(f)}" for m, p, f in sorted(dropped))]
    return "\n".join(out) + "\n"
