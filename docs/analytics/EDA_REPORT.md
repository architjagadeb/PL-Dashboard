# PL-Dashboard
## Exploratory Data Analysis Report

**Version:** 0.1.1  
**Status:** Draft, for review  
**Related Documents:** ROADMAP.md (7.1), ANALYTICAL_FEASIBILITY.md (v0.2, E1–E10, section 8), DATA_DICTIONARY.md, SQL_QUERIES.md (Q-03, Q-05), REQUIREMENTS.md (FR-16, FR-28, NFR-27 to NFR-31)  
**Phase:** 5.1 — Exploratory Data Analysis

---

# 1. Scope and how to reproduce it

This report describes the stored V1 data. It **builds on ANALYTICAL_FEASIBILITY E1–E3** by rerunning them against the database. It adds outliers, playing-time effects, distributions by position and missing values.

**It decides nothing.** It does not select features, weights, normalisation, a minutes threshold (FR-28), a distance measure or any similarity configuration. Those remain the open decisions of ANALYTICAL_FEASIBILITY section 8; section 8 below lists the evidence this report adds to each. **E4–E10** test similarity stability and sensitivity, so they belong to Phase 5.3 and 5.4 and are not rerun here.

| Item | Value |
|---|---|
| Command | `uv run python -m analysis.eda` (code in `analysis/eda/`, one module per task) |
| Dataset read | **Version 3**, the current dataset (`current_dataset`), finished 2026-12-17T11:18:12Z |
| Season and boundary | 2026/27, final gameweeks **1–15** |
| Population | All 683 players with a 2026/27 season row, active or not, as in E1 |
| Configuration | `analysis/eda/config.py`, recorded in full in the run manifest; seed **20261217** for the bootstrap |
| Outputs | 23 tables in `data/analysis/eda/dataset-3/` (git-ignored: per-player values, BR-11), with `manifest.json` |
| Output digest | `527ca7f74d934b8419fa4bb6be5d7fb2f76d4b20f3a25915c73cd2a2d95bc616` (SHA-256 of the table hashes; identical on repeated runs) |
| Environment | Python 3.14.2, NumPy 2.5.5, pandas 3.1.2, SQLite 3.50.4 |

**Conventions:**
- Per-90 = statistic ÷ minutes × 90 (AC-027). Players with no minutes have no per-90 value. Their values are undefined, never zero.
- Minutes bands (1, 90, 270, 450, 900) are **descriptive strata only**, taken from E1. 450+ is used where E2 and E3 were published at it, for comparison.
- The database is read **read-only** through `analysis/eda/source.py`, a temporary module until C4's read interface exists.
- No player names are read or reported. Results are population-level, by position.

---

# 2. Reruns of E1–E3 against the stored data

The published figures came from the archive run of 2026-12-16. The stored dataset 3 comes from the run of 2026-12-17. Both cover the same final gameweeks 1–15, and match rows are write-once (I-1).

| Experiment | Result | Detail |
|---|---|---|
| **E1** pool sizes | **Identical** in all 20 cells | GKP 77 / 26 / 25 / 21 / 20; DEF 223 / 163 / 148 / 102 / 65; MID 303 / 224 / 185 / 128 / 55; FWD 80 / 54 / 40 / 25 / 13 (players / 1+ / 90+ / 450+ / 900+) |
| **E2** zero shares at 450+ | **Identical** in all 64 published cells | — |
| **E2** split-half ρ | **Agree within 0.005** in all 71 comparable cells; samples identical (20 / 91 / 97 / 21) | Differences are rounding |
| **E3** strong pairs | **All 22 published pairs reproduce** within 0.005 | See below for pairs not published |

**Discrepancies found and investigated:**

1. **GKP `expected_goal_involvements` reliability: published "—", rerun ρ = 0.31 (95% interval −0.15 to 0.64).**
   - "—" is defined as "could not be calculated, because nearly all values are zero". That isn't the case: 10 of 20 goalkeepers have a non-zero value in the odd half and 12 in the even half.
   - The value is almost identical to `expected_assists` (published 0.44, rerun 0.44). One goalkeeper's single expected goal in the even half makes the difference.
   - The published "—" is therefore inconsistent with its own rule. The E2 scripts were not kept, so the cause cannot be confirmed.
   - It changes no conclusion, because xGI is excluded as a derived statistic.
2. **`expected_goal_involvements` equals xG + xA in 9,943 of 9,950 match rows, not "exactly".**
   - In the other 7 rows (DEF, MID and FWD) it is **exactly 0.01 lower**. This is consistent with xGI being rounded from unrounded components.
   - The redundancy conclusion (ANALYTICAL_FEASIBILITY 2.1 and 2.2) stands. The word "exactly" is slightly overstated.
