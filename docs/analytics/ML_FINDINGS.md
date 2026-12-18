# PL-Dashboard
## ML findings: similarity, forecasting and percentiles

A ten-minute summary for a technical reader new to the project. It is written as of gameweek 15 of the 2026/27 season (2026-12-19).

Every figure is an aggregate. The project is private: no player names, IDs or individual values appear here or in any committed file. Details and full tables are in the linked documents.

---

# Summary

- **Evaluation without labels.** No ground truth for "similar players" exists. So each method must find a player again from a second, separate look at his numbers, on two exams:
  - odd versus even gameweeks this season;
  - last season against this season.

  Results are scored by MRR with player-bootstrap confidence intervals. Any learned part is fitted on other players only. A method must beat V1 on both exams to replace it.
- **V1 holds up.** None of the 13 alternative methods passes that rule (cosine, PCA, shrinkage, Mahalanobis, a hybrid, more statistics). The best, cosine plus shrinkage, is +0.02 to +0.03 MRR, and its interval includes zero. With 15 gameweeks of data, the data is the limit, so the search resumes at gameweek 20.
- **"Better" features were team identity.** Adding all statistics helped only within a season. The gain came from FPL scoring composites and team outcomes (clean sheets, goals conceded), which every player at a club shares. It disappeared when they were removed, and never carried over to the next season.
- **Forecasts that beat the baselines.** A quantile gradient-boosting model beats the better of two simple baselines, with confidence intervals, on 3-gameweek minutes (−1.8 MAE, about 5%), xG per 90 and xA per 90.
  - Its "wins" on goals and assists are an artefact of mostly-zero targets.
  - Conformal calibration brings the 80% ranges into line: xA's from 59% to 83% coverage, CBI's from 62% to 81%.
- **A calibrated "chance he plays".** A two-part minutes model lost to the direct quantile model, because absences come in runs. But its probability that a player plays in each gameweek is well calibrated: an 85% forecast meant 86% played, and the average gap is 1.8 points. It is kept as its own forecast.
- **No ratings anywhere.** The outputs are similarity, per-statistic position percentiles (never combined) and forecasts with uncertainty.

# 1. The problem and the data

**What the dashboard does.** It is a private scouting tool for Premier League players. Its live feature is **"similar players"**: for a player, the 10 players (5 for goalkeepers and forwards) whose per-90 statistical profile is closest within the same position.

**The data.**
- The source is the official Fantasy Premier League (FPL) API: per-match statistics for every player, archived daily.
- This season, to gameweek 15, it covers:
  - **683 players**, **150 fixtures** and **9,950 player-gameweek rows**;
  - **26 statistics per match:** goals, assists, xG, xA, tackles, recoveries, CBI (clearances, blocks and interceptions), saves, cards, FPL's own scoring composites and others.
- FPL's season totals for **2025/26** provide a second season for testing.
- [data/ML_DATA.md](../data/ML_DATA.md) covers the data layer, validation and capture.

**The live model, V1 (`experimental-b0-v1`).**
- **Features:** 7 per-90 statistics (5 for goalkeepers).
- **Method:** z-scored within the position, Euclidean distance, equal weights.
- **Pool:** players with **900+ minutes**, which is **153** players today.
- V1 is frozen. Everything below is experimental work in `ml/`, compared against it.

**The principle: no ratings.** The project never produces quality scores, tiers, rankings or "best player" lists. It produces only:
- similarity;
- position percentiles of single statistics;
- forecasts with uncertainty.

Several choices below follow from this rule.

# 2. How we evaluate similarity

There is no labelled "these two players are similar" data. So we test something that must hold if a description is good: **hide who a player is, and see whether the method can find him again from a second, separate look at his numbers.**

**The two exams:**
- **Halves (within the season):**
  - Build each player's profile from odd gameweeks and from even gameweeks.
  - For each odd-half profile, rank all even-half profiles in his position. The best result is ranking his own first.
  - This rewards week-to-week stability, but it shares club, team-mates and role between the halves.
- **Cross-season:**
  - Build a profile from his 2025/26 season, and search for it among this season's profiles.
  - This rewards a description that survives a summer, often with a new role or club. It catches what the halves exam flatters.
  - Movers and stayers are also reported separately.

**Metric: MRR** (mean reciprocal rank, the average of 1/rank; 1.0 means always first).
- Each MRR is shown with a **95% bootstrap confidence interval over players** and beside its random expectation.
- Comparisons with V1 use the **paired difference** on the same players, with its own interval.

**The leakage rule.** Any method that learns something (PCA axes, shrinkage strength, a covariance, a blend weight) is fitted only on **other players**, using 5 folds by player. Tests check this with spies that record what each fit saw.

