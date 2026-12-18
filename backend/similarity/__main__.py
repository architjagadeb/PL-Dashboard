"""Local CLI: uv run python -m backend.similarity "<player name or id>" [--k N] [--min-minutes M] [--json]

Prints to this terminal only; nothing is written or sent anywhere (BR-11).
Exit codes: 0 result (including an excluded result), 1 player not found or ambiguous, 2 database or settings problem.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from backend.similarity import read_model
from backend.similarity.service import AmbiguousPlayer, PlayerNotFound, Result, SettingsError, similar_players
from backend.similarity.settings import SimilaritySettings


def render(r: Result) -> str:
    s, d, p, pool = r.settings, r.dataset, r.player, r.pool
    lines = [f"Configuration status: {r.configuration_status}",
             f"Configuration {s['name']}: {s['feature_set']}, {s['normalisation']}, {s['metric']}, "
             f"{s['weighting']} weights, {s['min_minutes']}+ minutes",
             f"Dataset {d['version']} ({d['latest_final_season_id']}, up to gameweek {d['latest_final_gameweek_number']})",
             "",
             f"{p['name']} ({p['club']}, {p['position']}), {p['minutes']} minutes"
             + (" [left the league]" if p["left_league"] else ""),
             ("Result: EXCLUDED (no list)" if r.outcome == "excluded" else
              "Result confidence: " + ("LOW CONFIDENCE" if r.confidence == "low" else "NORMAL"))]
    lines += [f"  - {reason}" for reason in r.reasons]
    if pool:
        lines.append(f"Pool: {pool.get('eligible', 0)} {pool['position']} players with {pool['min_minutes']}+ minutes; "
                     f"{pool['below_min_minutes']} below the minutes threshold not considered")
        for e in pool.get("excluded_missing_data", []):
            lines.append(f"  excluded (missing data): {e['name']}: {', '.join(e['missing'])}")
        if pool.get("features"):
            lines.append("Compared on (per 90): " + ", ".join(pool["features"]))
        if pool.get("features_dropped"):
            lines.append("Not used (missing for all or no variation): " + ", ".join(pool["features_dropped"]))
        if "list_covers" in pool:
            lines.append(f"List covers {pool['list_covers']}")
    for c in r.candidates:
        lines += ["", f"{c.rank:>2}. {c.name} ({c.club}), {c.minutes} min, distance {c.distance:.2f}"
                  + (" [under validated minutes]" if c.below_validated_minutes else "")
                  + (" [left the league]" if c.left_league else "")]
        lines += [f"      matches on: {m}" for m in c.matches_on] or ["      matches on: no single feature within 1 SD"]
        lines += [f"      differs on: {m}" for m in c.differs_on] or ["      differs on: no notable differences"]
    if r.candidates:
        lines += ["", "Distance: lower is more similar (z-score units within the position pool). "
                      "Statistical resemblance only, not equivalent ability (BR-08)."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m backend.similarity", description=__doc__.splitlines()[0])
    ap.add_argument("player", help="player name (partial is fine) or player ID")
    ap.add_argument("--k", type=int, help="list length (default: 10 for DEF/MID, 5 for GKP/FWD)")
    ap.add_argument("--min-minutes", type=int,
                    help="minimum season minutes (default 900, the validated threshold; 450 at the lowest, "
                         "and anything under 900 gives LOW CONFIDENCE results)")
    ap.add_argument("--database", type=Path, default=read_model.DEFAULT_DATABASE)
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    args = ap.parse_args(argv)
    settings = SimilaritySettings()
    if args.min_minutes is not None:
        settings = replace(settings, min_minutes=args.min_minutes)
    try:
        model = read_model.load(args.database)
    except (FileNotFoundError, read_model.ReadModelError) as e:
        print(f"Database problem: {e}", file=sys.stderr)
        return 2
    try:
        result = similar_players(model, args.player, settings, args.k)
    except AmbiguousPlayer as e:
        print(f"{e}. Use the player ID:", file=sys.stderr)
        for pid, row in e.options.iterrows():
            print(f"  {pid}: {row['name']} ({row['club']}, {row['position']}, {int(row['minutes'])} min)", file=sys.stderr)
        return 1
    except PlayerNotFound as e:
        print(str(e), file=sys.stderr)
        return 1
    except SettingsError as e:
        print(f"Settings problem: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result.as_dict(), indent=2, default=str) if args.json else render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
