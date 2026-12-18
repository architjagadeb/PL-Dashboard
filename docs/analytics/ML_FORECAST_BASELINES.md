# PL-Dashboard

## Forecasting groundwork: baselines and a time-based backtest

**Status:** baselines only; no learned model. NumPy and pandas only. Nothing is shown in the app.

**Run:** `uv run python -m ml.forecast`. Results are written to `ml/eval/results/forecast-*.md` and `.json`, which are git-ignored and contain aggregates only.

**Code:** `ml/forecast/baselines.py`.

**Tests:** `tests/ml_forecast/test_baselines.py`, 8 tests on synthetic data.

---

# 1. What is forecast

For every player still in the league at gameweek N (he has a row in gameweek N), the next 3 gameweeks, N+1 to N+3:
- **Minutes:** his total minutes over the 3 gameweeks.
- **Per-90 output:** for each of V1's statistics for his position (7, or 5 for goalkeepers), the 3 gameweeks' total ÷ their minutes × 90.
  - Scored only when he plays **180+ minutes** in the window. A per-90 rate from 20 minutes is mostly noise, and would swamp the error.

**Who is in the backtest:** players present in all 3 window gameweeks. A player who leaves the league mid-window is dropped from that window's scoring.

A forecast is a range for one statistic, never a combined value of a player (ML_ROADMAP section 6, Stage 4).

# 2. The two baselines

**Last 5 gameweeks:**
- Minutes = his average minutes per gameweek over gameweeks N−4 to N, × 3.
- Per-90 = those 5 gameweeks' total ÷ their minutes × 90.
- If he played no minutes in them, his season rate is used.

**Season to date:** the same, over every gameweek up to N.

**How minutes are counted:** minutes per gameweek counts every gameweek he has a row in, so a gameweek he didn't play counts as 0.

**What isn't modelled yet:**
- **Double and blank gameweeks.** None have happened this season. A known fixture count could scale the forecast later; the fixture schedule is known in advance, so that would not leak.
- **Availability flags** (injury and suspension). They are not stored per gameweek, so the baselines can't use them without looking ahead.

# 3. The backtest (time-based, never using the future)

- **Forecast origins:** N = 5, 6, … 12, the last whose window (13–15) has finished. Each origin uses **only gameweeks ≤ N**. `history()` is the single place data is read from, and a test changes every gameweek after N to absurd values and checks that the forecasts and ranges at N don't move.
- **Uncertainty range (nominal 80%):** forecast + the 10th and 90th percentiles of the same baseline's past errors (actual − forecast), for the same statistic and position.
  - The past errors come only from earlier origins whose whole window had finished by gameweek N (origin + 3 ≤ N). So the first ranges appear at origin 8.
  - With fewer than 30 past errors there is no range.
  - Ranges are clipped at 0.
- **Metrics:**
  - **MAE** (mean absolute error) per target;
  - **coverage:** the share of actual values inside the range. A well-calibrated 80% range covers about 80%.

# 4. Results (gameweeks 1–15, run 2026-12-19)

| Target | Pairs | Mean actual | MAE, last 5 | MAE, season | Coverage, last 5 | Coverage, season |
|---|---|---|---|---|---|---|
| Minutes (3-gameweek total) | 5,362 | 87.96 | 36.41 | 38.20 | 82% (3,360) | 79% (3,360) |
| Goals per 90 | 1,271 | 0.12 | 0.17 | 0.17 | 82% (774) | 84% (774) |
| Assists per 90 | 1,271 | 0.11 | 0.17 | 0.17 | 80% (774) | 83% (774) |
| xG per 90 | 1,271 | 0.14 | 0.12 | 0.11 | 77% (774) | 82% (774) |
| xA per 90 | 1,429 | 0.08 | 0.06 | 0.06 | 75% (854) | 77% (854) |
| CBI per 90 | 1,429 | 3.80 | 1.45 | 1.30 | 79% (854) | 81% (854) |
| Recoveries per 90 | 1,429 | 4.57 | 1.59 | 1.43 | 80% (854) | 82% (854) |
| Tackles per 90 | 1,429 | 1.45 | 0.86 | 0.76 | 80% (854) | 84% (854) |
| Saves per 90 | 158 | 2.98 | 1.03 | 0.96 | 74% (80) | 76% (80) |

