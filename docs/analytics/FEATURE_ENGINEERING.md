# PL-Dashboard
## Feature Engineering

**Version:** 0.1  
**Status:** Draft, for review  
**Related Documents:** ROADMAP.md (7.2), EDA_REPORT.md (v0.1.1), ANALYTICAL_FEASIBILITY.md (v0.2, sections 2, 4, 8 and 9), DATA_DICTIONARY.md, REQUIREMENTS.md (FR-16, FR-22, FR-27 to FR-29, NFR-27 to NFR-31)  
**Phase:** 5.2 — Feature Engineering

---

# 1. Scope and how to reproduce it

This document defines the candidate comparison features and the evidence behind them. It ends with **candidate feature sets for each position and one proposed baseline**, which are carried into Phase 5.3. **The final selection is made in 5.3, from experiments** (approved scope, 2026-12-17). This follows ANALYTICAL_FEASIBILITY recommendation 9.8: the expert-reviewed comparison set comes before any configuration is fixed.

**Approved starting points for 5.2 (2026-12-17):**
- Candidate sets start from ANALYTICAL_FEASIBILITY recommendation 9.4's exclusions, and the effect of including them is shown (set B3).
- Everything is evaluated at two **descriptive** minutes levels, 450+ and 900+. **Neither is an FR-28 threshold.**

**Not decided here:**
- the final feature set;
- weights (FR-27);
- the normalisation method;
- the minimum-minutes rule;
- shrinkage;
- the match window;
- any similarity configuration.

Section 9 maps the evidence to the open decisions.

| Item | Value |
|---|---|
| Command | `uv run python -m analysis.features` (code in `analysis/features/`) |
| Dataset read | **Version 3** (2026/27, final gameweeks 1–15), read-only through the temporary `analysis/eda/source.py` |
| Configuration | `analysis/features/config.py`, recorded in full in the manifest; seed **20261217** |
| Outputs | 14 tables in `data/analysis/features/dataset-3/` (git-ignored, BR-11), with `manifest.json` |
| Output digest | `c8267c7559f66ae91ecc5d95a55b7d089697b4690892edb68e05599c303e5c6c` (identical on repeated runs; timestamps not hashed) |

**Conventions:**
- Per-90 values follow EDA_REPORT and AC-027: undefined for zero minutes, never zero.
- Reliability is the odd/even split-half Spearman ρ with a 95% bootstrap interval (EDA_REPORT 3.3). Players need 270+ minutes in each half and, at 900+, 900+ minutes in the season.
- "Recommendation 9.N" means item N of the numbered list in ANALYTICAL_FEASIBILITY section 9.
- No player names or IDs appear in this document.

---

# 2. Positional comparison groups

The groups are **the four FPL positions (GKP, DEF, MID, FWD), as FR-22 requires.** Every evaluation here is within one position. Pooling positions was tested in ANALYTICAL_FEASIBILITY E9 and is not revisited. Role clustering within a position is Phase 5.5 (optional).

| Position | Players | No minutes | With minutes below 450 | **450+** | With minutes below 900 | **900+** |
|---|---|---|---|---|---|---|
| GKP | 77 | 51 | 5 | **21** | 6 | **20** |
| DEF | 223 | 60 | 61 | **102** | 98 | **65** |
| MID | 303 | 79 | 96 | **128** | 169 | **55** |
| FWD | 80 | 26 | 29 | **25** | 41 | **13** |

- **At 900+, the FWD pool is 13 and the GKP pool 20.** Reliability and correlation estimates for FWD at 900+ rest on 13 players and should be read as indicative only.
- **Players below a level keep their directory profile (FR-29).** The levels only describe who has a comparison profile at that point.

---

# 3. Which statistics are suitable

Each of the 26 statistics is classified by **source** and **role**, transcribed from ANALYTICAL_FEASIBILITY 2.1 and 2.2. A data check then marks it "rare in this position" at each level when more than **80%** of players have a zero season total. That cut-off is a recorded classification aid, not a selection decision.