3. **E3 did not list every pair above |r| 0.8.** 15 further pairs exceed it. The three groups below overlap by one pair, FWD `expected_goals`–xGI, which is both a FWD pair and an xGI pair:
   - **7 for FWD:** covered by the published "and others". Six of them do not involve xGI.
   - **6 involving xGI:** DEF 1, FWD 1, GKP 1 and MID 3. They follow from xGI's definition.
   - **3 team-defence pairs:** `clean_sheets` with `goals_conceded` for GKP (−0.87) and DEF (−0.83), and `clean_sheets` with `bps` for DEF (0.84). Section 2.1 describes these only in words.

   None contradicts the published findings.

---

# 3. Distributions by position

## 3.1 Playing time

| Position | Players | With minutes | Median minutes (of those) | Median share of available minutes (all players) | Share with no minutes |
|---|---|---|---|---|---|
| GKP | 77 | 26 | 1,350 | 0.00 | 66% |
| DEF | 223 | 163 | 695 | 0.27 | 27% |
| MID | 303 | 224 | 520 | 0.25 | 26% |
| FWD | 80 | 54 | 401 | 0.08 | 32% |

- "Available minutes" means the player's match rows × 90, which covers every club fixture since joining.
- **Goalkeeping is all-or-nothing.** Of the 26 goalkeepers with minutes, more than half played every minute (median 1,350), and only 2 of 302 goalkeeper appearances were as a substitute.
- **Outfield minutes are spread across the whole range.** The quartiles of minutes among players with minutes are 265 / 695 / 1,110 (DEF), 192 / 520 / 878 (MID) and 92 / 401 / 837 (FWD).
- **Overall, 216 of 683 players (32%) have no minutes,** so they have no per-90 profile. 7 inactive players do have minutes.

## 3.2 Per-90 values (450+ minutes)

- **Zero inflation:** at 450+, the following have a zero season total for more than half of each group's players:
  - GKP: 11 statistics;
  - DEF: 7, including `goals_scored` and `assists`;
  - MID: 5;
  - FWD: 5.

  Every group includes the rare events (`own_goals`, `penalties_missed`, `red_cards`) and the position-specific ones (`saves` outside GKP, `penalties_saved`). Their distributions are a spike at zero plus a thin tail.
- **Skewness** above 2 at 450+ is limited to:
  - rare events in every group;
  - DEF `assists`;
  - most GKP attacking statistics, which are near-zero.

  **The measured and modelled continuous statistics are moderately skewed or close to symmetric.** For example: xG 1.5 (DEF), 0.8 (MID), −0.2 (FWD); CBI 0.2 (DEF), 1.0 (MID); recoveries 0.5–1.0; tackles 0.5–0.6 outfield.
- **Levels differ strongly by position.** Medians per 90 at 450+:

| Statistic | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| `expected_goals` | 0.00 | 0.05 | 0.13 | 0.44 |
| `expected_assists` | 0.00 | 0.05 | 0.12 | 0.05 |
| `tackles` | 0.00 | 1.61 | 1.65 | 0.51 |
| `clearances_blocks_interceptions` | 1.40 | 5.66 | 2.15 | 1.23 |
| `recoveries` | 8.71 | 3.69 | 4.33 | 2.36 |
| `saves` | 2.80 | 0 | 0 | 0 |
| `goals_conceded` | 1.33 | 1.37 | 1.34 | 1.22 |
| `expected_goals_conceded` | 1.50 | 1.49 | 1.51 | 1.39 |

- **The team-defence statistics are almost identical across positions** (medians 1.2–1.5). This fits ANALYTICAL_FEASIBILITY 2.1: they describe the team on the pitch, not the player.

## 3.3 Reliability with uncertainty

The rerun adds a 95% bootstrap interval to E2's split-half ρ: 1,000 resamples of players, seed 20261217.

| Position | Median interval width | Statistics whose interval lies entirely above 0 |
|---|---|---|
| MID | 0.31 | 16 of 22 |
| DEF | 0.38 | 12 of 22 |
| FWD | 0.87 | 2 of 20 (`tackles`, `defensive_contribution`) |
| GKP | 0.84 | 2 of 17 (`expected_assists`, `tackles`) |