**The decision rule** (fixed before the experiments). A method replaces V1 only if:
- its MRR is higher on **both** exams;
- its interval lies wholly above V1's on at least one;
- it is not clearly worse (paired interval wholly below 0) on either.

Every method is judged at V1's 900 minutes and at a lower, automatic threshold: **405** minutes, 30% of the minutes available so far.

[ML_EVAL_BASELINES.md](ML_EVAL_BASELINES.md) sections 1 and 9–10 have the full description.

# 3. Similarity results

The table shows the paired MRR difference from V1 (95% CI), as halves / cross-season. **V1's own MRR:** 0.24 / 0.29 at 900 and 0.16 / 0.19 at 405. Random is 0.12 / 0.10 and 0.07 / 0.06.

| Method | At 900 minutes | At 405 minutes | Passes the rule? |
|---|---|---|---|
| V1 on all 25 statistics | +0.01 / −0.02 | **+0.04** / +0.00 | no |
| All statistics minus FPL composites and team stats | −0.01 / −0.01 | +0.00 / −0.01 | no |
| Cosine, all statistics | +0.04 / +0.01 | **+0.04** / +0.00 | no |
| PCA then Euclidean, all statistics | +0.02 / +0.00 | **+0.05** / +0.01 | no |
| Cosine, V1's 7 statistics | +0.01 / +0.01 | −0.00 / −0.00 | no |
| PCA, V1's 7 statistics | −0.02 / +0.00 | +0.01 / −0.01 | no |
| V1 + shrinkage (one strength) | +0.00 / +0.01 | +0.01 / +0.00 | no |
| V1 + shrinkage (per statistic) | +0.02 / +0.03 | +0.01 / +0.01 | no |
| **Cosine + shrinkage, V1's 7 statistics** | +0.02 / +0.03 | +0.02 / +0.02 | no (closest) |
| PCA + shrinkage, V1's 7 statistics | +0.02 / +0.02 | −0.00 / −0.02 | no |
| Mahalanobis, V1's 7 statistics | −0.01 / **−0.06** | **−0.01** / **−0.02** | no, worse |
| Mahalanobis + shrinkage | +0.00 / −0.02 | −0.01 / −0.00 | no |
| Euclidean + cosine hybrid (tuned blend) | +0.00 / −0.00 | −0.00 / −0.00 | no |

**Bold** marks a difference whose interval excludes zero. 137 / 102 players are tested at 900, and 266 / 188 at 405.

**Key findings:**
1. **Extra statistics looked better only because of team-identity statistics.** Adding all 25 statistics helped on the halves exam at 405 (+0.04) but not across seasons.
   - Removing FPL's composites (BPS, bonus, ICT and its parts) and team outcomes (clean sheets, goals conceded) erased the gain.
   - These statistics are shared by everyone at a club for a season. They make a player easy to find again within a season without describing his own game, and they don't carry over to the next season.
2. **Cosine's and PCA's edge came from those features, not the method.** Re-tested fairly on V1's 7 statistics, both fall back to V1's level: cosine goes from +0.04 to −0.00 at 405.
3. **Shrinkage bunched low-minute players.**
   - Empirical-Bayes shrinkage pulls a noisy per-90 rate toward the position average, in proportion to how few minutes it rests on. It gave small, unclear gains.
   - It did **not** help most at the lower threshold, as expected. There, half-season profiles rest on about 200 minutes, so most get pulled hard and bunch near the average, where they're harder to tell apart.
   - The tuned strength also varied from fold to fold: there is little signal to tune on.
4. **Mahalanobis overfit small pools.** Its covariance is estimated from 13–105 players per position. Whitening gives near-empty, noisy directions the same weight as real ones. It was clearly worse across seasons (−0.06).
5. **V1 holds up.** Ten variants, two exams, two thresholds: none passes the rule. All of those on V1's 7 statistics sit within about ±0.03 of V1, except Mahalanobis. The intervals are ±0.03 to ±0.06 wide, so on 15 gameweeks **the data, not the method, is the limit.**

**Decision:**
- The method search is **paused until the gameweek 20 re-run**. **Cosine + shrinkage** is the leading candidate: +0.02 to +0.03 on both exams at both thresholds, with lower bounds just below zero.
- V1 keeps 900 minutes as its default. An opt-in "include players with fewer minutes" toggle is proposed, not built: [engineering/PROPOSAL_FEWER_MINUTES_TOGGLE.md](../engineering/PROPOSAL_FEWER_MINUTES_TOGGLE.md).

