"""Filter options for the client (API_DESIGN 5.2, V1 subset).

Only what the directory filters need: the clubs in the current season and the four position groups.
Clubs come from the read model (the same dataset as every other response) and carry only the internal
club_id, name and short name; no provider codes or other provider fields.
"""

from __future__ import annotations

from backend.api import metrics as metric_view
from backend.api.directory import fold
from backend.similarity.read_model import ReadModel

POSITIONS = [
    {"code": "GKP", "label": "Goalkeeper"},
    {"code": "DEF", "label": "Defender"},
    {"code": "MID", "label": "Midfielder"},
    {"code": "FWD", "label": "Forward"},
]


def metrics(model: ReadModel) -> list[dict]:
    return metric_view.options(model)


def clubs(model: ReadModel) -> list[dict]:
    """Clubs with at least one player this season, by name."""
    rows = model.players[["club_id", "club_name", "club"]].drop_duplicates("club_id")
    out = [{"club_id": str(int(r.club_id)), "name": r.club_name, "short_name": r.club} for r in rows.itertuples()]
    return sorted(out, key=lambda c: (fold(c["name"]), int(c["club_id"])))
