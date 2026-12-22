# PL-Dashboard
## ML Roadmap

**Version:** 0.1
**Status:** Draft, for the owner's review (Phase A of the ML work: audit and plan, no code changes)
**Related Documents:** analytics/SIMILARITY_MODEL.md (v0.2.1), analytics/MODEL_EVALUATION.md (v0.1), analytics/MODEL_DECISION.md, data/DATA_SOURCE_ANALYSIS.md, data/INGESTION_PIPELINE.md, engineering/API_DESIGN.md (A-11)
**Date:** 2026-12-18 (stages renumbered 2026-12-19: forecasting is Stage 4, deep-learning embeddings Stage 5, the agreed order, because forecasting needs less data)

---

**How to read this document.** Section 1 records what exists today: the frozen V1 similarity model and the data we store. Section 2 sets the rules every stage follows. Sections 3 to 8 are the six stages, each with its goal, inputs, method, evaluation and definition of done. Section 9 lists the decisions reserved for the owner.

Everything here is a plan. Nothing in it changes the V1 model, its reviewed lists, the existing API endpoints or the frontend.

---

# 1. Audit: what exists today

## 1.1 The frozen V1 similarity model (`experimental-b0-v1`)

| Part | What it does | Where |
|---|---|---|
| Data source | The local SQLite database, opened read-only. Season totals are summed from per-match rows (`player_match`) for the current season, then turned into per-90 rates. A statistic that is NULL in any match the player played makes his season value missing, never zero. | `backend/similarity/read_model.py` `load()`; `analysis/eda/frames.py` `season_totals()`, `per90()` |
| Features (feature set B0) | GKP: saves, clearances/blocks/interceptions (CBI), recoveries, tackles, expected assists (5). DEF, MID and FWD: goals, assists, CBI, recoveries, tackles, expected goals, expected assists (7). All per 90. | `backend/similarity/settings.py` `B0` |
| Comparison pool | Same position only, minutes ≥ 900 (the validated threshold; it can be lowered to 450, which marks results low confidence). Players who have left the league stay in the pool and are marked. | `backend/similarity/service.py` `similar_players()`; `settings.py` |
| Missing data | A feature missing for the whole pool is dropped. A player missing any remaining feature is excluded and listed. Nothing is imputed. | `service.py` `similar_players()` |
| Scaling | z-score within the position pool, with the population standard deviation (ddof = 0). A feature with no variance in the pool is dropped. | `analysis/features/normalisation.py` `transform()`, called by `analysis/similarity/engine.py` `normalise()` |
| Weights | Equal: every feature weight is 1. | `engine.py` `weights()` |
| Metric | Euclidean distance on the z-scores. The list is the K nearest, K = 10 for DEF and MID and 5 for GKP and FWD. Ties are broken by row order (player ID), so runs are deterministic. | `engine.py` `distances()`, `neighbours()` |
| Share of the distance | For each feature, w·(a − b)², divided by the sum. The shares add up exactly to the **squared** distance (not the distance). "Matches on" lists up to 2 features within 1 SD; a statistic where both players record zero is shown only as a last resort. "Differs on" lists up to 2 features beyond 0.5 SD, ranked by share. | `engine.py` `contribution_terms()`; `backend/similarity/explain.py` `explain()` |
| Confidence | Rule-based, not a probability. A list is **low** if any rule fires: the threshold is set below 900; the query player has under 900 minutes; any candidate has under 900; the position is GKP or FWD (no configuration beat both baselines after adjustment in Phase 5.3); the list covers more than a third of the pool; or fewer features were used than configured. Otherwise it is **normal**. No rule changes the ranking. | `service.py` `_confidence()` |
| Clustering or PCA | **None.** The only quantities estimated from data are each pool's means and standard deviations. There are no learned parameters. | (absence checked across `backend/` and `analysis/`) |

**The 153 reviewed lists.** One V1 list for each of the 153 players with 900+ minutes in dataset 3 (checked 2026-12-18: same 153 players, 120 lists of 10 and 33 of 5, all reproduced exactly by V1 today). The Phase 5.4 owner review is recorded in `docs/analytics/MODEL_EVALUATION.md` (aggregates only). Its lists, sheets and diagnostics are git-ignored under `data/analysis/similarity-review/dataset-3/` (BR-11). API_DESIGN A-11 keeps inactive players in the pool because removing them would change these lists. No stage below reads or rewrites them.