[ML_EVAL_BASELINES.md](ML_EVAL_BASELINES.md) sections 10–15 have the full tables, movers and stayers, and tests. The plan is in [ML_ROADMAP.md](../ML_ROADMAP.md).

# 4. Forecasting results

**The task.** At gameweek N, forecast the next 3 gameweeks:
- **minutes** (the main target);
- **per-90 xG, xA, CBI, recoveries, tackles and saves**, scored when he plays 180+ minutes.

Every forecast is a point plus an **80% range** (the 10th to 90th percentiles).

**The evaluation is time-based.**
- **Origins:** forecasts are made at N = 8 to 12, the last whose window has finished.
- **No future data:** each model is trained only on windows that had **finished by N**. A test sets every gameweek after N to absurd values and checks that nothing at N changes.
- **The bar:** a model counts as better only if its MAE beats the **better of two baselines** (the last 5 gameweeks; season to date) with a paired confidence interval wholly below zero, bootstrapped over players.

**The model** is gradient boosting with a quantile loss (scikit-learn `HistGradientBoostingRegressor`), one model per percentile.
- **Features:** minutes and starts (recent and season), per-90 rates, position, and the club's fixtures in the window.
- **Library:** LightGBM was approved first, but it needs a system OpenMP library on macOS, so scikit-learn's equivalent was used.

| Target | MAE, better baseline | MAE, model | Difference (95% CI) | Better? |
|---|---|---|---|---|
| **Minutes (3 gameweeks)** | 35.67 | 33.84 | −1.83 (−3.11 to −0.49) | **yes** |
| **xG per 90** | 0.11 | 0.09 | −0.01 (−0.02 to −0.01) | **yes** |
| **xA per 90** | 0.06 | 0.05 | −0.01 (−0.01 to −0.00) | **yes** |
| CBI per 90 | 1.26 | 1.24 | −0.02 (−0.10 to +0.06) | no |
| Recoveries per 90 | 1.32 | 1.26 | −0.06 (−0.15 to +0.01) | no |
| Tackles per 90 | 0.69 | 0.67 | −0.02 (−0.06 to +0.03) | no |
| Saves per 90 | 0.98 | 1.08 | +0.11 (−0.05 to +0.29) | no (100 pairs) |
| Goals / assists per 90 | 0.17 / 0.17 | 0.12 / 0.12 | −0.04 / −0.05 | "yes", but fake |

**Reading the results:**
- **Minutes gain about 5%.** Most of the remaining error is rotation and benching that nothing in the data foresees.
- **The season average is hard to beat for stable defensive output** (CBI, recoveries, tackles).
- **Saves have too few goalkeepers** to learn from.
- **Why the goals and assists "wins" are fake.** In a 3-gameweek window most players score 0. The error-minimising forecast of a mostly-zero target is 0, so the model forecasts about 0 for nearly everyone. That lowers MAE while saying nothing; for assists the model is a constant. That's why xG and xA, not goals and assists, are the headline targets.
- **What the model leans on** (permutation importance):
  - **minutes:** recent minutes (50%) and season minutes;
  - **per-90 targets:** position first, then the statistic's own recent and season rates;
  - **FPL fixture difficulty** added nothing (the MAE was the same without it).

**Calibrating the ranges.** The raw quantile ranges were miscalibrated. **Conformal calibration** fixes this: one margin per target, taken from earlier finished windows only, widens or narrows every range.

| Target | Coverage before | After (target 80%) |
|---|---|---|
| xA per 90 | 59% | 83% |
| CBI per 90 | 62% | 81% |
| Recoveries per 90 | 64% | 78% |
| xG / tackles per 90 | 80% / 83% | 83% / 83% |
| Minutes | 91% | 91% |

Minutes can't come down, because 45% of windows are players who play 0 and whose range already starts at 0, so they are always "covered". Among the rest, coverage is 85%. Separate margins for regular starters were tried and made no improvement.

**The two-part minutes model, and why it failed.**
- **Part 1** gives the probability that he plays in each gameweek. **Part 2** gives his minutes if he plays, trained on appearances only.
- **Combined by expectation:** MAE **37.80**, clearly worse than the baseline (+2.13) and than the quantile model (+3.96).
  - MAE rewards a median. The mean of an often-zero total sits between the zeros and the full matches, far from both.
- **Combined by simulation, taking the median:** **35.85**, which ties the baseline and is still clearly worse than the quantile model (+2.01).
  - The simulation treats the three gameweeks as independent, but absences come in runs (injuries, suspensions, a lost place).
  - The quantile model predicts the 3-gameweek median directly and avoids this.