"Pairs" are (origin, player) pairs; the brackets show pairs with a range.

**Minutes, split by whether the baseline expects him to play:**

| | Last 5 | Season |
|---|---|---|
| Forecast above 0: pairs, MAE, mean actual, coverage | 3,317, 56.0, 139.3, 72% | 3,593, 55.7, 129.9, 70% |
| Forecast of 0: pairs, MAE | 2,045, 4.6 | 1,769, 2.7 |

# 5. What it means

- **Minutes:**
  - Recent form helps a little: last 5 has MAE 36.4 against 38.2 for the season average.
  - The error is large for players who do play: about 56 minutes over a 3-gameweek window, or about 19 per gameweek. That is the rotation, injury and benching that no average can see.
- **Per-90 output:** the season average beats or ties the last 5 on every statistic (for example tackles 0.76 against 0.86, CBI 1.30 against 1.45). With 5 gameweeks of data, the noise outweighs any real change in form.
- **Ranges** are close to 80% overall: 74% to 84% across targets.
  - They are too narrow for players who play: 70% to 72% for minutes. The range comes from all players of the position, many of whom almost never play and have tiny errors.
  - A range that depends on how much the player plays is the obvious next fix.
- **Goals and assists per 90** have MAE larger than their mean. They are rare events, and a 3-gameweek window holds 0 or 1 of them for most players. That is why xG and xA, smoother versions of the same thing, are better forecast targets.

# 6. The bar for a learned model

Any model must beat these baselines in the same backtest:
- on MAE, with a confidence interval (section 7);
- with coverage within ±5 points of 80%.

Pinball loss (the error of each percentile) is the next metric to add.

# 7. Learned quantile models (2026-12-19)

**Run:** `uv run python -m ml.forecast.learned` (about 2.5 minutes). **Code:** `ml/forecast/features.py`, `ml/forecast/models.py`. **Tests:** `tests/ml_forecast/test_models.py`.

## 7.1 What was built

- **Library.** scikit-learn's `HistGradientBoostingRegressor`, the same histogram gradient boosting as LightGBM, with the quantile loss. The owner approved LightGBM, but it needs a system-wide OpenMP install on macOS, which this machine doesn't have, so the owner chose scikit-learn instead. It is in an `ml`-only dependency group.
- **Three models per target:** the 10th, 50th and 90th percentiles.
  - The 50th is the forecast; it minimises absolute error, the metric we score.
  - The 10th to 90th is the player's own 80% range. The percentiles are sorted so they never cross.
- **Targets:**
  - Headline: minutes over the next 3 gameweeks, and xG, xA, CBI, recoveries, tackles and saves per 90.
  - Goals and assists per 90 stay in the table but aren't headline targets.
- **Features, all from gameweeks ≤ N.** For gameweeks before N there is no news, availability or result from the window.
  - Minutes: last gameweek, last 3, last 5, season.
  - How often he plays: any minutes, and 60+, in the last 5.
  - Starts, last 5 and season.
  - Per-90 output for every statistic, last 5 and season.
  - Time in the league.
  - Position.
  - For the window, from his club's published fixture list: number of fixtures (blank and double gameweeks), home fixtures, and mean FPL fixture difficulty.
- **Not used:**
  - **Availability.** No snapshot exists before the deadlines of gameweeks 1–15 (data/ML_DATA.md section 1.3).
  - **Fixture difficulty from the time of each forecast.** The difficulties come from the December fixtures snapshot, and FPL can revise them during the season. That is why every model is also run without them (last column of the table).
