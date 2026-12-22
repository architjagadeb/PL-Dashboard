# PL-Dashboard
## Stage 7: serving the ML results (Phase 7A, backend)

Built 2026-12-19. This phase changes no UI. Nothing was changed in V1, its settings, the 153 validated lists or any existing endpoint:
- `GET /api/v1/players/{id}/similar` matches a synthetic snapshot taken before the change (`tests/api/test_similar_snapshot.py`);
- the local check reports **153 of 153 identical**, both before and after the change.

# 1. The batch step and the artifact

**When it runs.** After each daily update whose ingestion succeeded, `backend.ingestion.update` runs `python -m ml.serve` as a separate process.
- It has a 30-minute limit and writes its own S4 log line (`step: insights`).
- The launchd schedule is unchanged: the same job, at the same time.
- **If it fails:** nothing is written, and the previous artifact stays in service. The update's own result is unchanged, because the data was ingested.
- **If the serving dataset already has an artifact,** the build is skipped (`--force` rebuilds it).

**What it writes:** one JSON file per build, `data/insights/insights-d<dataset>-<created UTC>.json`.
- The folder is git-ignored, because the files hold per-player FPL-derived values (BR-11).
- Each file is written to a temporary name and renamed, so a reader never sees half a file.
- The newest 10 files are kept.

**Contents:**
- **Header:** schema 1, created time, dataset version, season and data gameweek.
- **Percentiles (model version 1.0):**
  - computed at V1's current threshold (900 minutes) by `ml/profiles/percentiles.py`;
  - per player: per statistic, the per-90 value, percentile, pool size, counts and the approved label text;
  - per position: the pool size, the statistics given, and the statistics withheld, each with its reason.
- **Forecast (model version 1.0):**
  - made from the latest final gameweek N, for gameweeks N+1 to N+3;
  - **only the targets that beat the baselines:**
    - minutes over the 3 gameweeks, from the quantile model (ML_ROADMAP decision 6);
    - xG and xA per 90, each only for positions where V1 uses it (no xG for goalkeepers);
    - "chance he plays" in each gameweek, from part 1 of the two-part model (decision 8).
  - **Ranges:** calibrated with one conformal margin per target (decision 7). The margin comes from the model's own out-of-sample forecasts at origins 6 to N−3, all of which had finished by N.
  - **No fixture difficulty:** the quantile model runs without it. In the backtest it changed nothing (ML_FORECAST_BASELINES section 7.3), and the archived values can be revised.

**At gameweek 15:**
- percentiles for 153 players;
- forecasts for 683 (577 served; the other 106 have left the league);
- margins: minutes 0, xG 0.016, xA 0.012, matching the backtest.

# 2. Read-only endpoints

The API reads only the JSON files (`backend/insights/store.py`). It never imports the ML code or its libraries.

**Which artifact is served:** the newest file that parses and has every required key. A corrupt or incomplete file is skipped. Every response carries `model`:
- name, model version, created time, dataset version and data gameweek;
- `age_hours`;
- `stale`, which is true when the artifact was built from an older dataset than the one being served. A notice then says how old it is.

| Endpoint | Returns |
|---|---|
| `GET /api/v1/players/{id}/percentiles` | `status`:<br>• `ok`: items with per-90 value, percentile, pool size, `others` (pool size − 1), `lower`, `equal`, a `small_pool` flag and the label `text`, plus the position's `withheld` statistics with reasons;<br>• `not_in_pool`: with the reason (minutes under the threshold, or not in the pool when built);<br>• `unavailable`: no artifact yet. |
| `GET /api/v1/players/{id}/forecast` | `status`:<br>• `ok`: `origin_gameweek`, `gameweeks`, `coverage` (0.8), `minutes` {value, low, high}, `per_90` (xG and xA only, whatever the artifact holds), and `plays` [{gameweek, probability}];<br>• `not_forecast`: he has left the league, or has no history;<br>• `unavailable`. |
| `GET /api/v1/players/{id}/similar/extended` | V1.1, exactly as PROPOSAL_FEWER_MINUTES_TOGGLE section 3: the same `SimilarResponse`, built with `dataclasses.replace(SimilaritySettings(), min_minutes=opt_in)`.<br>• opt_in = min(900, max(450, round(0.3 × 90 × final gameweeks))), which is 450 at gameweek 15.<br>• Lists are always low confidence through V1's own confidence rules.<br>• At gameweek 15: 276 of 683 players get a list. |
| `GET /api/v1/similar/options` | The default (900), opt-in and floor thresholds, the number of final gameweeks, whether the switch is available (false once opt-in reaches 900), and its helper text. A new read-only helper for the Phase 7C switch. |

