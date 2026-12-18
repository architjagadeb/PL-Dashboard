"""Find similar players: resolve a player, build the position pool, rank, explain, report confidence.

Missing data (never imputed as zero): within the pool, a feature missing for every player is dropped,
and a player missing any remaining feature is excluded and listed. This is the Phase 5.3 policy
(analysis.similarity.pools), applied to the features actually used. A reference player who cannot be
compared gets an "excluded" result with the reason (FR-30), never a guessed list.

Two separate labels (never merged):
- configuration status: the settings are EXPERIMENTAL (settings.STATUS), whatever the result;
- result confidence: "normal" or "low" for a ranked list, with every reason listed (_confidence).
"""

from __future__ import annotations

import unicodedata
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from analysis.similarity import engine
from backend.similarity.explain import explain
from backend.similarity.read_model import ReadModel
from backend.similarity.settings import SimilaritySettings

RANKED, EXCLUDED = "ranked", "excluded"   # outcome
NORMAL, LOW = "normal", "low"             # confidence of a ranked list


class PlayerNotFound(LookupError):
    pass


class SettingsError(ValueError):
    pass


class AmbiguousPlayer(LookupError):
    def __init__(self, query: str, options: pd.DataFrame):
        super().__init__(f"{len(options)} players match {query!r}")
        self.options = options


@dataclass
class Candidate:
    rank: int
    player_id: int
    name: str
    club: str
    minutes: int
    left_league: bool
    below_validated_minutes: bool
    distance: float
    matches_on: list[str]
    differs_on: list[str]
    contributions: dict[str, float]   # feature -> share of squared distance (sums to 1)


@dataclass
class Result:
    player: dict
    configuration_status: str          # about the settings: EXPERIMENTAL
    outcome: str                       # ranked | excluded
    confidence: str | None             # normal | low for a ranked list; None when excluded
    reasons: list[str]                 # why confidence is low, or why the player was excluded
    settings: dict
    dataset: dict
    pool: dict = field(default_factory=dict)
    candidates: list[Candidate] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def _fold(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(ch)).casefold().strip()


def find_player(model: ReadModel, query: str | int) -> int:
    """Player ID, or a name: an exact display or full name first, then a partial match."""
    players = model.players
    if isinstance(query, int) or str(query).strip().isdigit():
        pid = int(query)
        if pid not in players.index:
            raise PlayerNotFound(f"no player with ID {pid} this season")
        return pid
    q = _fold(query)
    display = players["name"].map(_fold)
    full = (players["first_name"].fillna("") + " " + players["last_name"].fillna("")).map(_fold)
    for hits in (players.index[(display == q) | (full == q)],
                 players.index[display.str.contains(q, regex=False) | full.str.contains(q, regex=False)]):
        if len(hits) == 1:
            return int(hits[0])
        if len(hits) > 1:
            raise AmbiguousPlayer(query, players.loc[hits, ["name", "club", "position", "minutes"]])
    raise PlayerNotFound(f"no player matches {query!r}")


def _describe(model: ReadModel, pid: int) -> dict:
    p = model.players.loc[pid]
    return {"player_id": int(pid), "name": p["name"], "club": p["club"], "position": p["position"],
            "minutes": int(p["minutes"]), "left_league": p["lifecycle_status"] != "active"}


