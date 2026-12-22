"""Fan mode's "Who's the next …?": the young players closest to a chosen star (owner decision, 2026-12-22).

It adds nothing to the similarity method: the ranking is V1's, on the opt-in pool of the extended Similar
list, and this only keeps the players young enough. The nearest young player can still be nothing like the
star, so each one carries the place among everybody, and `close` only marks the closest quarter. That
share is a product choice, not a calibrated threshold.
"""

from __future__ import annotations

from datetime import date

from backend.api.directory import ages
from backend.similarity.read_model import ReadModel
from backend.similarity.service import Result

CLOSE_SHARE = 0.25
ALIKE = 3


def young_matches(model: ReadModel, result: Result, star: int, age_max: int, limit: int, as_of: date) -> dict:
    """The closest active players aged ``age_max`` or under, and younger than the star."""
    age = ages(model.players["birth_date"], as_of)
    star_age = age[star]
    rows, unknown = [], 0
    for c in result.candidates:
        if c.left_league:
            continue
        if age[c.player_id] != age[c.player_id]:      # no birth date: not guessed
            unknown += 1
            continue
        if age[c.player_id] > age_max or age[c.player_id] >= star_age:
            continue
        rows.append(c)
    others = len(result.candidates)
    items = []
    for c in rows[:limit]:
        by_share = sorted(c.contributions, key=lambda f: c.contributions[f])
        apart = by_share[-1]
        items.append({"player_id": c.player_id, "overall_rank": c.rank, "close": c.rank <= others * CLOSE_SHARE,
                      "alike_on": [model.labels.get(f, f) for f in by_share[:ALIKE]],
                      "differs_on": model.labels.get(apart, apart),
                      "differs_higher": bool(model.players.at[c.player_id, apart] > model.players.at[star, apart])})
    return {"items": items, "others": others, "young": len(rows), "unknown_age": unknown}