**What Phase 5.3 already measured** (`analysis/similarity/stability.py`, SIMILARITY_MODEL 3.1): odd versus even gameweek stability, as the Jaccard overlap of each player's top-K list across the two halves, with 270+ minutes per half. This is the evidence the Stage 2 harness builds on (section 4.1).

## 1.2 Data we already store

| What | Where | Size today (dataset 3) |
|---|---|---|
| Raw FPL responses: `bootstrap-static/`, `fixtures/`, `event/{gw}/live/`, and `element-summary/{id}/` for every player | `data/raw/fpl/<season>/…`, gzip, one timestamped file per capture, written in exclusive mode so a snapshot is never overwritten, plus a hash sidecar and a run manifest (git-ignored) | 2 complete captures (16 and 17 December), 683 player summaries each |
| **Per-gameweek match history per player** | `player_match`, one row per player per fixture, including 0-minute squad rows, keyed `(player_id, fixture_id)` | 9,950 rows, 683 players, 150 fixtures, gameweeks 1 to 15 |
| Per-match statistics stored | 26 football fields: minutes, starts, goals, assists, clean sheets, goals conceded, own goals, penalties saved and missed, cards, saves, bonus, BPS, influence, creativity, threat, ICT, CBI, recoveries, tackles, defensive contribution, xG, xA, xGI, xGC | |
| Not stored (FPL provides them per match) | `total_points`, `value`, `selected`, `transfers_in`, `transfers_out`, `transfers_balance`: fantasy-game fields, not football. Kickoff, opponent, home/away and the score are available through `fixture`. | |
| Earlier seasons | `player_past_season`: **season totals only**, 2006/07 to 2025/26. FPL publishes no per-match history for past seasons. | 2,117 rows |

The capture (`scripts/archive_fpl_raw.py`, S1) already paces requests at one per second, retries with exponential backoff, honours `Retry-After`, and verifies every file. The ingestion pipeline loads the run into `player_match` idempotently, keyed on `(player_id, fixture_id)`. The daily 06:00 launchd job runs both.

**Observed on 2026-12-18:** the 06:00 run could not resolve the FPL host (a DNS error just after the Mac woke). It aborted after three attempts, nothing was ingested, and the dataset from the 17 December capture stayed live. The safeguards worked. The next scheduled run will retry.

## 1.3 What this means for the plan

1. **Most of Stage 1 already exists.** Per-gameweek history is captured raw, kept with timestamps and loaded idempotently. Stage 1 should fill the gaps (section 3), not add a second client that calls the same API and duplicates `player_match`.
2. **The data are small.** 153 players have 900+ minutes (20 GKP, 65 DEF, 55 MID and 13 FWD), one V1 list each: confirmed 2026-12-18: the reviewed lists cover exactly these 153 players, and V1 still reproduces all 153. 229 qualify for split-half tests at 270+ minutes per half (20, 91, 97 and 21). There are 15 gameweeks. Each season adds about 38 gameweeks, and there is no per-match history for earlier seasons. This limits Stage 5 (deep learning) more than anything else, and the plan says so where it matters.
3. **Double gameweeks.** A player can play two fixtures in one gameweek. The natural key is player and fixture. A "player-gameweek" view must aggregate, and a uniqueness check on player and gameweek alone would fail legitimately.
4. **The only data dependencies today are NumPy and pandas.** scikit-learn, LightGBM, PyTorch and MLflow would each be new. Each is introduced only in the stage that needs it, with the reason, and only after the owner approves it (section 9).

---

# 2. Ground rules for every stage