- Statistics with a defined ρ: GKP 17, DEF 22, MID 22, FWD 20 (the rest are "—").
- **Six intervals lie entirely below zero:** DEF `own_goals` and `red_cards`; MID `red_cards` and `penalties_missed`; GKP `own_goals` and `penalties_saved`. All are rare events with ρ between −0.08 and −0.01, where nearly all values tie at zero. This is an artefact of the bootstrap on tied data, not evidence of negative reliability.
- **For FWD and GKP, almost no statistic's reliability is distinguishable from zero at gameweek 15.** This strengthens ANALYTICAL_FEASIBILITY recommendation 9.7.
- The GKP `tackles` interval (0.16–1.00) should not be relied on: 81% of those goalkeepers have zero tackles, and the bootstrap is unstable with so many ties.
- **The most reliable MID statistics** have intervals well above zero: `threat` 0.67–0.82, `defensive_contribution` 0.64–0.82, `expected_goals` 0.55–0.78.

---

# 4. Outliers (flagged, never removed)

Two descriptive flags are computed within each position and minutes band: robust z above 3.5 (median and MAD), and values beyond 3 × IQR from the quartiles. **No value is removed or altered.** Flags are recorded in the git-ignored `outlier_flags` table, with internal IDs only.

| Position | Flagged values at 90+ | Flagged at 450+ | At 450+, continuous statistics only* |
|---|---|---|---|
| GKP | 5.3% | 4.0% | 5.2% (11 of 210) |
| DEF | 2.0% | 1.5% | 0.7% (6 of 918) |
| MID | 1.4% | 0.8% | 0.1% (1 of 1,152) |
| FWD | 1.9% | 1.6% | 0% (0 of 225) |

\* `expected_goals`, `expected_assists`, `tackles`, `clearances_blocks_interceptions`, `recoveries`, `threat`, `creativity`, `goals_conceded`, `expected_goals_conceded`, and `saves` for GKP.

- **Most flags at 450+ come from zero-inflated statistics** (`own_goals`, `red_cards`, `starts`). When most values are zero, any non-zero value is "extreme" by robust z. **These flags describe the distribution, not unusual players.** Phase 5.2 should treat zero-inflated statistics separately from flagging.
- **For the continuous statistics at 450+ (footnote above), outfield outliers are rare:** 7 of 2,295 values (DEF 6 of 918, MID 1 of 1,152, FWD 0 of 225). Goalkeepers have the highest rate because their attacking statistics are near-zero with a few exceptions.
- **Low minutes produce outliers.** At 90+, flagged values belong to players with a median of 215–374 minutes (outfield), against 664–806 for unflagged values. At 450+, the gap narrows but remains: 578–914 against 815–1,030.
- **Multi-statistic outliers are uncommon.** At 450+, players flagged on two or more statistics number: DEF 8 of 102, MID 3 of 128, FWD 2 of 25, GKP 7 of 21.

---

# 5. Playing-time effects

**1. Per-90 values are unstable at low minutes (the "funnel").**

The spread of per-90 values for xG, xA, tackles, CBI and recoveries (outfield) is measured against the 900+ band:

| Minutes band | Spread compared with 900+ (median) | Range |
|---|---|---|
| 1–89 | 5.6× | 0.3–31× |
| 270–449 | 1.23× | 0.67–3.6× |
| 450–899 | 1.13× | — |

The largest inflation is in volume statistics at very low minutes. For example, the DEF CBI standard deviation is 45.7 below 90 minutes against 2.4 at 900+. Spread settles from roughly 270 minutes, but this is a description, not an FR-28 threshold.

**2. Substitute appearances have higher per-90 rates.**

Pooled by position (DEF, MID, FWD):
- per-90 rates in substitute appearances are higher than in starts for **74%** of statistics, with a median ratio of 1.26;
- yellow cards per 90 are 1.8–2.5× higher;
- DEF goals per 90 are 2.6× higher.

So a player's per-90 profile partly reflects their **mix of starts and substitute appearances**, not only their play.
- The substitute share of appearances is 1% (GKP), 19% (DEF), 36% (MID) and 43% (FWD).
- Substitute appearances average 17–19 minutes; starts average 79–90.

**3. At 450+, minutes are mostly unrelated to per-90 rates.**

|ρ| is below 0.2 for most statistics. The exceptions are mainly FWD and GKP, which have small pools:

| Group | Statistic | ρ between minutes and per-90 |
|---|---|---|
| FWD | `expected_assists` | +0.44 |
| FWD | `goals_conceded` | −0.45 |
| GKP | `goals_conceded` | −0.48 |
| GKP | `clearances_blocks_interceptions` | −0.36 |

The negative goals-conceded associations suggest that defenders of weaker teams play less, or are rotated out more. That is an inference, not tested here.

---

# 6. Missing values and "not recorded"