The existing `/similar` handler now calls the same response builder as `/similar/extended`, with the frozen settings. Its output is unchanged, which the snapshot test and the 153-of-153 check confirm.

# 3. Checks

**Local check** (prints counts only):
- `uv run python -m backend.similarity.verify_lists` calls `/similar` in-process for every reviewed query player.
- It compares the ordered candidates and their distances with the Phase 5.4 review files, which are git-ignored.
- Result: **153 of 153 identical**, with the committed code before the change and with the new code.

**Tests**, all on synthetic data:
- `tests/api/test_similar_snapshot.py`: the default endpoint matches the pre-change snapshot for all 51 synthetic players.
- `tests/api/test_insights.py`, 15 tests:
  - percentiles: ok, not in pool, unavailable and 404;
  - forecast: ranges, gameweeks, chance and model version; tackles in the artifact are never served; players who left or have no history;
  - **fallback:** a corrupt newer file and a newer file missing a key are both skipped, and the previous artifact is served;
  - a stale artifact is marked with its age;
  - pruning keeps the newest 10;
  - no quality words in any text;
  - `opt_in_minutes`: floor, rise and cap;
  - the extended list uses the larger pool, is low confidence, and abstains under the opt-in threshold;
  - options: available and capped;
  - the server's defaults are the frozen ones.
- `tests/ml_serve/test_build.py`, 4 tests:
  - only the approved targets;
  - calibrated ranges contain the forecast;
  - the calibration ignores data after the origin;
  - the percentile section is per statistic with labels.
- `tests/ingestion/test_update_insights.py`, 4 tests:
  - the build runs after a successful ingestion;
  - a failed build is logged and doesn't fail the update;
  - there is no build when ingestion failed;
  - the scheduled command uses the same database and archive.

# 4. Phase 7B: the player profile (frontend)

Built 2026-12-22, after the owner unfroze the frontend. No backend change.
- **Two new tabs,** each its own URL: `/players/:id/percentiles` and `/players/:id/forecast` (web/DESIGN.md section 6).
- **Percentiles** follow the display rules of ML_PERCENTILES section 4.
- **Forecast** shows only what the endpoint serves, and says that injury news and suspensions are not used.
- **The old profile notice** `percentiles_not_available` is no longer shown on the statistics tab. The API still sends it, and Compare still shows it, because Compare has no percentiles.
- **Tests:** `web/src/test/Insights.test.tsx`, plus the accessibility and browser checks. The browser checks build percentiles and forecasts for the synthetic players with `ml.serve`.

# 5. Phase 7C: the "Include players with fewer minutes" switch (frontend)

Built 2026-12-22, from PROPOSAL_FEWER_MINUTES_TOGGLE section 4. No backend change.
- **Off by default,** and its state is only in the URL (`?fewer=1`). The default tab still calls `/similar`, unchanged.
- **On:** the tab calls `/similar/extended`. The two lists have separate cache keys.
- **Hidden** when `/similar/options` says it is not available.
- **Tests:** `web/src/test/Similar.test.tsx`, plus the accessibility and browser checks with the switch on and off.

# 6. Run by hand

```
uv run python -m ml.serve            # build an artifact for the serving dataset (about 20 seconds)
uv run python -m ml.serve --force    # rebuild even if one exists
uv run python -m backend.similarity.verify_lists
```