- **Frozen:** the V1 similarity model (code, settings and configuration) and the 153 reviewed lists. V1 is only ever *read*, as a baseline, and the default `/similar` results never change. The API and the frontend are open (owner decision, 2026-12-22): new endpoints, optional parameters and response fields are fine.
- **New work in new modules**, each with its own tests: `ml/data/`, `ml/eval/`, `ml/experiments/`, `ml/models/`, and `backend/collect/` only if section 3's gaps need it.
- **Rankings by a named statistic only** (owner decision, 2026-12-22; replaces "no rankings"). Leaderboards, sorting, percentile colours and "leads on 6 of 9 statistics" are allowed. Statistics are never added up into an overall rating, score, tier or "best player": nothing in the data can validate one.
- **Real data stays out of git:** docs, screenshots, committed fixtures, model cards and MLflow artefacts hold no real FPL data. Tests use synthetic data. BR-11 itself was withdrawn on 2026-12-22 (REQUIREMENTS.md).
- **Git-ignored:** raw data, derived datasets, model files, the MLflow store (`mlruns/`) and experiment outputs. Nothing is committed until the owner approves.
- **Explained, tested, documented.** Every method is one we can state in a sentence, with its assumptions; every number has a test; every decision is recorded with its reason.
- **Fixed seeds** and versioned results files, so every number can be reproduced.
- **Work from an approved plan,** through to its end, and report then (2026-12-22; it was one phase at a time).

---

# 3. Stage 1: gameweek data (collector gaps)

**Goal.** Reliable, validated per-gameweek data for modelling, without a second copy of what S1 and the ingestion pipeline already do.

**Inputs.** The S1 raw archive and `player_match`, `fixture`, `gameweek` and `player_season`.

**Method (recommended: extend, do not duplicate).**
1. **ML data layer, `ml/data/`.** Builds read-only frames from the database: player × fixture rows, a player × gameweek view that sums double gameweeks and records blank gameweeks, and per-half or per-window per-90 aggregates. It reuses `season_totals()` and `per90()`, so the numbers match V1 exactly.
2. **Validation checks**, run on every build:
   - row counts per gameweek, compared with the squads;
   - minutes never negative and never above 90 plus stoppage time (a configured ceiling);
   - no duplicate `(player_id, fixture_id)` rows;
   - every player ID present in `player`, and every fixture in `fixture`;
   - each player's per-match sums equal his season totals in `bootstrap-static` (the check DATA_DICTIONARY already relies on).
3. **Avoid refetching unchanged data.** S1 refetches all 683 player summaries on every run. If Phase B confirms the gain, a small separate step can fetch only players whose data changed, using FPL's `modified` flag and the bootstrap `event_points` and `minutes`. It writes to the same archive layout, at the same one-request-per-second pace, and leaves S1 untouched.
4. **The alternative written in the brief:** a standalone collector with its own tables. Section 9, decision 1 sets out why it is not recommended.

**Evaluation.** Tests on synthetic API responses and synthetic databases:
- loading the same run twice adds no rows;
- a double gameweek gives two fixture rows and one gameweek row;
- each check fails on data built to break it.

**Done when** one command builds the ML dataset and prints a validation report (counts per gameweek, and each check passed or failed), the tests pass, the schema is documented, and a launchd or cron proposal is written for the owner (not installed).

---

# 4. Stage 2: evaluation harness with baselines

**Goal.** Score any similarity method on the same task, the same data and the same seed, so later models are compared fairly with V1.

**Inputs.** Stage 1 frames, plus a method interface: `fit(train_frame)` and `embed(frame) → vectors`, or a distance function.

## 4.1 Method

**Self-retrieval.**
- Split each qualified player's gameweeks into two halves, two ways: odd versus even gameweeks, and first versus second half of the season so far.
- Build every player's features from each half separately.
- Each player's half-A profile is the query, and all half-B profiles in the same position are the candidates. A good method ranks the same player first.
- Both directions (A → B and B → A) are scored and averaged.

This is stricter than the Phase 5.3 Jaccard test, which asks whether a player's *neighbours* stay the same. Self-retrieval asks whether the player is still *recognisably himself*.

**Qualification.** A player qualifies with minutes ≥ a per-half threshold in both halves. The default is 270, as in Phase 5.3, and the value is recorded in every results file. Scaling is fitted within each half's position pool, as V1 would do.

**Metrics,** per position group and overall:
- recall@1, recall@5 and recall@10;
- mean reciprocal rank (MRR);
- top-10 list overlap: the Jaccard overlap of a player's neighbours in half A and in half B, which is the Phase 5.3 measure, kept for continuity.