| Role | Statistics | Treatment in the candidate sets |
|---|---|---|
| **Individual output** | `goals_scored`, `expected_goals`, `assists`, `expected_assists`, `tackles`, `clearances_blocks_interceptions`, `recoveries`, `saves` (plus `penalties_saved` and `penalties_missed`, which are rare everywhere) | **Baseline (B0)** where not rare |
| **FPL indices** | `threat`, `creativity` | Variant **B1** (open decision 2) |
| **Team defence** | `goals_conceded`, `expected_goals_conceded`, `clean_sheets` | Variant **B2** (ANALYTICAL_FEASIBILITY recommendation 9.5) |
| **FPL scoring and composites** | `bonus`, `bps`, `influence`, `ict_index` | Excluded by recommendation 9.4; included in **B3** |
| **Derived** | `expected_goal_involvements` (= xG + xA), `defensive_contribution` (a sum of components) | Excluded by recommendation 9.4; included in **B3** |
| **Playing time** | `minutes`, `starts` | **Context, never a feature:** `minutes` is the denominator, and `starts` per 90 is near-constant (section 4) |
| **Discipline** | `yellow_cards`, `red_cards`, `own_goals` | **Context, never a feature** (ANALYTICAL_FEASIBILITY 2.1, 2.2) |

**Rare in a position at 450+:**
- **Every position:** `penalties_missed`, `own_goals`, `red_cards` (the last two are context in any case).
- **GKP:** `goals_scored`, `expected_goals`, `assists`, `threat`, `tackles` (81% zero), `defensive_contribution`, `penalties_saved` (90.5% zero).
- **DEF, MID and FWD:** `saves`, `penalties_saved`.

GKP `tackles` is exactly 80% zero at 900+, so the strict "more than 80%" rule no longer marks it rare, so it enters the GKP sets there. **That makes the GKP set depend on the level.**

---

# 4. Is per-90 justified?

| Statistic group | Per-90 is | Evidence |
|---|---|---|
| Individual output counts and modelled xG and xA | **Justified:** rate of output per 90 minutes on the pitch (AC-027) | Additive per match (`statistic.is_additive`) |
| Team defence (`goals_conceded`, `expected_goals_conceded`) | **A team rate while on the pitch**, not an individual rate | Medians are almost equal across positions (EDA_REPORT 3.2) |
| `clean_sheets` | **Biased by playing pattern:** FPL only awards it at 60+ minutes, so substitute minutes add minutes but never clean sheets | Its per-90 association with substitute minutes is weak at 450+ (ρ −0.25 to −0.01), but the rule makes the bias structural |
| `starts` | **Not informative:** per 90 it measures the share of starts | Median 1.00–1.08 per 90; SD 0.005 (GKP) to 0.11 |

**The start/substitute mix** (EDA_REPORT section 5 found higher per-90 rates in substitute appearances):
- **At the comparison levels, substitute minutes are a small share.** The median player's share of minutes from substitute appearances is 0–7% at 450+ (outfield 90th percentile 12–20%) and 0–2% at 900+.
- **DEF and MID:** a player's substitute share is weakly associated with their per-90 values. |ρ| ≤ 0.30 for every statistic at 450+ (largest: DEF CBI −0.30, DEF `creativity` +0.25).
- **FWD:** forwards with more substitute minutes have **lower** goal and xG rates. ρ is −0.49 and −0.38 at 450+, and −0.65 and −0.70 at 900+ (but n = 13). This is the opposite of EDA's pooled match-level result, which compares appearances, not players. Both can hold: substitute appearances can be high-rate while players who are mostly substitutes are lower-rate forwards. That is an inference, not tested here.
- **Option evaluated, not applied: per-90 from starts only.** Split-half reliability changes little for DEF (−0.06 to +0.05; median +0.005) and MID (−0.11 to +0.08; median −0.002). Examples: DEF CBI 0.77 → 0.79, MID xG 0.68 → 0.69, MID `tackles` 0.47 → 0.40. GKP is unchanged, since goalkeepers almost never come on as substitutes. For FWD (n = 18–21) it moves both ways, −0.34 to +0.17 (xG 0.27 → 0.41; `creativity` −0.08 → −0.36; recoveries 0.40 → 0.23). **There is no consistent gain,** and it would discard substitute minutes.