- **Training (time-based).**
  - For origin N, the training rows are origins 3 to N−3, the windows that had finished by N.
  - Test origins are 8 to 12: from 8, the baselines also have ranges, and every comparison uses the same (origin, player, target) pairs.
  - Tests check that training never includes an unfinished window. They also check that setting every gameweek after N to absurd values changes no forecast, range or flag at N.
- **"Better"** (owner's rule): the model's MAE beats the better baseline's, and the 95% interval of the difference lies wholly below zero. The bootstrap resamples **players**, because one player's forecasts at neighbouring origins aren't independent.
- **"Regular players":** 60+ minutes in at least 3 of the last 5 gameweeks, judged at the origin.

## 7.2 Results

"Coverage" is the share of actual values inside the 80% range, for all players / regulars.

| Target | Pairs | MAE last 5 | MAE season | MAE model | Model − better baseline | Better? | Coverage last 5 | Coverage season | Coverage model | Without difficulty |
|---|---|---|---|---|---|---|---|---|---|---|
| Minutes (3-gameweek total) | 3360 | 35.67 | 38.39 | 33.84 | -1.83 (-3.11 to -0.49) vs last5 | yes | 82% / 76% | 79% / 73% | 91% / 85% | 33.73, -1.94 (-3.23 to -0.62) |
| xG per 90 | 785 | 0.12 | 0.11 | 0.09 | -0.01 (-0.02 to -0.01) vs season | yes | 77% / 77% | 82% / 82% | 79% / 79% | 0.09, -0.01 (-0.02 to -0.01) |
| xA per 90 | 885 | 0.06 | 0.06 | 0.05 | -0.01 (-0.01 to -0.00) vs season | yes | 75% / 77% | 77% / 78% | 57% / 54% | 0.05, -0.01 (-0.01 to -0.00) |
| CBI per 90 | 885 | 1.46 | 1.26 | 1.24 | -0.02 (-0.10 to +0.06) vs season | no | 79% / 83% | 81% / 85% | 61% / 61% | 1.24, -0.01 (-0.10 to +0.06) |
| Recoveries per 90 | 885 | 1.54 | 1.32 | 1.26 | -0.06 (-0.15 to +0.01) vs season | no | 80% / 84% | 82% / 84% | 64% / 66% | 1.26, -0.07 (-0.14 to +0.01) |
| Tackles per 90 | 885 | 0.83 | 0.69 | 0.67 | -0.02 (-0.06 to +0.03) vs season | no | 80% / 82% | 84% / 85% | 83% / 83% | 0.67, -0.02 (-0.06 to +0.02) |
| Saves per 90 | 100 | 1.10 | 0.98 | 1.08 | +0.11 (-0.05 to +0.29) vs season | no | 74% / 76% | 76% / 77% | 64% / 67% | 1.06, +0.08 (-0.08 to +0.26) |
| Assists per 90 * | 785 | 0.17 | 0.17 | 0.12 | -0.05 (-0.07 to -0.03) vs season | yes | 80% / 82% | 83% / 84% | 81% / 79% | 0.12, -0.05 (-0.07 to -0.03) |
| Goals per 90 * | 785 | 0.17 | 0.17 | 0.12 | -0.04 (-0.06 to -0.02) vs season | yes | 82% / 84% | 84% / 87% | 85% / 87% | 0.12, -0.04 (-0.06 to -0.02) |

**Goals and assists per 90** are kept in the table, not headline targets.

## 7.3 What it means

- **Minutes: the model is better.** MAE 33.8 against 35.7 for the last 5, a difference of −1.8 (−3.1 to −0.5). That is about 5%: a real gain, but a small one. Most of the error is still rotation and benching that nothing in the data foresees.
  - Its ranges are too wide: 91% coverage against 80% (85% for regulars).
  - The baselines' ranges were too narrow for regulars (73–76%).
  - The model's ranges do depend on the player, which is the point. They now need calibrating.
- **xG and xA per 90: the model is better**, by about 0.01 per 90 on MAEs of 0.06 to 0.11, and both intervals are below zero.
  - xA's ranges cover only 57%: much too narrow.
- **CBI, recoveries and tackles: not better.** The point estimates are slightly lower than the season average, but every interval crosses zero. The season average is hard to beat for stable defensive output.
  - CBI and recoveries ranges cover only 61–64%.
- **Saves: not better** (+0.11, crossing zero). There are only 100 pairs from about 20 goalkeepers. Too few to learn from.
- **Goals and assists per 90 look much better (−0.04, −0.05), but this is an artefact, not a skill.**
  - In a 3-gameweek window most players score 0. The median of a mostly-zero target is 0, so the model learns to forecast about 0 for almost everyone. That minimises absolute error without saying anything useful.
  - For assists, the model is constant, so every feature's importance is 0 and that row is empty.
  - This is why they are not headline targets, and why xG and xA are the right ones.
- **Fixture difficulty adds nothing.** Without it the results are the same to two decimals: minutes 33.73 against 33.84. So the revision risk doesn't matter in practice, and it can be dropped.
- **Ranges are the main weakness.** Quantile boosting on about 1,500 to 3,000 training rows per origin gives ranges that are miscalibrated in both directions. A standard fix for later is a calibration step: widen or narrow each target's range so that, on earlier finished windows, it covers 80%.

## 7.4 What the models lean on, in plain words

Permutation importance means shuffling one feature's values across players and seeing how much the median model's error grows. It is measured on each origin's outcome after the forecast is made, and never feeds back into a forecast.

- **Minutes:**
  - Recent minutes (last 1, 3 and 5 gameweeks) carry half of it; season minutes 13%.
  - Recent CBI per 90 carries 18%. This is not because defending predicts minutes: the per-90 value is empty when a player hasn't played lately, and defenders who rack up CBI tend to play full matches. It works as a "has he been playing" signal.
- **xG, xA, CBI, recoveries, tackles:**
  - Position carries the most (33–63%), because the level of each statistic differs so much between positions.
  - Next comes the same statistic's own recent and season rates. For xA, the last 5 count for more than the season; for tackles, the season counts for more.
- **Saves:** the top features (season xA 50%, home fixtures 20%) make no football sense. With about 20 goalkeepers the model is fitting noise, which matches its result.
- **Fixture count and difficulty barely register** for any target. No blank or double gameweek has happened yet, so the fixture count hardly varies.

## 7.5 Next steps (for the owner)

1. **Range calibration:** done, section 8.
2. **A two-part minutes model:** done, section 9.
3. **Availability as a feature** once about 8 gameweeks have pre-deadline snapshots, around gameweek 24.
4. **Re-run at gameweeks 20, 25 and 38** with the similarity exams. Every re-run uses the same code.

# 8. Range calibration (2026-12-19)

**Run:** `uv run python -m ml.forecast.followups` (about 45 seconds; it also runs section 9). **Code:** `ml/forecast/calibration.py`. **Tests:** `tests/ml_forecast/test_followups.py`. NumPy only.

## 8.1 Method: conformal calibration

For each target, one number (the margin) moves both ends of every player's range: wider if earlier ranges covered too little, narrower if too much. Each player keeps his own width relative to the others.

1. Take every earlier forecast whose window had **finished by the current origin N** (origin + 3 ≤ N). The window being scored, and any window still running, never enters.
2. For each, measure how far the actual value fell outside its range: positive outside, negative inside (the distance to the nearer edge).
3. The margin is the k-th smallest of those n distances, with k = ⌈(n + 1) × 0.8⌉. The "+1" is a small-sample correction that makes the guarantee hold exactly when past and future windows behave alike.
4. The calibrated range at N is [lo − margin, hi + margin], never below 0. With fewer than 30 finished forecasts no calibrated range is given.

To have earlier forecasts to calibrate from, the models now also forecast origins 6 and 7. Each is still trained only on windows finished by its own origin. Origin 8 has no finished earlier forecast, so the before/after table uses origins 9–12, the same rows in both columns.

"Regulars and others calibrated separately" gives each group its own margin (group-wise, or Mondrian, calibration). Being a regular is known at the origin, so this is allowed.

**Tests:**
- the margin is exactly the k-th smallest distance;
- far-too-narrow ranges widen to about 80%, and far-too-wide ones get a negative margin;
- **leakage:** setting the outcomes of every window not finished by N to absurd values leaves the margin at N unchanged, while changing a finished window does change it;
- each group gets its own margin.

## 8.2 Results (quantile models, target 80%)

| Target | Pairs | Margin added (range units) | Before: all | Before: regulars | After: all | After: regulars | Regulars and others calibrated separately: all | … regulars |
|---|---|---|---|---|---|---|---|---|
| Minutes (3-gameweek total) | 2691 | +0.00 | 91% | 86% | 91% | 86% | 93% | 92% |
| xG per 90 | 629 | +0.03 | 80% | 80% | 83% | 83% | 83% | 84% |
| xA per 90 | 709 | +0.01 | 59% | 56% | 83% | 81% | 83% | 81% |
| CBI per 90 | 709 | +0.55 | 62% | 63% | 81% | 83% | 81% | 82% |
| Recoveries per 90 | 709 | +0.48 | 64% | 67% | 78% | 79% | 78% | 79% |
| Tackles per 90 | 709 | +0.02 | 83% | 83% | 83% | 83% | 85% | 83% |
| Saves per 90 | 19 | +1.17 | 68% | 68% | 89% | 89% | 89% | 89% |
| Assists per 90 * | 629 | +0.00 | 81% | 78% | 81% | 78% | 81% | 78% |
| Goals per 90 * | 629 | +0.00 | 85% | 87% | 85% | 87% | 85% | 87% |

**Goals and assists per 90** are kept in the table, not headline targets.

## 8.3 What it means

- **It fixes the ranges that were too narrow.** xA goes from 59% to 83%, CBI from 62% to 81%, recoveries from 64% to 78%, with regulars about the same. These were the main weakness in section 7.
- **xG and tackles were already about right** (80–83%) and barely move.
- **Minutes stay at 91%, and that is not a calibration failure.** 45% of 3-gameweek windows are players who play 0 minutes and whose range already starts at 0.
  - An 80% range for a player who is all but certain to play 0 still has to contain 0, so those windows are always "covered".
  - Among the other windows, coverage is 85%.
  - Calibration can't narrow the ranges further: the 80th-percentile distance is exactly 0, because of all those exact zeros.
  - For regulars, 86% is slightly wide, but a separate margin for regulars made it wider (92%). Their earliest windows (origins 6–8) were less well covered than later ones, and three or four windows are too few to separate a trend from noise.
- **Separate margins for regulars and others** change nothing elsewhere. **Recommendation:** one margin per target.
- **Saves:** only 19 pairs, so no conclusion.
- **Calibration changes no point forecast,** so every MAE in section 7 stands.

# 9. Two-part minutes model (2026-12-19)

**Code:** `ml/forecast/twopart.py`. **Tests:** `tests/ml_forecast/test_followups.py`. **Library:** scikit-learn's `HistGradientBoostingClassifier` and `HistGradientBoostingRegressor` (approved, decision 2).

## 9.1 Method

For each gameweek of the window (1, 2 and 3 ahead):
- **Part 1** gives the probability that he plays at all.
- **Part 2** gives his minutes if he plays. It is trained **only on appearances**, and the tests check this.

Both use the section 7 features at N, plus how far ahead the gameweek is and his club's fixtures in it. A gameweek without a fixture gets probability 0.

**Combining the parts:**
- **Expected minutes** = the sum over the three gameweeks of probability × minutes if he plays.
- **A simulated distribution** (2,000 draws per player): in each gameweek he plays with probability p, for the part 2 minutes plus an error drawn from part 2's training errors, kept between 1 and 90 per fixture.
  - Its **median** is a second point forecast. Absolute error is minimised by a median, and a total that is often 0 has a median well below its mean.
  - Its 10th to 90th percentiles are the range.

**Stated assumptions:**
- The three gameweeks are simulated independently. An injured player is likelier to miss all three, so the ranges come out too narrow.
- The errors are in-sample, which also makes the ranges too narrow.

Calibration (section 8) corrects the width. The judging rule and the player bootstrap are the same as in section 7.

## 9.2 Results (origins 8–12, the same 3,360 pairs for every method)

| Forecast | Pairs | MAE | Better baseline (MAE) | Diff vs it (95% CI) | Better? | Quantile model MAE | Diff vs it (95% CI) | Better? |
|---|---|---|---|---|---|---|---|---|
| Quantile model (current) | 3360 | 33.84 | last5 (35.67) | -1.83 (-3.13 to -0.61) | yes | – | – | – |
| two-part, expected | 3360 | 37.80 | last5 (35.67) | +2.13 (+0.55 to +3.59) | no | 33.84 | +3.96 (+3.07 to +4.88) | no |
| two-part, median | 3360 | 35.85 | last5 (35.67) | +0.18 (-1.35 to +1.62) | no | 33.84 | +2.01 (+1.14 to +2.93) | no |

**Ranges, origins 9–12:**
- before calibration: 73% for all players, 54% for regulars;
- after calibration with separate margins for regulars and others: 86% / 89%.

## 9.3 Is the "plays" probability calibrated? Yes, closely

10,080 player-gameweeks.

**Brier score** (the mean squared gap between the probability and what happened; 0 is perfect): **model 0.107**. The reference, the share of his last 5 gameweeks in which he played, scores 0.116.

**The average gap** between forecast and observed share is **1.8 points**.

| Forecast probability | Player-gameweeks | Mean forecast | Actually played |
|---|---|---|---|
| 0%–10% | 3227 | 5% | 2% |
| 10%–20% | 702 | 13% | 13% |
| 20%–30% | 356 | 25% | 28% |
| 30%–40% | 336 | 35% | 35% |
| 40%–50% | 411 | 45% | 42% |
| 50%–60% | 466 | 55% | 56% |
| 60%–70% | 625 | 65% | 68% |
| 70%–80% | 920 | 75% | 76% |
| 80%–90% | 1410 | 85% | 86% |
| 90%–100% | 1627 | 94% | 93% |

| Step | Brier, model | Brier, reference |
|---|---|---|
| 1 gameweek ahead | 0.096 | 0.106 |
| 2 gameweeks ahead | 0.107 | 0.116 |
| 3 gameweeks ahead | 0.119 | 0.126 |

## 9.4 What it means

- **Part 1 works.** When it says 85%, players played 86% of the time; at 25%, 28%. It beats the "share of recent games played" reference at every distance ahead, and, as it should, gets less sure further ahead.
  - The one soft spot is the lowest bin: 5% forecast against 2% observed. It's slightly pessimistic about long-absent players, which barely matters.
- **The combined forecast is not better.**
  - **Expected minutes** is clearly worse than the baseline (+2.1, interval wholly above 0) and than the quantile model (+4.0). That was predictable: MAE rewards a median, and the mean of an often-zero total is pulled away from both the zeros and the full matches.
  - **The simulated median** ties the baseline (+0.2, crossing 0) and is still clearly worse than the quantile model (+2.0, interval wholly above 0).
- **Why the quantile model still wins:** it predicts the 3-gameweek median directly. The two-part model has to rebuild it from per-gameweek pieces under an independence assumption that doesn't hold: absences come in runs.
- **Recommendation:**
  - Keep the **quantile model** as the minutes forecast, with calibrated ranges.
  - Keep **part 1** as a separate, well-calibrated **"chance he plays in gameweek N+k"**. That is a forecast with its own uncertainty, not a rating, and it is the natural place to add availability (status and chance of playing) once about 8 gameweeks have pre-deadline snapshots.
  - Revisit the combination at gameweek 20, either by simulating absences in runs or by feeding part 1's probabilities into the quantile model as features.