A **random baseline** is reported beside each one: recall@k = k / n for a pool of n.

**Baselines run through the harness:**
1. raw Euclidean on standardised per-90 statistics (all 26 rate fields);
2. cosine on the same;
3. PCA (NumPy SVD) to the components explaining 90% of variance, then Euclidean;
4. **V1 exactly as it is,** called through `analysis.similarity.engine` with `SimilaritySettings()`: B0 features, z-score, Euclidean, equal weights and the missing-data policy. Nothing is reimplemented.

**Learned methods (Stages 3 and 4)** must be trained on data the score does not use. Two ways:
- cross-validation over players: train on some players, evaluate on the rest;
- training only on gameweeks outside the evaluated halves.

The harness enforces this. Otherwise a model can memorise identities and score falsely well. Phase 5.3 found the same circularity with reliability weights.

## 4.2 Reporting

- Results go to `ml/eval/results/<run-id>.json`, git-ignored and versioned: the method, the settings, the seed, the threshold, the split, the dataset version and every metric.
- `report.md` holds one table per split, with plain-language notes on what each number means and where each method is weak.

## 4.3 Known limits

- Self-retrieval rewards consistency, not football similarity. A method could score highly on statistics that are stable but say little about a playing style.
- Team-level fields (goals conceded, clean sheets) are shared by team-mates. That helps a method find the *team*, not the player, and the report shows it.
- The pools are small for GKP (≈20) and FWD (≈21). Expect wide intervals, reported with bootstrap confidence intervals over players.

**Done when:**
- the harness scores all four baselines on both splits;
- a synthetic test with a known answer passes: players built from fixed per-player rates plus noise, so recall@1 is ≈ 1 at low noise and falls as noise rises;
- results are written with a fixed seed and a recorded threshold;
- the owner has seen the table.

---

# 5. Stage 3: classic ML upgrades

**Goal.** Improve similarity with methods we can explain, measured on the Stage 2 harness against V1.

**Inputs.** Stage 1 frames and the Stage 2 harness.

**Order (set by the owner, 2026-12-19).** Every step is judged by the decision rule below, on both exams, at 900 minutes and at the automatic 30% threshold, with movers and stayers reported.

1. **Shrinkage, and a fair re-test of cosine and PCA. Done 2026-12-19.**
   - **Shrinkage:** empirical-Bayes, minutes-based. A player's per-90 statistics are pulled towards his position's average before scaling, more strongly the fewer minutes he has. It comes in two forms: one shared strength, and one strength per statistic.
   - **Fair re-test:** cosine and PCA-then-Euclidean on V1's 7 statistics only, with and without shrinkage.
   - **Libraries:** NumPy only.
   - **Code and results:** `ml/experiments/shrinkage.py`, `ml/experiments/stage3.py`; analytics/ML_EVAL_BASELINES.md section 13.
2. **Mahalanobis distance, and the Euclidean plus cosine hybrid. Done 2026-12-19.**
   - **Mahalanobis:** distance that accounts for correlated statistics, such as xG and goals, using the covariance of training players only. Run with and without shrinkage. NumPy.
   - **Hybrid:** a blend of Euclidean (size) and cosine (shape) distances, with the blend tuned on training players only.
   - **Results:** neither passes. Mahalanobis is clearly worse; the hybrid ties V1, and its tuned weight is not stable. Code: `ml/experiments/step2.py`; results: analytics/ML_EVAL_BASELINES.md section 14.
3. **Learned statistic weights.**
   - **Training data:** an XGBoost classifier learns "same player or not" from per-statistic differences between two profiles, with pairs built and split by player.
   - **The weights:** its feature importances become per-statistic weights for V1's distance, so the weights stay readable.
   - **Library:** **XGBoost needs the owner's approval before it is installed.**
   - **Replaces:** the earlier plan of NumPy diagonal metric learning.