**But the "plays" probability is well calibrated.**
- When it says 85%, those players played 86% of the time; at 25%, 28%. The average gap is **1.8 points**.
- Its **Brier score is 0.107**, against 0.116 for "share of his last 5 gameweeks played". It beats that reference at 1, 2 and 3 gameweeks ahead.

**Decisions:**
- the quantile model for minutes;
- one calibration margin per target;
- part 1 kept as its own forecast, **"chance he plays in gameweek N+k"**.

[ML_FORECAST_BASELINES.md](ML_FORECAST_BASELINES.md) sections 4 and 7–9 have the details.

# 5. Position percentiles

**How they're computed.** For one statistic and one position, the pool is the players with at least V1's threshold (900 minutes): 20 GKP, 65 DEF, 55 MID and 13 FWD. A player's percentile is:

> 100 × (players below him + ½ × players tied with him) / pool size

This "mid-rank" percentile shares one number among tied players.

**Statistics used:**
- player-level per-90 rates only;
- not FPL's scoring composites, team outcomes, or sums of other statistics;
- not statistics that fewer than half the pool record, such as red cards.

**Why they can never become a rating:**
- **Never combined.** Each number comes from one statistic alone. No code averages or adds percentiles, and the tests check that:
  - changing one statistic changes no other statistic's percentiles;
  - no function in the module is named like a mean, score or rating.
- **No rating as input.** FPL composites like BPS and ICT are excluded, because a percentile of a rating is a rating.
- **Labels say where a player sits, in counts:**
  > 2.50 tackles per 90: more than 40 of the 54 other midfielders with 900+ minutes (percentile 74 in this group).

  These example values are made up. The labels never use "top", "best", "elite", "good" or "rank", which the tests check.
- **Display rules for later:** no red-to-green scale, and no radar charts, whose area is itself a combination.

[ML_PERCENTILES.md](ML_PERCENTILES.md) has the full rules. Percentiles are not in the UI.

# 6. Limits and what's next

**Limits:**
- **Data size.**
  - 15 gameweeks and 153 players at 900 minutes (13 forwards, 20 goalkeepers).
  - Confidence intervals of ±0.03 to ±0.06 MRR hide any real difference between similarity methods of that size.
  - Forecasting has only 5 test origins.
- **FPL's statistics.** FPL records no passing, carries, pressures, positions on the pitch or event locations. Similarity can only see what FPL counts. Some of its statistics are team-shared or FPL's own composites, which section 3 showed to be misleading.
- **One season of matches.** Last season exists only as season totals, so there are no match-level histories to learn from.

**What's next:**
- **Availability data from gameweek 24.**
  - Every daily snapshot holds each player's status and chance of playing. The archive began on 16 December, so only gameweek 16 has a snapshot before its deadline.
  - Once about 8 gameweeks have one, around gameweek 24, availability goes into the "plays" model. The frame is built and tested (`ml/data/availability.py`).
- **Re-runs at gameweeks 20, 25 and 38** of both similarity exams and the forecasting backtest, with the same code and rules. Cosine + shrinkage gets its decisive test at gameweek 20.
- **Deep-learning player embeddings (Stage 5) come later.** They need more matches than one partial season provides, and must still beat V1 on both exams.

# 7. Reproduce it

Run from the repository root with `uv` (Python dependencies, including the `ml` group, install on first run).

**Data:**
- `uv run python -m ml.data`: counts and validation checks.

**Similarity:**
- `uv run python -m ml.eval`: baseline harness, halves exam.
- `uv run python -m ml.eval.thresholds --fixed 900`: halves exam at fixed and automatic thresholds.
- `uv run python -m ml.eval.crossseason --this-minutes 405 900`: cross-season exam.
- `uv run python -m ml.eval.combined`: combined table and verdicts.
- `uv run python -m ml.experiments.stage3`: shrinkage, the fair re-test, Mahalanobis and the hybrid.

**Forecasting:**
- `uv run python -m ml.forecast`: baselines (section 4 tables).
- `uv run python -m ml.forecast.learned`: quantile booster against the baselines (about 2.5 minutes).
- `uv run python -m ml.forecast.followups`: calibration and the two-part model (about 45 seconds).

**Percentiles:**
- `uv run python -m ml.profiles`: pools and statistics (aggregates only).

**Tests:**
- `uv run pytest tests/ml_data tests/ml_eval tests/ml_forecast tests/ml_profiles -q`: ML tests, synthetic data only.
- `uv run pytest -q`: the full suite.

The results are written to `ml/eval/results/`, which is git-ignored. They need the local database and archive, which are private and never committed.