---

# 5. Candidate feature sets

The sets are built by rule, with no tuning on results. **B0 is the proposed baseline**; B1–B3 are variants carried into 5.3.

| Set | Definition |
|---|---|
| **B0** | Individual output statistics (measured or modelled; recommendation 9.2), minus the recommendation 9.4 exclusions, minus statistics rare in the position |
| **B1** | B0 plus `threat` and `creativity` where not rare (open decision 2) |
| **B2** | B0 plus team-defence statistics where not rare (open decision 1; recommendation 9.5) |
| **B3** | B0 plus the recommendation 9.4 exclusions where not rare: what changes if they are included |

| Position | B0 (proposed baseline) | B1 adds | B2 adds | B3 adds |
|---|---|---|---|---|
| **DEF**, **MID**, **FWD** | `goals_scored`, `assists`, `expected_goals`, `expected_assists`, `tackles`, `clearances_blocks_interceptions`, `recoveries` (7) | `threat`, `creativity` | `clean_sheets`, `goals_conceded`, `expected_goals_conceded` | `bonus`, `bps`, `influence`, `ict_index`, `defensive_contribution`, `expected_goal_involvements` |
| **GKP** | `saves`, `clearances_blocks_interceptions`, `recoveries`, `expected_assists` (4); plus `tackles` at 900+ (5) | `creativity` | `clean_sheets`, `goals_conceded`, `expected_goals_conceded` | `bonus`, `bps`, `influence`, `ict_index`, `expected_goal_involvements` |

## 5.1 Reliability of the candidates (split-half ρ, 95% interval)

**At 450+** (n = GKP 20, DEF 91, MID 97, FWD 21):

| Feature | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| `goals_scored` | rare | −0.11 [−0.25, 0.07] | 0.22 [0.03, 0.40] | 0.17 [−0.30, 0.60] |
| `assists` | rare | 0.10 [−0.14, 0.34] | 0.13 [−0.08, 0.33] | 0.31 [−0.19, 0.69] |
| `expected_goals` | rare | 0.12 [−0.09, 0.33] | **0.68** [0.55, 0.78] | 0.27 [−0.15, 0.62] |
| `expected_assists` | 0.44 [0.05, 0.78] | 0.31 [0.10, 0.52] | **0.54** [0.35, 0.67] | −0.03 [−0.45, 0.44] |
| `tackles` | rare | **0.59** [0.43, 0.71] | 0.47 [0.30, 0.62] | **0.53** [0.13, 0.83] |
| `clearances_blocks_interceptions` | 0.03 [−0.36, 0.44] | **0.77** [0.68, 0.83] | **0.64** [0.51, 0.74] | 0.40 [−0.11, 0.78] |
| `recoveries` | 0.45 [−0.05, 0.82] | 0.19 [−0.03, 0.40] | **0.63** [0.49, 0.75] | 0.40 [−0.13, 0.75] |
| `saves` | 0.37 [−0.14, 0.70] | — | — | — |
| `threat` (B1) | — | 0.18 [−0.04, 0.38] | **0.76** [0.66, 0.82] | 0.28 [−0.24, 0.69] |
| `creativity` (B1) | 0.21 [−0.27, 0.69] | **0.68** [0.55, 0.80] | **0.67** [0.53, 0.77] | −0.08 [−0.58, 0.40] |

**Weakly reliable B0 members (interval includes 0 at 450+):**
- DEF `goals_scored`, `assists`, `expected_goals` and `recoveries`;
- MID `assists`;
- GKP `clearances_blocks_interceptions` (0.03), `recoveries` and `saves`;
- **every FWD member except `tackles`.**

