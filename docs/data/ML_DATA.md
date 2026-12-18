# PL-Dashboard
## ML Data Layer and Incremental Capture

**Version:** 0.1
**Status:** Draft, for the owner's review (Phase B, ML_ROADMAP Stage 1)
**Related Documents:** ML_ROADMAP.md (section 3), data/INGESTION_PIPELINE.md, data/DATA_FLOW (archive layout), engineering/SYSTEM_ARCHITECTURE.md
**Date:** 2026-12-18

---

Stage 1 extends what exists. There are no new database tables: the per-gameweek rows are already in `player_match`, loaded idempotently by the ingestion pipeline. S1 (`scripts/archive_fpl_raw.py`) is unchanged and remains the daily capture.

# 1. ML data layer (`ml/data/`)

Read-only frames built from the current dataset. The database is opened in read-only mode, and nothing is written.

```
uv run python -m ml.data                     # counts and validation checks; exit 1 if any check fails
```

## 1.1 Frames and keys

| Frame | One row per | Key | Columns |
|---|---|---|---|
| `matches` | player and fixture | (`player_id`, `fixture_id`), the `player_match` primary key | `gameweek_number`, `kickoff_utc`, `venue`, `club_id`, `opponent_club_id`, `position`, the 26 statistics |
| `gameweeks` | player and gameweek | (`player_id`, `gameweek_number`) | `position`, `fixtures` (1, or 2 in a double gameweek), the 26 statistics summed over that gameweek's fixtures |
| `blank_gameweeks` | club and final gameweek with no fixture | (`club_id`, `gameweek_number`) | none |
| `per90(data, gameweeks)` | player with minutes in the window | `player_id` | `minutes`, `position`, the 25 per-90 rates |

**Why player and fixture is the key.** In a double gameweek a player has two fixtures in one gameweek, so "player and gameweek" is not unique for matches. The `gameweeks` frame sums the two fixtures and records `fixtures = 2`.

**Missing values.** A statistic that is NULL in a match the player played stays NaN, in the match row, the gameweek sum and the per-90 rate. It is never treated as zero. This is V1's rule (`analysis/eda/frames.py` `season_totals`).

**Same numbers as V1.** `per90()` calls V1's own `season_totals()` and `per90()` on the chosen gameweeks. A test checks that over all gameweeks it equals the per-90 values the similarity service reads. Phase C builds each half's profiles with it.

## 1.2 Validation checks (`ml/data/validate.py`)

| Check | Passes when |
|---|---|
| `rows_per_gameweek` | every final gameweek has match rows, and every fixture has rows for both clubs; the count per gameweek is reported |
| `minutes_range` | no minutes below 0 or above 90 (FPL records at most 90 per match) |
| `unique_player_fixture` | no duplicate (player, fixture) rows; double gameweeks are counted, not failed |
| `known_ids` | every player ID is in `player`, and every fixture ID in `fixture` |
| `totals_match_source` | each player's match rows sum to his season totals in the raw `bootstrap-static` file the dataset was ingested from (skipped if no archive is given) |

The output gives counts only, with no names or IDs (BR-11). Ingestion already rejects bad runs. These checks verify the stored data the models read.

## 1.3 Availability per gameweek (`ml/data/availability.py`, added 2026-12-19)

**What exists.** Every archived bootstrap snapshot holds each player's:
- `status` (a, d, i, s, u, n; DATA_DICTIONARY 7.1);
- `chance_of_playing_next_round` and `chance_of_playing_this_round` (0–100, or null);
- `news` and `news_added`.

It is a snapshot of the moment it was fetched. FPL keeps no history of it, so the archive's snapshots are the only history there is.

**The frame.** One row per (player, gameweek): deadline, snapshot time, hours before the deadline, status, chance of playing next round, and whether there was any news. The news text itself is not kept.

**The rule:** the **latest snapshot taken before the deadline**, and no more than **48 hours** before it. "Nearest" is always "nearest before": a snapshot after the deadline carries news written after the matches started, which would leak. Without a qualifying snapshot, the gameweek gets no rows and the reason is returned.

**What it gives today.** The archive starts on 2026-12-16, so its three bootstrap snapshots (16, 17 and 18 December) all fall after gameweek 15's deadline. Only **gameweek 16** has a snapshot before its deadline: 683 players, 17 hours before. Gameweeks 1–15 have no availability rows. The frame therefore can't feed the forecasting backtest yet.

**The collector needs no change.** The daily 06:00 run (S1) already saves bootstrap every day, so from gameweek 16 on, every deadline has a snapshot within about 24 hours. It becomes usable as a forecasting feature once enough finished windows have it, about 8 gameweeks.

**Tests:** `tests/ml_data/test_availability.py`, on synthetic snapshots:
- the latest-before rule, never after;
- the 48-hour limit;
- the reasons for missing gameweeks;
- no flag reads as missing (NaN), and news text is not kept;
- reading by fetch time from an archive.

# 2. Incremental capture (`backend/collect/`)

```
uv run python -m backend.collect [--archive data/raw/fpl] [--max-age-days 7] [--ingest]
```

## 2.1 Endpoints

The same public FPL endpoints as S1 (DATA_SOURCE_ANALYSIS, FPL_ENDPOINT_INVENTORY):

| Endpoint | Fetched |
|---|---|
| `https://fantasy.premierleague.com/api/bootstrap-static/` | every run: players, clubs, gameweeks and season totals |
| `https://fantasy.premierleague.com/api/fixtures/` | every run |
| `https://fantasy.premierleague.com/api/event/{gw}/live/` | only for a final gameweek the previous run did not already hold as final |
| `https://fantasy.premierleague.com/api/element-summary/{id}/` | only for players whose data may have changed (section 2.2); this holds the per-match history |