def similar_players(model: ReadModel, query: str | int, settings: SimilaritySettings = SimilaritySettings(),
                    k: int | None = None) -> Result:
    if settings.metric != "euclidean":  # explanations and distances below assume squared-distance terms
        raise SettingsError("only the Euclidean metric is supported by the product service")
    if settings.min_minutes < settings.floor_min_minutes:
        raise SettingsError(f"the minimum minutes cannot be below {settings.floor_min_minutes} "
                            f"(got {settings.min_minutes})")
    pid = find_player(model, query)
    player = _describe(model, pid)
    position = player["position"]
    result = Result(player, settings.status, RANKED, None, [], settings.as_dict(), dict(model.dataset))
    if position not in settings.features:
        return _abstain(result, f"no comparison group is configured for position {position}")

    features = list(settings.features[position])
    p = model.players
    in_position = p[p["position"] == position]
    if not settings.include_inactive:
        in_position = in_position[in_position["lifecycle_status"] == "active"]
    pool = in_position[in_position["minutes"] >= settings.min_minutes]
    result.pool = {"position": position, "min_minutes": settings.min_minutes, "eligible": int(len(pool)),
                   "below_min_minutes": int(len(in_position) - len(pool))}

    if player["minutes"] < settings.min_minutes:
        reason = (f"{player['name']} has played {player['minutes']} minutes, below the {settings.min_minutes}-minute "
                  "threshold in use")
        if player["minutes"] >= settings.floor_min_minutes:
            reason += (f"; a lower threshold (down to {settings.floor_min_minutes}) gives a low-confidence list")
        else:
            reason += f"; players under {settings.floor_min_minutes} minutes are not compared"
        return _abstain(result, reason)

    # Missing-data policy: drop features missing for the whole pool, exclude players missing any other.
    dropped = [f for f in features if pool[f].isna().all()]
    used = [f for f in features if f not in dropped]
    missing = pool[used].isna()
    excluded = pool.index[missing.any(axis=1)]
    result.pool["excluded_missing_data"] = [
        {"player_id": int(i), "name": pool.at[i, "name"],
         "missing": [model.labels.get(f, f) for f in used if missing.at[i, f]]} for i in excluded]
    if pid in excluded:
        miss = ", ".join(result.pool["excluded_missing_data"][list(excluded).index(pid)]["missing"])
        return _abstain(result, f"{player['name']} has missing data for: {miss}")
    pool = pool.drop(index=excluded)

    frame, undefined = engine.normalise(pool, used, settings.normalisation)  # no-variance features dropped
    used = list(frame.columns)
    result.pool.update({"eligible": int(len(pool)), "features": [model.labels.get(f, f) for f in used],
                        "features_dropped": [model.labels.get(f, f) for f in dropped + undefined]})
    if len(pool) < 2 or not used:
        return _abstain(result, "there are too few comparable players or features in this position")

    ids = pool.index.to_numpy()
    q = int(np.flatnonzero(ids == pid)[0])
    k = min(k or settings.top_k[position], len(ids) - 1)
    x = frame.to_numpy(float)
    w = engine.weights(used, settings.weighting)
    ranked = engine.neighbours(x, w, settings.metric, k)[q]
    result.pool["list_covers"] = f"{k} of {len(ids) - 1} other eligible players"

    configured = len(features)
    for rank, j in enumerate(ranked, start=1):
        terms = engine.contribution_terms(x[q], x[j], w, settings.metric)
        cid = int(ids[j])
        c = p.loc[cid]
        matches_on, differs_on, shares = explain(terms, used, x[q], x[j], pool.loc[pid, used], pool.loc[cid, used],
                                                 model.labels)
        result.candidates.append(Candidate(rank, cid, c["name"], c["club"], int(c["minutes"]),
                                           c["lifecycle_status"] != "active",
                                           int(c["minutes"]) < settings.validated_min_minutes, float(np.sqrt(terms.sum())),
                                           matches_on, differs_on, shares))

    result.reasons = _confidence(result, settings, k, len(ids) - 1, len(used), configured)
    result.confidence = LOW if result.reasons else NORMAL
    return result


def _confidence(result: Result, settings: SimilaritySettings, k: int, others: int, used: int,
                configured: int) -> list[str]:
    """Every reason a ranked list is low confidence. None of them changes the ranking."""
    reasons, validated, player = [], settings.validated_min_minutes, result.player
    if settings.min_minutes < validated:
        reasons.append(f"minimum minutes set to {settings.min_minutes}: only {validated}+ was validated "
                       "(Phase 5.4 review)")
    if player["minutes"] < validated:
        reasons.append(f"{player['name']} has {player['minutes']} minutes, under the validated {validated}: "
                       "the per-90 profile is less reliable")
    short = sum(c.below_validated_minutes for c in result.candidates)
    if short:
        reasons.append(f"{short} of {len(result.candidates)} candidates have under {validated} minutes")
    if player["position"] in settings.low_confidence_positions:
        reasons.append(f"{player['position']} similarity is unproven: no configuration beat both the ICT and "
                       "random baselines after adjustment (Phase 5.3)")
    if k / others > settings.small_pool_share:
        reasons.append(f"small pool: the list covers {k} of only {others} eligible players")
    if used < configured:
        reasons.append(f"compared on {used} of {configured} configured features (the rest are missing or constant)")
    return reasons


def _abstain(result: Result, reason: str) -> Result:
    result.outcome = EXCLUDED
    result.reasons.append(reason)
    return result
