"""Player directory: search, position and club filters, pagination (API_DESIGN 5.3).

Rules applied (API_DESIGN 4.6, A-4, FR-29, FR-69):
- name search is partial, case- and accent-insensitive, over display, first and last name;
- only active players are listed, unless include_inactive; with a search term inactive players are always
  included (marked by lifecycle_status), so their records stay searchable;
- low minutes never remove a player from the directory;
- order: display name by default, or any column or statistic; ties by name, then player ID (reproducible,
  AC-118); players without the value always come last;
- a filter never treats a missing value as zero: those players are left out and counted.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from backend.api import metrics
from backend.similarity.read_model import ReadModel

PLAIN_SORTS = ("name", "age", "minutes", "price", "selected_by")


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
    sort: str = "name"
    order: str | None = None                        # default: names A to Z, everything else highest first
    basis: str = "total"
    min_minutes: int | None = None
    age_min: int | None = None
    age_max: int | None = None
    price_max: float | None = None
    stat_min: tuple[tuple[str, float], ...] = ()    # (metric_id, lowest value on `basis`)


@dataclass(frozen=True)
class Page:
    rows: pd.DataFrame
    total: int
    empty_reason: dict | None
    excluded_missing: int = 0


def ages(birth_dates: pd.Series, as_of: date) -> pd.Series:
    """Whole years on the dataset's date, so a dataset always gives the same ages; NaN if unknown."""
    def age(b):
        if not isinstance(b, str) or not b:
            return np.nan
        y, m, d = (int(x) for x in b[:10].split("-"))
        return as_of.year - y - ((as_of.month, as_of.day) < (m, d))
    return birth_dates.map(age).astype(float)


def parse_minimum(text: str, known: dict) -> tuple[str, float]:
    code, sep, raw = text.partition(":")
    if code not in known:
        raise ValueError(f"Unknown metric_id: {code}")
    try:
        value = float(raw)
    except ValueError:
        value = float("nan")
    if not sep or not np.isfinite(value):
        raise ValueError(f"Expected metric_id:number, got {text}")
    return code, value


def column(model: ReadModel, name: str, basis: str, as_of: date) -> pd.Series:
    if name == "age":
        return ages(model.players["birth_date"], as_of)
    if name in ("price", "selected_by"):
        return model.market[name]
    if name == "minutes":
        return model.players["minutes"].astype(float)
    return metrics.values(model, name, basis)


def search(model: ReadModel, query: Query, as_of: date) -> Page:
    p = model.players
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
    # Range filters: a missing value fails the filter, but is counted apart from a real miss.
    fails, missing = pd.Series(False, index=p.index), pd.Series(False, index=p.index)
    for name, basis, low, high in (("minutes", "total", query.min_minutes, None), ("age", "total", query.age_min, query.age_max),
                                   ("price", "total", None, query.price_max),
                                   *((code, query.basis, v, None) for code, v in query.stat_min)):
        if low is None and high is None:
            continue
        v = column(model, name, basis, as_of).reindex(p.index)
        missing |= v.isna()
        fails |= (v < low if low is not None else False) | (v > high if high is not None else False)
    excluded_missing = int((keep & missing & ~fails).sum())
    hits = p[keep & ~missing & ~fails]
    order = pd.DataFrame({"name": hits["name"].map(fold), "id": hits.index}, index=hits.index)
    ascending = query.order == "asc" if query.order else query.sort == "name"
    if query.sort == "name":
        ranked = order.sort_values(["name", "id"], ascending=[ascending, True], kind="stable")
    else:
        order["value"] = column(model, query.sort, query.basis, as_of).reindex(hits.index)
        ranked = order.sort_values(["value", "name", "id"], ascending=[ascending, True, True], na_position="last",
                                   kind="stable")
    hits = hits.loc[ranked.index]
    total = len(hits)
    page = hits.iloc[query.offset:query.offset + query.limit]
    empty = None
    if page.empty:
        empty = ({"code": "no_players_match", "message": "No players match the search and filters."} if total == 0
                 else {"code": "offset_beyond_results",
                       "message": f"There are {total} matching players; the offset is past the end."})
    return Page(page, total, empty, excluded_missing)