4. **Gaussian Mixture profiles and position percentiles.**
   - **Library:** **scikit-learn needs the owner's approval.**
   - **Profiles:** a Gaussian mixture per position on the scaled per-90 vectors. The number of components is chosen by BIC and checked for stability across seeds and halves (adjusted Rand index). Each player gets soft memberships, for example "60% profile 2, 40% profile 4". Profiles are described by their mean statistics and never named as a role grade.
   - **Uses of the profiles:** as a description, and as an extra similarity (the distance between membership vectors), judged by the decision rule.
   - **Position percentiles:** per statistic, within the position pool at the same threshold, for example "tackles per 90: 82nd percentile of DEF". They are never averaged, summed or combined into a score, because that would be a quality rating. Tests check them against a direct calculation.

**Method search paused (decided 2026-12-19).** No new similarity methods until the gameweek 20 re-run.
- **Why:** every method tried sits within about ±0.03 MRR of V1 on both exams, except Mahalanobis, which is worse. The confidence intervals are wider than any gain. With 15 gameweeks, the limit is the data, not the method.
- **What happens at gameweek 20:** the harness, the threshold experiment, the cross-season exam and Stage 3 steps 1 and 2 are re-run as they are. Nothing is re-tuned by hand.
- **Leading candidate for that re-run: cosine on V1's 7 statistics, with per-statistic shrinkage.** It is the best variant on both exams at both thresholds:
  - +0.02 / +0.02 at the automatic threshold, +0.02 / +0.03 at 900;
  - its paired lower bounds sit just below zero;
  - it is clearly better than V1 on stayers at the automatic threshold.

  It is still judged by the decision rule like everything else.
- **Steps 3 and 4** (learned weights with XGBoost; Gaussian Mixture profiles and percentiles) wait for the re-run and for library approval.
- **Position percentiles: built 2026-12-19** with NumPy only, ahead of the rest of step 4. Rules, statistics and labels are in analytics/ML_PERCENTILES.md. They are not in the UI (decision 4).
- **Gaussian Mixture profiles: built 2026-12-22**, ahead of the re-run, on the owner's approval. Only midfielders pass the stability checks. See analytics/ML_PLAYER_TYPES.md. Their use as an extra similarity is not tested.

**V1.1 decision (owner, 2026-12-19).**
- 900 minutes stays the default.
- Lists below 900 are to be offered only through an opt-in "Include players with fewer minutes" switch on the Similar tab, always low confidence, with their reasons.
- The switch is proposed, not built: docs/engineering/PROPOSAL_FEWER_MINUTES_TOGGLE.md. It needs separate approval.
- At gameweek 15 the 30% rule (405) is below the owner's 450-minute floor, so the switch would use 450 until gameweek 17.

**Proposal for V1.1, as evaluated (superseded by the decision above).** V1's method, unchanged, with the automatic 30% threshold (0.3 × 90 × gameweeks played) in place of 900 minutes. Lists for players under 900 minutes would be marked "low confidence".

Figures are from 2026-12-19, gameweek 15, where the automatic threshold is 405 minutes. They are aggregates from ML_EVAL_BASELINES.md sections 7 and 13.

| | 900 (V1 today) | Automatic 30% (405 now) |
|---|---|---|
| Players with a list | 153 (GKP 20, DEF 65, MID 55, FWD 13) | 289 (GKP 21, DEF 105, MID 137, FWD 26) |
| Halves MRR, V1 (random) | 0.24 (0.12) | 0.16 (0.07) |
| List stability, V1 (random) | 0.21 (0.14) | 0.11 (0.07) |
| Cross-season MRR, V1 (random) | 0.29 (0.10) | 0.19 (0.06) |

The table's stability is the Jaccard overlap of the product-length list between odd and even gameweeks.

Within the 405 pool, V1 on the halves exam (odd/even split; first/second gives the same):

| | Players | MRR | Top-10 overlap |
|---|---|---|---|
| 900+ minutes | 153 | 0.18 | 0.16 |
| 405–899 minutes | 113 | 0.12 | 0.11 |

**For:**
- Coverage almost doubles (+136 players). Midfielders go from 55 to 137 and forwards from 13 to 26: today most of them have no list at all.
- Quality relative to chance holds. V1 finds players about 2.1 to 2.3 times as well as random at every threshold, on both exams.
- The threshold grows with the season. By gameweek 38 it is 1,026 minutes, above today's 900.
- It is V1's method, so the 153 validated lists for 900+ players are not touched by any change of method.