Results at 900+ are in `reliability_candidates`. They are similar for DEF and MID and too uncertain for FWD (n = 13).

**Implication for 5.3** (evidence, not a decision): B0 is the same seven statistics for DEF, MID and FWD, but whether each statistic carries a consistent signal differs by position. That is the case ANALYTICAL_FEASIBILITY recommendation 9.3 anticipated (choose features per position on reliability). 5.3 can test B0 against reliability-filtered subsets.

## 5.2 Redundancy

The table counts pairs with |r| > 0.8 between per-90 values within each set:

| Set | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| **B0** | 0 / 0 | 0 / 0 | 0 / **1** | 0 / 0 |
| B1 | 0 / 0 | 1 / 2 | 2 / 3 | 0 / 1 |
| B2 | 2 / 2 | 2 / 2 | 0 / 2 | 0 / 1 |
| B3 | 5 / 5 | 2 / 3 | 4 / 8 | **12 / 13** |

Each cell is 450+ / 900+.

- **B0 is nearly free of redundancy.** The only pair is MID `goals_scored`–`expected_goals` at 900+ (r 0.83), where xG is the more reliable member (ρ 0.66 against 0.30).
- **B1:** `creativity` overlaps `expected_assists`, at r 0.84 for DEF and 0.87 for MID. `creativity` is the more reliable member (DEF 0.68 against 0.31; MID 0.67 against 0.54). `threat` overlaps `expected_goals` for MID (r 0.83; ρ 0.76 against 0.68).
- **B2:** the team-defence statistics duplicate each other: `clean_sheets`–`goals_conceded`, and `goals_conceded`–`expected_goals_conceded`.
- **B3 confirms recommendation 9.4.** The excluded statistics add 2–13 strongly correlated pairs. For FWD, `goals_scored` correlates at r 0.85–0.92 with `bonus`, `bps`, `influence` and `ict_index`. Including them mostly duplicates existing signal.
- The full pair list, with each member's reliability and which one is more reliable, is in `redundancy_pairs`.

---

# 6. Normalisation methods compared (not chosen)

Four methods are computed within position and level on every candidate set:
- **z-score:** mean and SD;
- **min-max:** scaled to 0–1;
- **robust:** median and IQR;
- **percentile:** rank within position.

All four are monotonic for each feature, so **a player's order within a feature, and the split-half reliability, are the same under all four.** What differs is how the features combine.

B0 at 450+ (900+ in brackets where it differs materially):

| Method | Largest variance share | Effective features | Largest one-player leverage | Largest value | Undefined |
|---|---|---|---|---|---|
| **z-score** | equal (1/k) | k | GKP 0.68 (FWD 0.63 at 900+); DEF 0.23; MID 0.16 | 2.9–4.8 (unbounded) | when SD = 0 |
| **min-max** | 0.17–0.30 | 0.89–0.98 × k (0.89–0.97 at 900+) | same as z-score | 1 | when range = 0 |
| **robust** | 0.19–0.31 (0.24–0.32 at 900+) | 0.94–0.97 × k (0.78–0.84 at 900+) | same as z-score | 2.4–5.2 (up to 5.7 at 900+; unbounded) | **when IQR = 0:** GKP `tackles` at 900+ |
| **percentile** | 0.14–0.25 (about 1/k) | 0.95–1.00 × k | **0.02–0.14 (up to 0.25 at 900+)** | 1 | when constant |

