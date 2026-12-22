# Player types (Gaussian mixture), 2026-12-22

Stage 3 step 4 of ML_ROADMAP. The owner approved building it before the gameweek 20 re-run. Code: `ml/profiles/types.py`. Tests: `tests/ml_profiles/test_types.py`. Library: scikit-learn, already in the `ml` group.

# 1. Method

- **Pool:** one position, 450+ minutes (V1's floor), including players who have left the league.
- **Input:** V1's statistics for that position, per 90, as z-scores.
- **Model:** a Gaussian mixture with diagonal covariance and 0.05 added to every variance. BIC chooses between one, two and three groups.
- **Output:** lettered types, largest first, each player's membership of every type, and each type's mean statistics.

# 2. A position gets types only if it passes every check

A mixture always returns groups, so the build tests them each time and stores the reason when one fails.

| Check | Pass mark | Set |
|---|---|---|
| Players in the pool | 40 | After the exploration |
| BIC prefers two or more groups | | Before |
| Same types when refitted on random 80% samples (median adjusted Rand index, 20 refits) | 0.6 | Before |
| Same type from odd gameweeks as from even ones (adjusted Rand index) | 0.4 | After: the roadmap asks for the check, but gives no number |

# 3. Results on dataset 8 (gameweek 15)

| Position | Players | Refits | Odd against even | Types |
|---|---|---|---|---|
| GKP | 21 | | | None: too few players |
| DEF | 102 | 0.88 | **0.05** | None: they do not last |
| MID | 128 | 0.94 | 0.45 | Two |
| FWD | 25 | | | None: too few players |

- **Midfielders:** type A (68) has more xG, xA, goals and assists. Type B (60) has more clearances, blocks, interceptions and tackles.
- **Defenders are the warning.** Their groups survive refitting almost perfectly, yet a defender's type in odd gameweeks says nothing about his type in even ones. Refitting alone would have let them through.

# 4. Limits

- **The midfield result is modest.** 0.45 is only just over the mark, so a later build may drop it. The app then shows the reason instead.
- **Choices were explored.** Four versions (two covariance forms, with and without a square root) were tried at 450 and 900 minutes. The simplest was kept. Two midfield groups were stable in most of them, but some versions preferred one or three.
- **The split may be a slope, not two islands.** On the map the midfield types meet in the middle without a gap.
- **Memberships look surer than they are.** Most are above 80%, which reflects the model's assumptions as much as the players.
- **Not used for similarity.** Distance between memberships was not tested against V1, and V1 is unchanged.
- **Wording:** types are never named as roles, and never ranked.