**Against:**
- Lists for players under 900 minutes are less reliable: MRR 0.12 against 0.18, overlap 0.11 against 0.16. This is why they would be marked "low confidence".
- Absolute list stability halves (0.21 to 0.11), though the random expectation halves too (0.14 to 0.07).
- Adding players to the pool changes the z-scores, so 900+ players' lists would also change slightly. They would no longer be the 153 validated lists exactly, and would need re-checking.
- A moving threshold means a player can gain or lose a list from one week to the next.

**What it would need:**
- the owner's decision;
- a backend change to the similarity settings (minimum minutes, and the low-confidence reason);
- a check of the 153 validated lists against the new pool.

The frontend is frozen. Showing "low confidence" in the UI would be a UI change for the owner to approve, although the API already returns confidence reasons.

**Done when** each method has tests on synthetic data, a harness result against V1, a short write-up of what it does and where it is weak, and a decision record for the owner. Nothing replaces V1 in the product without the owner's decision.

**Added 2026-12-18 (owner request): threshold and cross-season evaluation.** Both are built: `ml/eval/thresholds.py` and `ml/eval/crossseason.py`. Results are in analytics/ML_EVAL_BASELINES.md sections 7 and 8.

4. **Threshold experiment.** Run the harness and the list-stability check at three product thresholds:
   - 450 season minutes;
   - 900 season minutes;
   - an automatic threshold of 30% of the minutes possible so far: 0.3 × 90 × final gameweeks (405 at gameweek 15).

   Each half must hold its share of the threshold. Report coverage (players in the pool) and quality (self-retrieval, and list stability at the product's list lengths). Compare every figure with its random expectation, because a smaller pool is easier to search.
5. **Cross-season test.** For players in the Premier League in both seasons, build a profile from last season's FPL season totals and check whether each method finds the same player among this season's profiles.
   - Only statistics recorded in both seasons are used. For 2025/26 that is all 26: all 25 per-90 rates.
   - The candidates are this season's whole position pool.
   - Last season is never merged into this season's pool.

**Threshold policy (decided 2026-12-18).**
- **V1 stays frozen at 900 minutes.**
- The threshold for V2 will be chosen from the threshold experiment.
- The harness, the threshold experiment and the cross-season test are re-run at **gameweeks 20, 25 and 38**, because both coverage and quality change as minutes accumulate. Each run is saved as a versioned results file.

**Decision rule (decided 2026-12-19).** Two exams judge every method:
- the **halves exam:** this season, one half's profile against the other half's;
- the **cross-season exam:** last season's profile against this season's.

What they measure, and their weaknesses, are in analytics/ML_EVAL_BASELINES.md section 9.

1. **A method replaces V1 only if** it beats V1 on both exams, with non-overlapping confidence intervals on at least one, and is not clearly worse on the other.
2. **If the exams disagree,** the report says so plainly and the method is not adopted.
3. **Every future model** is judged by this rule: shrinkage, Mahalanobis, the hybrid, deep-learning embeddings.
4. **All evaluations are re-run at gameweeks 20, 25 and 38.**

How the rule is applied, mechanically, in `ml.eval.combined.verdict`:
- **Headline metric:** MRR, all positions.
- **Halves exam:** the odd/even split.
- **"Beats":** a higher MRR on each exam.
- **"Non-overlapping":** the method's 95% interval lies wholly above V1's.
- **"Clearly worse":** the paired difference's interval lies wholly below zero.

The non-overlap test is stricter than the paired test, which also reports "clearly better". A method clearly better on one exam and lower on the other is "exams disagree". On 2026-12-19 no method passes (ML_EVAL_BASELINES.md section 10).

**V2 working hypothesis (not a decision).** V2 is expected to be:
- V1's 7-statistic set (B0);
- the automatic 30% threshold (0.3 × 90 × gameweeks played);
- shrinkage of low-minute profiles towards the position average.

Each part must be confirmed by the decision rule. The hypothesis changes if the results do. **Status after Stage 3 step 1 (2026-12-19):**
- Shrinkage did not pass the rule. Its gains are small (+0.01 to +0.03 MRR) and none is clear.
- Cosine with shrinkage came closest.

The hypothesis stands until the re-runs at gameweeks 20, 25 and 38.

---

# 6. Stage 4: forecasting minutes and per-90 output

**Goal.** Forecast each player's minutes and per-90 statistics over the next 1 to 3 gameweeks, with uncertainty. A forecast is a range for one statistic, never a combined "expected value" of a player.

**Inputs.** Per-match history (lagged minutes, starts and per-90 statistics), fixture context (home or away, days of rest, blank and double gameweeks) and availability status from bootstrap. The opponent is used as a club ID only, not as a "difficulty" score.

**Method.**

1. **Baseline first: LightGBM.**
   - Use quantile regression (10th, 50th and 90th percentiles) for minutes and for each forecast statistic.
   - Minutes need a two-part model: whether the player plays at all (classification), then how long given that he plays.
2. **Then a small sequence model:** a GRU or a 1D CNN over the last n matches, with the same quantile loss.
3. Keep the winner on the evaluation below. If they tie, keep LightGBM, because it is simpler to explain.
4. **Naive baselines,** which every model must beat:
   - last value;
   - mean of the last n;
   - season mean.

**Evaluation.**
- **Rolling-origin backtest:** train on gameweeks 1..t, forecast t+1..t+3, then roll t forward. No future data enter training.
- **Metrics:**
  - MAE and pinball loss per quantile;
  - interval coverage: the 10th to 90th percentile range should contain the truth about 80% of the time;
  - calibration plots, kept local.

**Groundwork done (2026-12-19), NumPy only.**
- **Built:** two naive baselines (last 5 gameweeks, season to date), a rolling-origin backtest that uses only gameweeks ≤ N, and simple empirical 80% ranges. A leakage test changes every future gameweek and checks that nothing at gameweek N moves.
- **Results:**
  - Season to date is the better per-90 baseline; the last 5 are slightly better for minutes.
  - Ranges cover 74% to 84%, but only about 71% for players who play.
- **Details:** analytics/ML_FORECAST_BASELINES.md.
- **Next (now done):** LightGBM was approved; scikit-learn's equivalent is used (decision 2). The learned results are in analytics/ML_FORECAST_BASELINES.md section 7.
- **Range calibration and the two-part minutes model (2026-12-19):** analytics/ML_FORECAST_BASELINES.md sections 8 and 9.
  - Conformal calibration fixes the per-90 ranges that were too narrow.
  - The two-part model's "plays" probability is well calibrated, but its combined minutes forecast does not beat the quantile model, which stays.
  - The owner's decisions are recorded in section 9, decisions 6–8.

**Done when** the backtest is reproducible, the chosen model beats the naive baselines on pinball loss with coverage within ±5 points of nominal, and the model card states where it fails: new signings, players back from injury, and managers who rotate heavily.

---

# 7. Stage 5: deep-learning player embeddings

**Goal.** Test whether a learned embedding of match windows finds similar players better than V1.

**Inputs.** Per-match rows from Stage 1, as windows of k consecutive matches (for example k = 4) of per-90 statistics plus minutes.

**Method.**
- **Model:** a small PyTorch encoder that maps a window to a 16- to 32-dimensional vector. It is a small MLP over the window, or a 1D convolution over its matches.
- **Contrastive training (InfoNCE):**
  - two windows from the same player are a positive pair;
  - windows from other players in the same position are negatives;
  - a player's embedding is the mean of his window embeddings.
- **Training protocol:**
  - cross-validation over players, so evaluated players are never seen in training;
  - early stopping on a validation fold;
  - a fixed seed;
  - CPU only (the data fit easily).

**Honest constraint.** About 230 players qualify at 270+ minutes per half. With 15 gameweeks, that gives only a few thousand windows. A deep model can overfit that easily. The plan therefore:
- keeps the model small, with strong regularisation (dropout and weight decay);
- compares it with a linear encoder of the same shape, so any gain can be attributed;
- expects to wait for more gameweeks if it does not win now.

**Evaluation.** Stage 2 harness on held-out players, both splits, per position, against V1 and against the best Stage 3 method.

**Done (shipped) only if** it beats V1 on the harness for DEF and MID beyond the bootstrap interval and does not do worse for GKP and FWD. Otherwise the result is written up as a negative result, which is still "done" for the stage. A shipped model gets a model card (Stage 6) and is served by a **new** endpoint or CLI, never by changing V1.

---

# 8. Stage 6: MLOps

**Goal.** Every model is tracked, versioned, documented, retrained on schedule, and cannot silently get worse.

**Method:**
- **Tracking:** MLflow with a local file store (`mlruns/`, git-ignored). It records parameters, metrics, the dataset version and the git commit for every run. Nothing is sent off the machine (BR-11).
- **Versions:** each model is saved under `ml/models/<name>/<version>/` (git-ignored) with its training data version, seed and harness results.
- **Model card per model:** what it is for and not for, the data, the method, the harness results per position, known failure modes and the BR-11 note. Aggregates only, with no player names.
- **Retraining after each gameweek:** a step after the daily ingest that runs only when a new gameweek becomes final (`data_checked`). It is proposed for the owner's approval and never installed without it, and the existing 06:00 job is not changed.
- **Promotion gate:** a newly trained model is promoted only if its harness or backtest score is at least the current model's, within a stated tolerance. If not, the current model stays, and the run is logged as blocked with the reason.

**Evaluation.** Tests for the gate: a worse model is blocked and a better one promoted, both on synthetic results. A dry run of retraining against a synthetic database.

**Done when** one command trains, evaluates, records the run, writes the model card and applies the gate, and the retraining proposal has the owner's answer.

---

# 9. Decisions reserved for the owner

| # | Decision | Status (2026-12-19) |
|---|---|---|
| 1 | Stage 1: extend S1 and the ingestion pipeline, or build a standalone collector with new tables | **Decided: extend.** Built in Phase B (data/ML_DATA.md). |
| 2 | New Python dependencies: scikit-learn, LightGBM, PyTorch, MLflow | **Decided, 2026-12-19:**<br>• LightGBM was approved for Stage 4. It needs the OpenMP runtime installed system-wide on macOS, which this machine lacks (no Homebrew).<br>• The owner then approved **scikit-learn** instead. Its `HistGradientBoostingRegressor` is the same histogram boosting algorithm, quantile loss included, and ships its own OpenMP.<br>• It is installed in a separate `ml` dependency group (`pyproject.toml`), and only `ml/` imports it.<br>• PyTorch and MLflow: not yet. |
| 3 | Self-retrieval threshold | Open. Recommended: 270 minutes per half, with 450 as a sensitivity check. |
| 4 | Whether profiles, percentiles or forecasts reach the UI | **Decided, 2026-12-22:** percentiles and forecasts are shown on the player profile, on their own tabs (engineering/STAGE7_INSIGHTS.md section 4). |
| 5 | Collector and retraining schedule | Open. Proposal in data/ML_DATA.md section 3.2. A separate proposal fixes the 06:00 network failure (section 3.1). |
| 6 | Stage 4 minutes forecast | **Decided, 2026-12-19:** the **quantile model** (analytics/ML_FORECAST_BASELINES.md section 7). The two-part model's combined forecast did not beat it (section 9). |
| 7 | Stage 4 range calibration | **Decided, 2026-12-19:** **one conformal margin per target** (section 8). Separate margins for regulars and others are not used. |
| 8 | Stage 4 "plays" probability | **Decided, 2026-12-19:**<br>• Part 1 of the two-part model is kept as its own forecast: **"chance he plays in gameweek N+k"**, for k = 1, 2, 3.<br>• It is well calibrated (section 9.3).<br>• Availability data (status, chance of playing; data/ML_DATA.md section 1.3) will be added to this model once about **8 gameweeks have pre-deadline snapshots, around gameweek 24**. |

**Agreed leakage rule (2026-12-18).** Every learned method is scored only on held-out players or gameweeks, and the harness enforces it.

**Agreed for Phase C.** The harness also runs a V1 variant that uses every usable per-90 statistic instead of B0's configured set, to test whether more features help. This is an evaluation variant only; the product's V1 stays frozen.
