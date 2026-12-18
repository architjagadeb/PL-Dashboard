"""Player directory: search, position and club filters, pagination (API_DESIGN 5.3).

Rules applied (API_DESIGN 4.6, A-4, FR-29, FR-69):
- name search is partial, case- and accent-insensitive, over display, first and last name;
- only active players are listed, unless include_inactive; with a search term inactive players are always
  included (marked by lifecycle_status), so their records stay searchable;
- low minutes never remove a player from the directory;
- order: display name, then player ID (reproducible, AC-118).
Not yet: statistic filters, age and minutes filters and metric sorting (they need the C5 metric catalogue
and are outside this step).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd


def fold(text) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c)).casefold().strip()


@dataclass(frozen=True)
class Query:
    q: str | None = None
    club: tuple[int, ...] = ()
    position: tuple[str, ...] = ()
    include_inactive: bool = False
    limit: int = 50
    offset: int = 0


@dataclass(frozen=True)
class Page:
    rows: pd.DataFrame
    total: int
    empty_reason: dict | None


def ages(birth_dates: pd.Series, as_of: date) -> pd.Series:
    """Whole years on the dataset's date, so a dataset always gives the same ages; NaN if unknown."""
    def age(b):
        if not isinstance(b, str) or not b:
            return np.nan
        y, m, d = (int(x) for x in b[:10].split("-"))
        return as_of.year - y - ((as_of.month, as_of.day) < (m, d))
    return birth_dates.map(age).astype(float)


def search(players: pd.DataFrame, query: Query) -> Page:
    p = players
    keep = pd.Series(True, index=p.index)
    term = fold(query.q) if query.q else ""
    if term:
        text = (p["name"].map(fold) + "\n" + p["first_name"].fillna("").map(fold) + " "
                + p["last_name"].fillna("").map(fold))
        keep &= text.str.contains(term, regex=False)
    if not (query.include_inactive or term):
        keep &= p["lifecycle_status"] == "active"
    if query.club:
        keep &= p["club_id"].isin(query.club)
    if query.position:
        keep &= p["position"].isin(query.position)
    hits = p[keep]
    order = pd.DataFrame({"name": hits["name"].map(fold), "id": hits.index}, index=hits.index)
    hits = hits.loc[order.sort_values(["name", "id"], kind="stable").index]
    total = len(hits)
    page = hits.iloc[query.offset:query.offset + query.limit]
    empty = None
    if page.empty:
        empty = ({"code": "no_players_match", "message": "No players match the search and filters."} if total == 0
                 else {"code": "offset_beyond_results",
                       "message": f"There are {total} matching players; the offset is past the end."})
    return Page(page, total, empty)