| Check | Result |
|---|---|
| NULLs in 2026/27 match rows | **0** in all 26 statistics |
| Players with a season row but no match rows | 0 |
| Players with no minutes (per-90 undefined) | 216 (GKP 51, DEF 60, MID 79, FWD 26) |
| Zero-minute match rows | 5,324, and **none** carries a non-zero value in any statistic |
| Past seasons: "not recorded" values stored as anything but NULL | **0** (520 season-and-statistic cells checked) |
| Past seasons: "recorded" values stored as NULL | **0** |

**New evidence on the provisional availability boundaries (migration 0003, OQ-07):**
- 68 season-and-statistic cells are marked "recorded" but are entirely zero. Almost all are explained by very small samples: before 2013/14 there are only 1–9 past-season rows a season, and rare events can be absent by chance. ANALYTICAL_FEASIBILITY 4.5 already says these dates are not recording start dates.
- **`bps` is the exception.** In 2008/09–2012/13, all 18 past-season rows with minutes have `bps` = 0, while `bonus` (awarded from `bps`) is non-zero in 11 of them. From 2013/14, all 10 rows with minutes have non-zero `bps`.
- **This points to `bps` not being recorded before 2013/14,** whereas 0003 marks it as recorded from 2006/07. Under the current boundary those zeros would be read as real values.
- This is evidence for a possible boundary correction by a later migration. It is not changed here (OQ-07 stays open), and it is inferred from 18 rows.
- `saves` is also zero before 2013/14, but none of those players is currently a goalkeeper, so that is not evidence.

---

# 7. Limitations

1. **One snapshot at gameweek 15.** Pools, reliability and correlations will change as the season goes on. Reliability values are lower bounds (ANALYTICAL_FEASIBILITY section 0). FWD and GKP pools are small (25 and 21 at 450+).
2. **Position is the current FPL position.** Positions are stored per season, but players who moved position within the season can't be seen.
3. **Season-to-date only.** The match window (open decision 8) and club changes (ANALYTICAL_FEASIBILITY 4.6) are not analysed.
4. **The odd/even split** assumes one fixture per gameweek, which held for gameweeks 1–15. Double gameweeks are untested.
5. **The outlier flags are descriptive conventions** (robust z 3.5, 3 × IQR). Other cut-offs would flag different values. Rare events dominate the counts.
6. **The bootstrap intervals** are percentile intervals over players. They are unstable for statistics with many ties (GKP `tackles`).
7. **Database access is temporary.** `analysis/eda/source.py` is to be replaced by C4's read interface. It reads only the current dataset.
8. **Past seasons were checked for missingness only.** They are not used in any distribution here (ANALYTICAL_FEASIBILITY recommendation 9.10).

---

# 8. Evidence for the open decisions (none decided here)

| ANALYTICAL_FEASIBILITY section 8 decision | Evidence added by this report |
|---|---|
| 1 Feature set per position | Zero inflation and skew by position (3.2); reliability intervals (3.3); 15 additional correlated pairs (2) |
| 2 FPL indices | `threat` and `creativity` remain among the most reliable MID statistics, with intervals (3.3) |
| 3 Weighting | Wide FWD and GKP intervals (3.3): differences in reliability are uncertain there |
| 4 Distance measure | Zero-inflated, skewed rare events and position-specific levels (3.2) affect any distance; continuous measured statistics are near-symmetric |
| 5 Minimum minutes (FR-28) | The funnel (section 5, point 1): spread is about 5.6× at 1–89 minutes and about 1.2× at 270–449, relative to 900+ |
| 6 Sample-size handling | Low-minute players dominate the outlier flags (section 4) |
| 7 Historical data | `bps` boundary evidence (6); no other conflicts in the stored "not recorded" values |
| 8 Match window | Not analysed (section 7, limitation 3) |
| 9 Abstention thresholds | 32% of players have no per-90 profile (3.1); wide FWD and GKP intervals (3.3) |
| 10 Percentile minimum pool | Pools unchanged from E1 (2) |
| 11 Role clustering | Not analysed (Phase 5.5) |
| 12 Release evaluation timing | Gameweek 15 intervals show how wide the FWD and GKP uncertainty still is (3.3) |

**Also for Phase 5.2, without deciding anything:**
- The start versus substitute effect (section 5, point 2) is a playing-time dependence that per-90 alone does not remove.
- The zero-inflated statistics need a treatment distinct from outlier handling.

---

# 9. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First version, from the EDA run on dataset 3 (gameweeks 1–15) |
| 0.1.1 | 2026-12-17 | Evidence check against the generated tables: E3 pair groups overlap by one (15 in total); reliability column relabelled "entirely above 0", with the six rare-event intervals below 0 noted; outlier breakdown added. No result changed. |

---

**End of EDA_REPORT v0.1.1**