Properties measured on the data:
1. **Leverage.** z-score, min-max and robust are linear rescalings, so a single extreme player's share of a feature's variation is **identical** under all three. It reaches 0.68 for GKP, where one goalkeeper holds about two-thirds of a feature's variation, and 0.63 for FWD at 900+. **Only percentile ranks reduce it.**
2. **Dominance.** z-score gives each feature exactly equal variance by construction. Min-max and robust do not: a feature with a long tail (min-max) or a narrow IQR (robust) takes a larger share. One example is DEF `goals_scored` with 24% under min-max, against 1/7 = 14% for equal shares.
3. **Zero inflation.** Robust scaling is undefined when more than half of a group's values are tied (IQR = 0), as for GKP `tackles` at 900+. Percentile ranks turn tied zeros into one shared mid-rank. DEF `goals_scored` is zero for 65% of defenders at 450+, so percentiles would make those defenders identical on that feature.
4. **Magnitude.** Percentile ranks discard how far apart players are. z-score and robust keep relative distances but are unbounded. Min-max keeps distances, but one extreme player compresses everyone else.

Which property matters depends on the distance measure and on explainability (FR-26, NFR-28), which are 5.3 decisions. **No method is selected here.**

---

# 7. Missing values and low minutes

| Situation | Handling in the feature definitions |
|---|---|
| No minutes this season (216 players) | **No profile:** per-90 is undefined, never zero. The player is still in the directory (FR-29). |
| Minutes below a level | Profile exists but is noisy (EDA_REPORT section 5). Whether such players are eligible is FR-28 (open decision 5). |
| Statistic not recorded in a past season | NULL, never zero (migration 0003). **Past seasons are not used in any feature** (open decision 7). Note EDA_REPORT section 6 on `bps` before 2013/14. |
| Zero-minute match rows | Carry no values (EDA_REPORT section 6). They don't affect any feature. |

**Shrinkage (open decision 6), evaluated as an option, not applied.**

A player's per-90 rate is pulled toward the position's pooled rate with a prior of *k* minutes (*k* = 90, 270 or 450):

`shrunk = (total + rate_position × k / 90) / (minutes + k) × 90`

- **Reordering:** at 450+, it barely reorders players. The median Spearman correlation between raw and shrunk values is 0.98–1.00 for every position and *k*. The exceptions are zero-inflated features: GKP `tackles` drops to 0.78 and DEF `goals_scored` to 0.85.
- **Apparent reliability gains are an artefact.** Split-half ρ jumps only for zero-inflated features, and only from *k* = 0 to *k* = 90, then stays flat:
  - DEF `goals_scored` −0.12 → 0.13;
  - DEF `assists` 0.10 → 0.28;
  - GKP `tackles` 0.37 → 0.51.

  Shrinkage turns tied zeros into different small values that depend on minutes, so it breaks ties, not noise. For DEF, MID and GKP non-zero-inflated features the change is within ±0.035. FWD (n = 21) moves by up to 0.17 in both directions:
  - `assists` 0.31 → 0.48;
  - `expected_assists` −0.03 → −0.13;
  - CBI 0.40 → 0.47.

  For FWD the sample is too small to separate a gain from noise.
- **Conclusion:** no genuine reliability gain at gameweek 15. This matches ANALYTICAL_FEASIBILITY E5.

---

# 8. Feature definitions

Every candidate feature follows one formula:

`<statistic>_per90 = sum(<statistic>) ÷ sum(minutes) × 90` over the player's season-to-date match rows

- **Missing values:** undefined when minutes = 0.
- **Rows used:** current season only.
- **Units:** the statistic's unit per 90 minutes.

