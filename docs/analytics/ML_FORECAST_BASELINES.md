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

A forecast is a range for one statistic, never a combined value of a player (ML_ROADMAP section 7).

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

# 6. Next (waits for the owner)

LightGBM quantile models, as ML_ROADMAP section 7 describes, need the owner's approval before they are installed.

Any model must beat these baselines in the same backtest:
- on MAE;
- on pinball loss, which needs quantile forecasts and will be added with them;
- with coverage within ±5 points of 80%.

**Note on numbering:** the owner called this "Stage 4 groundwork"; in ML_ROADMAP it is Stage 5 (section 7). Stage 4 there is deep-learning embeddings.
