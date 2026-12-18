"""Similar Player Search response (API_DESIGN 5.7), built from the frozen V1 similarity service.

The service (backend.similarity.service) is called unchanged with the default SimilaritySettings: same
features, weights, ranking and confidence rules, so results match the CLI and the 153 reviewed lists.
This module only translates its Result into the API contract.

Known differences from API_DESIGN 5.7, kept deliberately so the frozen rankings stay reproducible:
- players who have left the league can appear as candidates (frozen setting include_inactive=True, as in
  the Phase 5.4 review); they are marked inactive and a notice says so. Approved deviation from AC-127
  (API_DESIGN A-11, 2026-12-18).
- discovery filters (club, age, minutes, statistics) and the 450-minute option are deferred (API_DESIGN
  A-12); `pool.filters_applied` is empty.
"""

from __future__ import annotations

from backend.similarity.read_model import ReadModel
from backend.similarity.service import EXCLUDED, Result

RESEMBLANCE = {"code": "statistical_resemblance",
               "message": "Scores measure statistical resemblance in this season's per-90 output. They do not "
                          "mean the players are interchangeable, play the same role, or would succeed in the "
                          "same team."}
NO_ROLES = {"code": "no_role_information",
            "message": "The data has no positional or tactical role information, so a list can mix, for "
                       "example, full-backs with centre-backs or holding midfielders with wingers."}
SCORE = {"code": "score_is_distance",
         "message": "The score is a distance: lower means more similar. It is not a percentage or a probability."}


def abstention_code(result: Result) -> str:
    """Classify an excluded result from the stage the service stopped at (not from its wording)."""
    pool = result.pool
    if not pool:
        return "unsupported_position_group"
    if result.player["minutes"] < pool["min_minutes"]:
        return "insufficient_reference_minutes"
    if "features" not in pool:                       # stopped at the missing-data check, before scaling
        return "insufficient_features"
    return "no_eligible_candidates"


def notices(model: ReadModel, result: Result) -> list[dict]:
    out = [RESEMBLANCE, NO_ROLES]
    out.append({"code": "experimental_configuration",
                "message": "The similarity configuration is experimental and provisional: it has not been "
                           "formally approved."})
    if result.outcome == EXCLUDED:
        return out
    out.append(SCORE)
    pool = result.pool
    if pool.get("excluded_missing_data"):
        n = len(pool["excluded_missing_data"])
        out.append({"code": "candidates_missing_features",
                    "message": f"{n} eligible player{'s' if n != 1 else ''} could not be compared because of "
                               "missing statistics; missing values are never treated as zero."})
    if pool.get("features_dropped"):
        out.append({"code": "features_dropped",
                    "message": "Some configured statistics were not used (missing or constant for the whole "
                               "group): " + ", ".join(pool["features_dropped"]) + "."})
    gone = sum(c.left_league for c in result.candidates)
    if gone:
        out.append({"code": "inactive_candidates",
                    "message": f"{gone} of the listed players {'has' if gone == 1 else 'have'} left the league; "
                               "they are kept because the reviewed configuration includes them."})
    short = sum(c.below_validated_minutes for c in result.candidates)
    if short:
        out.append({"code": "candidates_below_validated_minutes",
                    "message": f"{short} listed player{'s' if short != 1 else ''} played fewer than "
                               "the validated minutes; their per-90 profiles are less reliable."})
    return out