## 2.2 Which players are fetched again

A player's summary is fetched again if any of these holds. The first match is recorded as the reason:
1. he is new;
2. the previous copy was not labelled final;
3. his club changed;
4. any of his 26 season totals in `bootstrap-static` changed, which covers a new match or a correction;
5. a fixture of his club is new or changed. This covers a match he sat out, because FPL still adds a 0-minute history row;
6. the previous copy is older than `--max-age-days` (default 7). This is a safety net for changes the other rules cannot see, such as an edit to a past season.

Otherwise the previous file is reused.

**Expected saving.** On the roughly six days a week with no newly final gameweek, a run makes about 2 requests instead of about 700 (12 minutes at one per second). After a gameweek, almost every player's club has played, so almost every summary is fetched again, as S1 does.

## 2.3 Being polite to the API

- One request at a time, at least 1 second apart, retries included.
- Up to 3 attempts per request, with exponential backoff (2 s, 4 s).
- `Retry-After` is honoured on 429 and 5xx responses, up to 300 s.
- A 404 is not retried.
- An identifying User-Agent is sent.

## 2.4 Storage and safety

- **Layout.** The run uses S1's archive layout and manifest format (version 2), so the existing ingestion pipeline reads it unchanged.
- **Reused files.** A reused file is listed in the new manifest with `reused_from`. It is not copied.
- **No overwriting.** Every file and the manifest are created in exclusive mode, so an older snapshot can never be overwritten. A test checks this.
- **Read-back.** After writing, the whole run is read back and every SHA-256 is checked.
- **Finality.** If the current gameweek is not yet finished and data_checked, nothing is written.
- **Failed requests.** If a request fails after its retries, the run is marked incomplete: it is never ingested and never used as the base for reuse.
- **Lock.** The command takes the daily update's lock, so it cannot overlap the 06:00 job.
- **Idempotence.** Ingesting an unchanged run adds no rows (tested), because `player_match` is keyed on (player, fixture).
- **Corrections.** A correction to an already final match is fetched, then refused by ingestion under I-1, exactly as it would be from an S1 capture. That policy is unchanged.

## 2.5 Tests

All tests use synthetic responses from a fake API built with the ingestion tests' own run builder.
- `tests/collect`: 14 tests.
- `tests/ml_data`: 11 tests, with a double and a blank gameweek.

No test calls the network.

# 3. Proposals for the owner (not installed)

## 3.1 06:00 network failure (approved and implemented 2026-12-18)

**Observed on 2026-12-18.** The job started at wake, DNS was not yet available, and S1 aborted after 3 attempts within 14 seconds. Nothing was ingested, and the previous dataset stayed live.

**Proposed change,** in `backend/ingestion/update.py` only (S1 untouched):
1. **Wait for the network.** Before running S1, check that `fantasy.premierleague.com` resolves (`socket.getaddrinfo`), every 15 seconds for up to 10 minutes. If it never resolves, log `network_unavailable` and exit without running S1, so no aborted manifest is written.
2. **Retry once.** If S1 then exits non-zero having captured nothing (its manifest says `aborted` with 0 files), wait 5 minutes and run it once more. A partial or incomplete capture is not retried, because the next day's run handles it.
3. Log each step to the ingestion log as today. Add tests with a fake resolver and a fake S1 command.

The launchd plist, the 06:00 time and the lock are unchanged. **Implemented** in `backend/ingestion/update.py`, with four tests in `tests/ingestion/test_update.py`:
- waits, then runs;
- no network, so no capture;
- a capture that got nothing is retried once;
- a partial capture is not retried.

This morning's real aborted manifest is recognised as "captured nothing".

## 3.2 When to run the incremental capture (decision 5)

**For now:** run it by hand only, after you approve the first live run. Compare its run with the next S1 run: the same counts and the same ingested rows.

**Later:** if they agree for a week, the daily job could call the collector instead of S1 on days with no newly final gameweek. That would be a change to the update job, proposed separately.

**Retraining after each gameweek (Stage 6)** would run after ingestion succeeds with a new final gameweek. It would also be proposed separately.

## 3.3 Accepting FPL corrections to final matches (proposal, not approved)

**Today.** Rule I-1 treats a stored final match as fixed. A run whose history changes one is refused (`changed_final_match`), and the whole update fails until the data agree again. A real correction, such as an assist awarded days later, would therefore block every update.

**Proposal:**
1. **Audit table.** Add a new migration with `player_match_correction`, keyed on (player_id, fixture_id, statistic_code, run_id), which stores the old value, the new value, both run IDs and the time. Rows are never updated or deleted.
2. **Accept the correction.** For an otherwise valid run, a changed final value becomes a warning, `corrected_final_match`. The new value is written to `player_match`, and the old value goes to the audit table in the same transaction. Only statistics may change this way. A change of key, club or fixture is still refused.
3. **Limits.** A run with more than a set number of corrected values (for example 50) is still refused as suspicious, so a broken response cannot rewrite history.
4. **Flags.** Each corrected match is visible: the run log counts corrections, and `ml.data` reports them. Model results record the dataset version, so a model trained before a correction is known to be stale.
5. **Validate again.** `python -m ml.data` runs after any run with corrections. The totals check must still pass against the new bootstrap.

**Tests.** A synthetic correction is accepted and audited. A key change is refused. A run over the limit is refused. Two corrections of the same value keep both audit rows.

**Not affected:** V1's reviewed lists are fixed to dataset 3 and are not recomputed.