| Feature | Source | Role | First recorded season (migration 0003) | In B0 for | In sets |
|---|---|---|---|---|---|
| `goals_scored_per90` | Measured | Individual output | 2006/07 | DEF, MID, FWD | B0–B3 |
| `assists_per90` | FPL rule | Individual output | 2006/07 | DEF, MID, FWD | B0–B3 |
| `expected_goals_per90` | Model | Individual output | 2022/23 | DEF, MID, FWD | B0–B3 |
| `expected_assists_per90` | Model | Individual output | 2022/23 | all | B0–B3 |
| `tackles_per90` | Measured | Individual output | 2025/26 | DEF, MID, FWD (GKP at 900+) | B0–B3 |
| `clearances_blocks_interceptions_per90` | Measured | Individual output | 2025/26 | all | B0–B3 |
| `recoveries_per90` | Measured | Individual output | 2025/26 | all | B0–B3 |
| `saves_per90` | Measured | Individual output | 2006/07 | GKP | B0–B3 |
| `threat_per90` | FPL | FPL index | 2016/17 | — | B1 |
| `creativity_per90` | FPL | FPL index | 2016/17 | — | B1 |
| `goals_conceded_per90` | Measured | Team defence | 2006/07 | — | B2 |
| `expected_goals_conceded_per90` | Model | Team defence | 2022/23 | — | B2 |
| `clean_sheets_per90` | FPL rule | Team defence | 2006/07 | — | B2 |
| `bonus_per90`, `bps_per90`, `influence_per90`, `ict_index_per90` | FPL | FPL scoring | 2006/07 (`bps`: see EDA_REPORT 6), 2016/17 | — | B3 |
| `defensive_contribution_per90` | FPL rule | Derived | 2024/25 | — | B3 |
| `expected_goal_involvements_per90` | Model | Derived | 2022/23 | — | B3 |

The table is generated as `feature_definitions` with the run.

**The 2025/26 start of the defensive statistics** means no past-season profile with the B0 defensive features exists before 2025/26. That is relevant if open decision 7 is ever revisited.

---

# 9. Evidence for the open decisions (none decided here)

| ANALYTICAL_FEASIBILITY section 8 decision | Evidence from 5.2 |
|---|---|
| 1 Feature set per position | B0 is the proposed baseline. B0's reliability differs by position (5.1): it is weak for most FWD features, and for DEF goals, assists, xG and recoveries. |
| 2 FPL indices | `creativity` is more reliable than `expected_assists` for DEF and MID, and `threat` more reliable than `expected_goals` for MID (5.2). Both are opaque. |
| 3 Weighting | Normalisation alone changes effective weights: min-max and robust give some features 0.24–0.32 of total variance (6). |
| 4 Distance measure | The leverage and zero-inflation properties (6) interact with the measure. |
| 5 Minimum minutes | At 900+, pools shrink to FWD 13 and GKP 20 (2), and the GKP set changes with the level (3). |
| 6 Sample-size handling | Shrinkage shows no genuine gain; apparent gains are tie-breaking (7). |
| 7 Historical data | Defensive features only exist from 2025/26 (8). |
| 8 Match window | Not analysed. |
| 9 Abstention thresholds | Weak FWD reliability (5.1); 216 players have no profile (7). |
| 10 Percentile minimum pool | Unchanged. |
| 11 Role clustering | Phase 5.5. |
| 12 Release evaluation timing | All evidence is from gameweek 15. |

**Carried into 5.3:**
- B0 as the proposed baseline, and B1–B3 as variants;
- the four normalisation methods;
- per-90 on all minutes (the starts-only option showed no consistent gain).

The expert-reviewed comparison set (AC-122, recommendation 9.8) is still to be built before any configuration is fixed.

---

# 10. Limitations

1. **Gameweek 15 only.** Reliability values are lower bounds, and FWD and GKP pools are small, especially at 900+ (13 and 20).
2. **The cut-offs are recorded conventions:** the 80% "rare" rule and the 0.8 correlation threshold. Different values would change the borderline cases, such as GKP `tackles`.
3. **Source and role classifications are transcribed** from ANALYTICAL_FEASIBILITY, not re-derived.
4. **Season-to-date only.** Club changes are not handled (ANALYTICAL_FEASIBILITY 4.6).
5. **Feature-space properties, not similarity results.** No distances between players, matches or rankings were computed. Those are 5.3 experiments.
6. **Database access is temporary** (`analysis/eda/source.py`) until C4's read interface exists.

---

# 11. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First version, from the Phase 5.2 run on dataset 3 (gameweeks 1–15) |

---

**End of FEATURE_ENGINEERING v0.1**
