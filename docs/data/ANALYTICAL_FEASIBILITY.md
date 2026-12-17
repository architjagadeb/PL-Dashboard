# PL-Dashboard
## Analytical Feasibility — Fantasy Premier League Data

**Version:** 0.2  
**Status:** Draft, for review  
**Related Documents:** DATA_SOURCE_ANALYSIS.md (v0.4), DATA_DICTIONARY.md (v0.3), FPL_ENDPOINT_INVENTORY.md, PRD.md, REQUIREMENTS.md, ROADMAP.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Evidence:** raw archive run `20261216T154842Z` (season 2026-27, gameweeks 1–15). No live API calls were made for this version.

---

# 0. Method and conventions

- **Data.** Per-match `element-summary.history` rows: 9,950 rows, 683 players. Season values are sums of these rows, which equal the `bootstrap-static` totals for every player (DATA_DICTIONARY.md 2.2). Positions are the current `element_type`.
- **Per-90 values.** Calculated as `stat ÷ minutes × 90`.
- **Minutes thresholds.** "450+" means at least 450 minutes.
  - In v0.1, the pool counts were taken as strictly more than the threshold. This changes a few counts by one (section 3.5). No result changes materially.
- **Experiments.** All are research scripts outside the repository, run read-only against the archive.
  - They are deterministic: ties are broken by player ID, and random baselines and bootstraps use fixed seeds.
  - They are not a production implementation. Nothing in this document selects an algorithm, a feature set or weights.
- **Experiment numbers.** Sections cite experiments as E1–E9.

| ID | Experiment |
|---|---|
| E1 | Pool sizes by position and minutes |
| E2 | Per-statistic profile by position: share of zeros, spread, odd/even split-half reliability |
| E3 | Strongly correlated statistic pairs |
| E4 | Replication of the v0.1 stability test |
| E5 | Stability of alternative approaches |
| E6 | Face validity of example queries under alternative approaches |
| E7 | Sensitivity of full-season match lists to feature set, distance, weighting and shrinkage |
| E8 | Sensitivity to the minimum-minutes threshold |
| E9 | Pooling positions together, and `defensive_contribution` by position |
| E10 | Distance between a player's closest and K-th closest match |

**Split-half reliability (E2).** This is how this document measures whether a statistic tells players apart consistently.
- Players with 270+ minutes in both the odd and the even gameweeks.
- Each player's per-90 value in the odd gameweeks is rank-correlated (Spearman ρ) with their value in the even gameweeks.
- A high ρ means the statistic ranks players consistently: it reflects something about the player, not noise.
- With about 7 gameweeks per half, values are lower bounds and will rise as the season goes on.

---

# 1. Executive assessment

**The question:** can we produce statistically meaningful, explainable and reasonably reliable player comparisons with FPL data?

**Answer: yes for the first two; only partly, so far, for the third.**

| Criterion | Assessment | Evidence |
|---|---|---|
| **Meaningful** | **Yes, within limits.** Similarity on per-90 output statistics, within a position, returns plausible matches: wide forwards for a wide forward, central strikers for a striker, attacking full-backs for an attacking full-back. It beats the ICT and random baselines for DEF, MID and GKP. What it measures is **output similarity, not role or style similarity** (section 2.4). | E4, E6 |
| **Explainable** | **Yes, if the feature set avoids FPL composites.** Count and expected statistics can be explained directly. `threat`, `creativity`, `influence`, `ict_index` and `bps` have unpublished formulas, so they can be named but not explained. | Section 2 |
| **Reliable** | **Not yet, at gameweek 15.** Odd/even overlap of match lists is low in absolute terms: DEF 0.10, MID 0.14. It is above the baselines, but most of a player's top 10 changes between halves. For FWD the result can't be distinguished from random. Reliability rises with more minutes (E5). The test needs repeating at season end. | E4, E5 |

**What changed from v0.1:**
- The v0.1 stability results **reproduce exactly** (E4).
- Its face-validity lists reproduce 13 of 15 names (E6).
- New analysis adds four findings:
  1. **Statistic reliability varies widely by position** (E2). Some v0.1 features carry little consistent signal for some positions: `threat` for DEF (ρ 0.18), `creativity` and `expected_assists` for FWD (ρ −0.08, −0.03).
  2. **The choice of approach matters less than the choice of features and minutes threshold.** Stability is about the same across distance, weighting and shrinkage variants (E5). But the match lists themselves change: a fifth to over a third of each list changes with the feature set or distance measure (E7), and up to 41% with the minutes threshold (E8).
  3. **v0.1's 900-minute starting value is in tension with pool size** at mid-season: FWD has 13 players (E1, E8). This is an open decision (section 8), not settled.
  4. **Historical season data cannot be used for similarity features** before 2025/26 for defensive statistics, or before 2022/23 for expected statistics (section 4.5).

**Recommendation for V1** (section 9): keep Similar Player Search, as v0.1 concluded. Present it as an exploratory, position-bound, output-based tool. Base it on statistics that are directly measured or have a published model. Show confidence signals, and evaluate it at season end, before release.

---

# 2. Available statistical features and their usefulness

## 2.1 The 26 statistics

**Columns:**
- **Source:** *Measured* is a counted event. *Model* is an expected-goals model (the source is not published). *FPL* is an FPL calculation with an unpublished formula. *FPL rule* is an FPL-defined count with published scoring rules but its own definitions.
- **Reliability ρ:** split-half Spearman ρ from E2, for GKP / DEF / MID / FWD. "—" means it could not be calculated, because nearly all values are zero.
- **History:** the first season with any non-zero value in `history_past`, from E2 / DATA_DICTIONARY.md section 8. Before that season, the value reads 0.

**Season sample sizes:**
- Per-90 values: 450+ minutes (21 / 102 / 128 / 25).
- Reliability: 20 / 91 / 97 / 21.

| Statistic | Category | Source | Applies to | Reliability ρ (G/D/M/F) | Zeros at 450+ (G/D/M/F) | History from | Distinguishes players? |
|---|---|---|---|---|---|---|---|
| `minutes` | Playing time | Measured | All | — | — | 2008/09 | The denominator for every per-90 value. It is not a similarity feature in itself. |
| `starts` | Playing time | Measured | All | — | — | 2022/23 | Starts per 90 is almost constant at 450+ minutes. Useful for eligibility and context, not for similarity. |
| `goals_scored` | Attacking output | Measured | DEF, MID, FWD | — / −0.11 / 0.22 / 0.17 | 100 / 65 / 36 / 0% | 2008/09 | Weak per half: goals are rare events. Better over a season. `expected_goals` is more consistent. |
| `expected_goals` | Attacking, expected | Model | DEF, MID, FWD | — / 0.12 / **0.68** / 0.27 | 95 / 0 / 0 / 0% | 2022/23 | Strong for MID. Modest for FWD, whose output is similar across the group. |
| `assists` | Creativity output | FPL rule | DEF, MID, FWD | — / 0.10 / 0.13 / 0.31 | 95 / 52 / 27 / 16% | 2009/10 | Weak per half, and FPL's assist definition is broader than official assists. |
| `expected_assists` | Creativity, expected | Model | DEF, MID, FWD | 0.44 / 0.31 / **0.54** / −0.03 | 38 / 0 / 0 / 0% | 2022/23 | Useful for MID and DEF. No consistent signal for FWD at gameweek 15. |
| `expected_goal_involvements` | Expected, combined | Model | DEF, MID, FWD | — / 0.24 / 0.68 / 0.24 | — | 2022/23 | Equals xG + xA exactly. It **adds no information** next to its components. |
| `threat` | FPL index (attacking) | FPL | MID, FWD | — / 0.18 / **0.76** / 0.28 | 95 / 0 / 0 / 0% | 2016/17 | The most consistent MID statistic. Correlated with xG at r = 0.83 for MID (E3). Formula unpublished. |
| `creativity` | FPL index (creativity) | FPL | DEF, MID | 0.21 / **0.68** / **0.67** / −0.08 | 38 / 0 / 0 / 0% | 2016/17 | Consistent for DEF and MID. Correlated with xA (r 0.84 DEF, 0.87 MID). Formula unpublished. |
| `influence` | FPL index | FPL | — | 0.31 / 0.25 / 0.08 / 0.27 | 0% | 2016/17 | Low reliability. Mixes goals, saves and defensive play: r = 0.92 with goals for FWD and 0.97 with saves for GKP. **Not interpretable.** |
| `ict_index` | FPL index | FPL | — | 0.43 / 0.13 / 0.64 / 0.29 | 0% | 2016/17 | A composite of the three above. Equals (I + C + T) ÷ 10 in only 9,540 of 9,950 rows. Reserved as the FR-67 baseline. |
| `tackles` | Defensive output | Measured | DEF, MID, FWD | 0.37 / **0.59** / 0.47 / **0.53** | 81 / 0 / 0 / 4% | 2025/26 | Consistent for DEF and FWD, moderate for MID. |
| `clearances_blocks_interceptions` | Defensive output | Measured | DEF, MID | 0.03 / **0.77** / **0.64** / 0.40 | 0% | 2025/26 | The **most reliable DEF statistic**. Combines three actions, so their mix cannot be separated. |
| `recoveries` | Defensive output | Measured | DEF, MID, (GKP) | 0.45 / 0.19 / **0.63** / 0.40 | 0% | 2025/26 | Reliable for MID, weak for DEF. Goalkeepers record the most (median 8.7 per 90), so for them it means something different: presumably collecting loose balls **[Inferred]**. |
| `defensive_contribution` | FPL rule (defensive) | FPL rule | Within one position only | — / 0.70 / 0.74 / 0.48 | 100 / 0 / 0 / 0% | 2024/25 | Reliable, but **defined differently by position** (DEF: CBI + tackles; MID/FWD: + recoveries; GKP: 0). Duplicates its components: r = 0.95 with CBI for DEF. |
| `saves` | Goalkeeping | Measured | GKP | 0.37 / — / — / — | 0 / 100 / 100 / 100% | 2013/14 | Moderate. Partly depends on how many shots the team allows. |
| `penalties_saved` | Goalkeeping | Measured | GKP | −0.05 | 90% | 2014/15 | Too rare to distinguish players. |
| `goals_conceded` | Team defence (while on the pitch) | Measured | GKP, DEF | 0.37 / 0.51 / 0.33 / 0.16 | 0% | 2008/09 | Mostly reflects the **team**, not the player. Correlated with xGC at r 0.85 for GKP. |
| `expected_goals_conceded` | Team defence, expected | Model | GKP, DEF | 0.34 / 0.43 / 0.22 / 0.41 | 0% | 2022/23 | Also a **team** measure. It separates players of strong and weak sides more than individual skill. |
| `clean_sheets` | Team defence | FPL rule | GKP, DEF | 0.27 / 0.35 / 0.26 / −0.07 | 11–14% | 2010/11 | A team outcome, and only counted at 60+ minutes. Duplicates goals conceded. |
| `own_goals` | Discipline / errors | Measured | — | ≈ 0 | 86–98% | 2016/17 | Too rare. |
| `penalties_missed` | Attacking | Measured | — | ≈ 0 | 92–100% | 2014/15 | Too rare, and depends on being the penalty taker. |
| `yellow_cards` | Discipline | Measured | All | 0.18 / −0.16 / 0.20 / 0.35 | 11–57% | 2009/10 | Low reliability. Context information, not a similarity feature. |
| `red_cards` | Discipline | Measured | — | ≈ 0 | 90–100% | 2013/14 | Too rare. |
| `bonus` | FPL scoring | FPL | — | 0.49 / 0.16 / 0.30 / 0.40 | 4–35% | 2008/09 | Fantasy points awarded from BPS. r = 0.92 with goals for FWD. Not a football statistic. |
| `bps` | FPL scoring | FPL | — | 0.27 / 0.46 / 0.34 / 0.12 | 0% | 2013/14 | FPL's Bonus Points System score. Published rule list, but unpublished weights in practice. Mixes everything. |

**Reading the table:**
- **Rare events can't separate players.** Rare-event statistics (`own_goals`, `penalties_*`, `red_cards`) have no consistent signal.
- **Goals and assists are noisy over half a season.** Their expected counterparts are more consistent: xG ρ 0.68 vs goals 0.22 for MID.
- **The most consistent statistics by position:**
  - DEF: `clearances_blocks_interceptions`, `creativity`, `tackles`, `goals_conceded`.
  - MID: `threat`, `expected_goals`, `creativity`, CBI, `recoveries`.
  - FWD: only `tackles` (0.53) is above 0.45.
  - GKP: all below 0.5.
- **For forwards, almost no statistic separates players consistently at gameweek 15.** This explains the FWD stability result in section 5.

## 2.2 Categories

Groupings for analysis. Section 3 gives position-specific relevance.

| Category | Statistics | Character |
|---|---|---|
| **Attacking output** | `goals_scored`, `expected_goals`, `threat` (FPL), `penalties_missed` | xG is more stable than goals. Threat is reliable for MID but opaque. |
| **Creativity** | `assists`, `expected_assists`, `creativity` (FPL) | xA and creativity are strongly correlated. Assists are noisy. |
| **Defensive output** | `tackles`, `clearances_blocks_interceptions`, `recoveries`, `defensive_contribution` | Measured actions. The only defensive data available. No duels, aerials or pressing. |
| **Team defence** | `goals_conceded`, `expected_goals_conceded`, `clean_sheets` | Team outcomes while the player is on the pitch. They describe the team more than the player. |
| **Goalkeeping** | `saves`, `penalties_saved` (plus the team defence statistics) | Very thin: no shot-stopping quality (post-shot xG), claims or distribution. |
| **Playing time** | `minutes`, `starts` | For eligibility, normalisation and context. |
| **Discipline** | `yellow_cards`, `red_cards`, `own_goals` | Context only. |
| **FPL scoring and composites** | `bonus`, `bps`, `influence`, `ict_index` | Fantasy constructs. Not football statistics. |
| **Redundant** | `expected_goal_involvements` (= xG + xA), `defensive_contribution` (sum of components) | Derived exactly from other statistics. |

## 2.3 Not all statistics are equally informative

Four properties decide how informative a statistic is. They are evidence, not weights.

1. **Reliability:** split-half ρ (E2).
2. **Interpretability:** measured or modelled, versus an FPL composite.
3. **Independence:** whether it duplicates another statistic (E3).
4. **Individual versus team:** team-defence statistics describe the side.

Weighting is an open decision (section 8).

**Strongly correlated pairs** (|r| > 0.8, per 90, 450+ minutes, E3):

| Position | Pairs |
|---|---|
| GKP | xG–threat 1.00 (both near-zero); influence–ict 0.99; influence–saves 0.97; saves–ict 0.97; xGC–goals conceded 0.85; bps–bonus 0.84 |
| DEF | CBI–defensive contribution 0.95; xA–creativity 0.84; bps–goals conceded −0.84; xGC–goals conceded 0.82 |
| MID | xA–creativity 0.87; influence–bps 0.86; creativity–ict 0.84; xG–threat 0.83; bps–ict 0.83; threat–ict 0.82 |
| FWD | influence–bps 0.93; influence–ict 0.93; goals–influence 0.92; goals–bonus 0.92; threat–ict 0.89; goals–bps 0.87; and others |

**Confirmed from v0.1:**
- xG–threat (MID 0.83), xA–creativity (MID 0.87, DEF 0.84);
- `bps` and `influence` correlate with goals for FWD (0.87 and 0.92).

## 2.4 What the statistics can and cannot describe

**Can describe:** how often a player shoots in good positions (xG), creates chances (xA), tackles, makes defensive actions, recovers the ball and saves shots, per 90 minutes. Also their playing time.

**Cannot describe:**
- passing volume, range or progression;
- carrying, dribbling, touches;
- shot volume;
- duels and aerials, pressing;
- where on the pitch actions happen;
- goalkeeping quality beyond saves.

The PRD (7.3) and DATA_SOURCE_ANALYSIS.md section 6.4 record these gaps.

**Similarity on FPL data is therefore similarity of output, not of role or style.**

---

# 3. Position-specific feasibility

## 3.1 Goalkeepers (77 players; 21 with 450+ minutes)

- **Useful:**
  - `saves` (ρ 0.37);
  - `recoveries` (ρ 0.45; presumably collecting loose balls **[Inferred]**);
  - `expected_assists` (ρ 0.44; non-zero for 62%);
  - team defence (`goals_conceded`, `expected_goals_conceded`, ρ 0.34–0.37), with the team-level caveat.
- **Irrelevant:** attacking statistics (95–100% zero); `defensive_contribution` (always 0); `tackles` (81% zero).
- **Misleading:** `influence` and `ict_index` for goalkeepers are mostly saves (r 0.97).
- **Feasibility: weak.**
  - 20 goalkeepers are regular starters, so a goalkeeper is compared with the same small group.
  - There is nothing about shot-stopping quality, claims or distribution.
  - The model beats random at K = 5 (0.24 vs 0.16, E4), but the confidence interval is wide (0.18–0.32).

## 3.2 Defenders (223 players; 102 with 450+ minutes)

- **Useful:**
  - `clearances_blocks_interceptions` (0.77), `creativity` (0.68), `tackles` (0.59), `goals_conceded` (0.51);
  - `expected_goals_conceded` (0.43) as team context;
  - `expected_assists` (0.31).
- **Weak:**
  - `threat` (0.18), `expected_goals` (0.12) and `goals_scored` (−0.11): defenders rarely score, so these vary little;
  - `recoveries` (0.19).
- **Misleading:** `defensive_contribution` duplicates CBI + tackles.
- **Feasibility: moderate.**
  - The largest DEF pool supports a top-10.
  - Output data partly separates attacking full-backs from centre-backs: De Cuyper's matches are attacking full-backs (E6).
  - Stability is above baselines, but low in absolute terms (0.10).

## 3.3 Midfielders (303 players; 128 with 450+ minutes)

- **Useful (the strongest of any position):** `threat` (0.76), `expected_goals` (0.68), `creativity` (0.67), CBI (0.64), `recoveries` (0.63), `expected_assists` (0.54), `tackles` (0.47).
- **Weak:** `goals_scored` (0.22), `assists` (0.13), team defence (0.22–0.33).
- **Feasibility: the best of the four positions.**
  - MID mixes wingers, number 10s, central and holding midfielders. Output statistics separate attacking from defensive midfielders well.
  - Stability: 0.14 vs 0.08 ICT and 0.06 random (E4).
  - Mbeumo's matches are wide forwards and attacking midfielders (E6).

## 3.4 Forwards (80 players; 25 with 450+ minutes)

- **Useful:** `tackles` (0.53), `defensive_contribution` (0.48), CBI and `recoveries` (0.40), `assists` (0.31), `threat` and `expected_goals` (0.27–0.28).
- **No consistent signal at gameweek 15:** `expected_assists` (−0.03), `creativity` (−0.08).
- **Feasibility: weakest of the outfield positions at present.**
  - The pool is small (25 with 450+, 21 in the stability test).
  - Forwards differ less in output than midfielders do.
  - At K = 5 the model (0.15) cannot be distinguished from random (0.16) or ICT (0.15), with a confidence interval of 0.11–0.18 (E4).
  - Face validity is good: Haaland's matches are central strikers (E6). The result may still be stable at season end, but there is no evidence yet.
- **FPL classification:** some wide players are listed as forwards and some forwards as midfielders. "FPL position" is not a role.

## 3.5 Pool sizes by position (E1)

| Position | Players | 1+ minutes | 90+ | 450+ | 900+ |
|---|---|---|---|---|---|
| GKP | 77 | 26 | 25 | 21 | 20 |
| DEF | 223 | 163 | 148 | 102 | 65 |
| MID | 303 | 224 | 185 | 128 | 55 |
| FWD | 80 | 54 | 40 | 25 | 13 |

**Change from v0.1:** v0.1 listed GKP 23 / 20 / 19, DEF 101 and MID 127. It counted players strictly above the threshold; the column labels said "+". Pools grow through the season, most of all at 900+.

**Percentile resolution** (FR-17, retained from v0.1): with 450+ minutes, one player equals:

| Position | Percentile points per player |
|---|---|
| MID | 0.8 |
| DEF | 1.0 |
| FWD | 4.0 |
| GKP | 4.8 |

## 3.6 Cross-position comparison

- **E9 pooled all outfield players** (450+, the v0.1 outfield features). A player's top 10 is 74–77% the same FPL position.
  - The output data does largely separate the positions.
  - But a quarter of matches cross positions. Almost all are between neighbouring positions: 516 DEF–MID and 101 MID–FWD pairs, against 6 DEF–FWD pairs.
- **Cross-position comparison is meaningful only for statistics that mean the same thing across positions:** per-90 xG, xA, tackles, CBI.
- **It is misleading for:**
  - `defensive_contribution`: median per 90 is DEF 7.6, MID 8.2, FWD 3.8, partly because of the formula;
  - team-defence statistics;
  - percentiles, which are calculated within a position.
- **Comparing goalkeepers with outfield players is not meaningful.**
- FR-22 and BR-05 already require position-aware comparison. E9 shows that a single pool across positions would not be absurd, but it would mix incomparable statistics.

## 3.7 Are four positions granular enough?

**No, not for scouting-grade role comparison.** But they are a workable comparison boundary.

- DEF combines full-backs and centre-backs. MID combines wingers, number 10s and holding midfielders.
- Output statistics partly recover these roles (E6), but not reliably: a centre-back who carries the ball and a full-back who stays back cannot be told apart.
- There is no role or position history (DATA_SOURCE_ANALYSIS.md section 9).
- Role clustering within a position remains a Phase 5 option. It is not tested here.

---

# 4. Data preparation considerations

These are considerations and options, not decisions.

## 4.1 Per-90 normalisation

- **Our per-90 values agree with FPL's** for all 276 players with 450+ minutes (`expected_goals_per_90`). All 9 FPL per-90 fields agree for all players (DATA_DICTIONARY.md).
- **Per-90 alone does not make players comparable:**
  1. It does not correct for sample size. A rate from 450 minutes is far noisier than one from 1,350 (section 4.2).
  2. It does not correct for team context. Team-defence statistics and, partly, saves and defensive actions depend on the side's style and possession. There is no possession data to adjust with.
  3. It hides game state and role: a substitute's 20 minutes differ from a starter's 90.
  4. Per-match minutes are capped at 90, so stoppage time is uncounted (DATA_SOURCE_ANALYSIS.md section 4). Rates are slightly overstated, roughly equally for everyone.

## 4.2 Different playing-time samples and limited minutes

- 467 players have played. 191 of them have fewer than 450 minutes (E1).
- Per-90 values from low minutes are extreme: one goal in 20 minutes is 4.5 per 90.
- Reliability rises with minutes. In E5, raising the per-half minimum from 270 to 450 raised MID stability from 0.14 to 0.27. But the pool fell from 97 to 44, and the random baseline rose from 0.06 to 0.13.

**Options** (not decided):

| Option | Effect | Cost |
|---|---|---|
| (a) Minimum-minutes threshold (FR-28) | Removes the noisiest players | Excludes players and shrinks pools. Sensitive: E8 shows 28–41% of outfield matches change between 450 and 900. |
| (b) Shrinkage: pull low-minute rates toward the position mean in proportion to sample size | Keeps more players, and reduces extreme rates | Adds a tuning parameter and makes values less literal. In E5/E7 it barely changed stability, and changed 4–14% of full-season matches. |
| (c) Confidence signals: show minutes and pool size with every result (FR-30) | Honest about uncertainty | Does not improve the ranking itself |

These options can be combined. The choice is an open decision (section 8).

## 4.3 Zero-minute appearances

- There are 5,324 match rows with 0 minutes, and every statistic in them is 0 (DATA_DICTIONARY.md 2.4).
- They do not affect per-90 values: they add nothing to the numerator or the denominator.
- They **do** affect:
  - counts of matches or appearances;
  - "last *n* matches" windows (FR-47): a window of matches is not a window of appearances.

  Rows with `minutes > 0` define an appearance.

## 4.4 Season to date versus historical season totals

- **Season to date** values (current season) are a partial season, and the same partial season for everyone.
- **Historical totals** are complete seasons.
- Comparing them is valid as per-90 rates, provided the statistic was recorded in both (section 4.5).
- No historical season has a club or position, so historical percentiles by position are not possible (DATA_SOURCE_ANALYSIS.md 5.3).
- **Historical grain** (decided in v0.1, unchanged): per player per match from 2026/27, captured by PL-Dashboard; per player per season for 2025/26 and earlier. The full statement is in DATA_SOURCE_ANALYSIS.md 5.4.

## 4.5 Historical statistics stored as zero

When each statistic is first non-zero in `history_past` (E2, rows with minutes > 0):

| From | Statistics |
|---|---|
| 2025/26 | `tackles`, `clearances_blocks_interceptions`, `recoveries` |
| 2024/25 | `defensive_contribution` (its components are 0 that season) |
| 2022/23 | `expected_goals`, `expected_assists`, `expected_goal_involvements`, `expected_goals_conceded`, `starts` |
| 2016/17 | `influence`, `creativity`, `threat`, `ict_index` |
| 2013/14 or earlier | goals, assists, cards, saves, clean sheets, goals conceded, bonus, `bps` |

- Rare events (own goals, penalties, red cards) appear late because few players have older seasons: 3–23 rows per season before 2016/17. These dates are not recording start dates for them.
- **Implications:**
  - Any feature built on past seasons must treat these zeros as **missing**, not as zero (BR-06, FR-18).
  - With the current feature set, a past-season similarity profile can only be built for **2025/26**. With the defensive statistics removed, one can be built from 2022/23.
- **Options:**
  - mark these as missing by season boundary;
  - restrict historical comparison to statistics recorded in both periods;
  - exclude historical data from similarity.

  The choice is an open decision. The boundaries above are **Inferred** from the data. FPL does not document them.

## 4.6 Players who change clubs

- 17 players changed Premier League club this season. All of them changed in rounds 2–3 (DATA_SOURCE_ANALYSIS.md section 4).
- Season per-90 values mix both clubs. For a single change early in the season the effect is small, but it may grow with winter transfers.
- Departed players (status `u`) keep their former club in `team`.
- Club per match can be derived (fixture + `was_home`), so splitting by club is possible.
- Whether similarity should use the current club's matches only is an open decision.

## 4.7 `defensive_contribution` depends on position

- **Confirmed** for every match row (DATA_DICTIONARY.md 2.3).
- Within one position it is reliable (ρ 0.70 DEF, 0.74 MID), but it duplicates its components (r 0.95 with CBI for DEF).
- Between positions it is not comparable (section 3.6).
- **v0.1's exclusion from similarity features stands.**

## 4.8 FPL-calculated metrics with unpublished formulas

- `influence`, `creativity`, `threat`, `ict_index`, `bps` and `bonus`.
- `threat` and `creativity` are among the most reliable statistics for MID and DEF (E2), but cannot be explained (FR-26).
- **Including them or not changes results in both directions:**
  - Dropping them changed about a fifth of full-season matches (E7: Jaccard 0.64–0.67, so 78–80% of each list is kept).
  - Stability barely moved (E5).
  - For FWD, stability rose slightly without them: 0.19 vs 0.15.
- Adding `influence`, `bps` and `bonus` lowered GKP stability to 0.15, the same as random (E5).
- `ict_index` doesn't always equal its components (DATA_SOURCE_ANALYSIS.md section 4), so it cannot be reproduced.

**Trade-off** (open decision): the reliability of `threat` and `creativity` against explainability. xG and xA are the transparent alternatives.

---

# 5. Similarity approach comparison

## 5.1 Approaches

| Approach | How it works | Strengths | Weaknesses with this data |
|---|---|---|---|
| **Standardised distance (Euclidean on z-scores)** | Per-90 values standardised within the pool; straight-line distance | Simple, reproducible (NFR-27). Each feature's contribution to the distance can be shown (FR-26). | Sensitive to outliers and to correlated features: xG/threat and xA/creativity double-count attacking output. Distances are close together (section 5.3). |
| **Cosine similarity (on z-scores)** | The angle between profiles; ignores overall magnitude | Matches the *shape* of a profile, e.g. "attacking-heavy". Less affected by one standout value. | Treats a low-output and a high-output player with the same mix as identical. Harder to explain. |
| **Weighted distance** | As above, with chosen feature or category weights | Can encode reliability, independence or user priorities (FR-27) | Weights are a judgement. Without validation they add unexamined assumptions. |
| **Position-specific** | Separate pools, and possibly separate feature sets, per position | Fits FR-22 and BR-05. Removes features that don't apply (e.g. goalkeeper attacking statistics). | Small GKP and FWD pools. Different features per position make cross-position comparison impossible by design. |
| **Hybrid** | E.g. a hard filter (position, minutes, user filters as in BR-04) and then a distance; or distance mixed with clustering by role | Combines user control with statistics. Clustering could approximate roles. | More moving parts, more choices to validate. Clustering is not tested here. |

## 5.2 Experimental comparison (E4, E5)

**Stability test** (FR-67 method):
- Odd vs even gameweeks; players with 270+ minutes in each half.
- Features: the v0.1 set (section 5.4).
- Mean Jaccard overlap, with a 95% bootstrap interval over players.
- K = 10 for DEF and MID; K = 5 for GKP and FWD.

**E4: v0.1 replication** (Euclidean, equal weights). The results reproduce v0.1 exactly.

| Group | Pool | K | Model (95% CI) | ICT baseline | Random | v0.1 reported |
|---|---|---|---|---|---|---|
| DEF | 91 | 10 | **0.10** (0.08–0.11) | 0.06 | 0.06 | 0.10 / 0.06 / 0.06 |
| MID | 97 | 10 | **0.14** (0.12–0.16) | 0.08 | 0.06 | 0.14 / 0.08 / 0.05 |
| FWD | 21 | 10 | 0.35 (0.29–0.40) | 0.37 | 0.34 | 0.35 / 0.37 / 0.33 |
| GKP | 20 | 10 | 0.46 (0.40–0.52) | 0.36 | 0.36 | 0.45 / 0.36 / 0.36 |
| FWD | 21 | 5 | 0.15 (0.11–0.18) | 0.15 | 0.16 | 0.15–0.18 / 0.15 / 0.14 |
| GKP | 20 | 5 | **0.24** (0.18–0.32) | 0.15 | 0.16 | 0.24 / 0.15 / 0.15 |

The random baseline differs by up to 0.02 because it is simulated.

**E5: stability of alternatives** (model Jaccard; each variant differs from the v0.1 set-up in one respect):

| Variant | GKP (K5) | DEF (K10) | MID (K10) | FWD (K5) |
|---|---|---|---|---|
| v0.1: Euclidean, equal weights | 0.24 | 0.10 | 0.14 | 0.15 |
| Cosine | 0.22 | 0.10 | 0.15 | 0.17 |
| Category-weighted (equal total per category) | 0.24 | 0.10 | 0.14* | 0.15* |
| Shrunk per-90 (450 prior minutes at the pool rate) | 0.24 | 0.10 | 0.13 | 0.16 |
| Features: no FPL indices | 0.24* | 0.09 | 0.13 | 0.19 |
| Features: xG, xA and defensive only | 0.23 | 0.11 | 0.13 | 0.18 |
| Features: plus `influence`, `bps`, `bonus` | **0.15** | 0.10 | 0.14 | 0.21 |
| 360+ minutes per half (pool G20 / D74 / M74 / F15) | 0.24 | 0.12 | 0.17 | 0.26 (random 0.23) |
| 450+ minutes per half (pool G19 / D57 / M44 / F9) | 0.22 | 0.13 | 0.27 (random 0.13) | 0.51 (random 0.47) |
| *ICT baseline* (270 per half) | 0.15 | 0.06 | 0.08 | 0.15 |
| *Random* (270 per half) | 0.16 | 0.06 | 0.06 | 0.16 |

\* Identical to v0.1 by construction:
- For MID and FWD, the three v0.1 categories have three features each, so category weighting is uniform.
- GKP has no FPL index features.

**Findings:**
1. **The approaches perform about the same.** Euclidean, cosine, weighted and shrunk variants are within each other's confidence intervals in every position.
   - **This test cannot separate them.** It does not show that they give the same matches: E7 shows they don't.
   - Choosing between them will depend on explainability and validation by football experts, not on stability.
2. **More minutes help more than any change of method.** But the random baseline rises as pools shrink, so the gain over random grows only modestly (MID: +0.08 at 270, +0.14 at 450).
3. **Adding FPL scoring composites hurts goalkeepers:** from 0.24 to 0.15, the same as random.
4. **FWD** never clearly beats random at K = 5 with 270+ per half.

**Why the mean, not the median.** Each player's Jaccard overlap can take only a few values (for K = 10: 0, 0.053, 0.111, …), so medians often tie. At gameweek 15, DEF's median is 0.05 for the model, the ICT baseline and random selection alike. Its mean separates them: 0.10 against 0.06 and 0.06. MID's median is 0.11 against 0.05 and 0.05; GKP's (K = 5) is 0.25 against 0.11 and 0.11; FWD's (K = 5) is 0.11 for all three. AC-121 uses the mean (section 8). The 95% intervals in this section are supporting evidence only. They are not a release condition.

## 5.3 How close are the matches? (E10, full season, 450+)

| Position | Features | Median distance to nearest match | 90th percentile nearest distance | Median (distance to K-th) ÷ (distance to 1st) − 1 |
|---|---|---|---|---|
| GKP | 4 | 1.07 | 1.66 | 0.64 |
| DEF | 10 | 1.81 | 2.81 | 0.46 |
| MID | 9 | 1.45 | 1.97 | 0.55 |
| FWD | 9 | 2.40 | 3.07 | 0.41 |

**Interpretation:**
- **For a typical player, the 10th-closest match is only about 50% further away than the closest.** The ranks within a top-K are not well separated. This supports v0.1's guidance to show matches as a group, without implying that rank 3 is meaningfully closer than rank 4.
- **Forwards' nearest matches are far away** (median 2.4 standard units over 9 features). Many forwards have no close statistical counterpart in a 25-player pool.

## 5.4 Feature set used in experiments

The v0.1 set, used as the reference in all experiments. It is **not a recommendation**.

| Group | Features (per 90, z-scored within the position pool) |
|---|---|
| DEF, MID, FWD | goals, assists, xG, xA, threat, creativity, tackles, CBI, recoveries |
| DEF also | xG conceded |
| GKP | saves, goals conceded, xG conceded, recoveries |

Section 2 shows several problems with this set:
- it counts attacking output twice (xG/threat, xA/creativity);
- it includes features with no consistent signal for some positions (threat for DEF; xA and creativity for FWD);
- it uses team-level statistics for DEF and GKP.

## 5.5 Suitability summary

All five approaches are **feasible** with this data. **None is yet validated.** The main open questions are:
- the feature set (section 2);
- handling of sample size (section 4.2);
- whether explanation and expert-judged validity favour one approach.

Stability alone does not.

---

# 6. Validation methodology

The aim is to establish whether match lists are useful, not only whether they are stable.

## 6.1 Statistical similarity vs football equivalence

- A high similarity score means "similar FPL-measured output per 90, within the same FPL position, over this period".
- It does **not** mean similar role, style, quality, value or replaceability (BR-08, NFR-31).
- Every check below tests the former. Only review by football experts can test whether it relates to the latter.

## 6.2 Methods

| # | Method | What it tests | Status |
|---|---|---|---|
| 1 | **Known comparable players.** A set of query players with matches agreed by a person with football knowledge, compared with the model's top K. | Face validity. FR-67 already requires an expert review. | Not built. E6 examples are illustrative only. |
| 2 | **Position-specific evaluation.** Every metric reported per position (FR-67). | Avoids MID results hiding FWD weaknesses | Done in E4/E5 |
| 3 | **Sensitivity to features.** Overlap of match lists between feature sets. | Whether results depend on contestable feature choices | E7 (section 6.3) |
| 4 | **Sensitivity to minimum minutes.** Same query players, pools at different thresholds. | Whether the threshold changes who is matched | E8 (section 6.3) |
| 5 | **Stability.** Odd/even Jaccard vs ICT and random baselines (FR-67). Repeated at season end, and with the rolling most recent 38 gameweeks. | Repeatability | E4/E5 at gameweek 15. To repeat. |
| 6 | **Explanation check.** For each match, the features contributing most to closeness, and whether a reviewer agrees they make sense. | FR-26, NFR-28 | Not built |
| 7 | **Abstention rules.** Where the system should not return confident results (section 6.4). | FR-30, NFR-30 | Signals identified, thresholds open |

## 6.3 Sensitivity results (E7, E8)

**Feature, distance and weighting sensitivity** (E7). Mean overlap of each player's full-season top K (450+) with the v0.1 configuration. 1.00 means the same list.

| Change from v0.1 | GKP (K5) | DEF (K10) | MID (K10) | FWD (K5) |
|---|---|---|---|---|
| Cosine instead of Euclidean | 0.54 | 0.61 | 0.59 | 0.54 |
| Category-weighted | 0.80 | 0.69 | 1.00* | 1.00* |
| Shrunk per-90 | 0.92 | 0.79 | 0.75 | 0.79 |
| No FPL indices | 1.00* | 0.67 | 0.67 | 0.64 |
| xG, xA and defensive only | 0.62 | 0.47 | 0.46 | 0.49 |
| Plus `influence`, `bps`, `bonus` | 0.66 | 0.57 | 0.62 | 0.67 |

\* Identical by construction (section 5.2).

A Jaccard overlap J means that a share 2J ÷ (1 + J) of each list is shared. For example, 0.54 means 70% of the matches are the same, and 0.42 means 59%.

**Minimum-minutes sensitivity** (E8). The same query players (900+), matched from a 450+ pool and from a 900+ pool:

| Position | 450+ pool | 900+ pool | Overlap of match lists | Share of 450+ matches under 900 minutes |
|---|---|---|---|---|
| GKP | 21 | 20 | 0.93 | 3% |
| DEF | 102 | 65 | 0.53 | 32% |
| MID | 128 | 55 | 0.42 | 42% |
| FWD | 25 | 13 | 0.56 | 31% |

**Finding: match lists depend heavily on choices that are not yet validated.**
- Changing the distance measure alone changes 24–30% of matches.
- Removing FPL indices changes 20–22% (outfield).
- Using only xG, xA and defensive statistics changes 34–37%.
- Moving from 450 to 900 minutes changes 28–41% of outfield matches.
- E6 shows the effect on one player. Mbeumo's 450+ matches are Saka, Ndoye, Kluivert, Barnes and Rogers. At 900+ they become Barnes, Rogers, Ødegaard, Schade and Tavernier, because three of the first five have under 900 minutes.

The stability test (E5) cannot choose between these configurations. Expert-judged validation (method 1) is therefore required before any configuration is fixed.

## 6.4 When not to return confident results

**Candidate signals** (thresholds not decided):
- The query player is below the minimum minutes, or the pool is too small (FR-30). At 900+, FWD has 13 players.
- The nearest match is unusually far away. For example, the nearest distance is above the position's 90th percentile (section 5.3).
- The ranks are poorly separated: the K-th match is little further than the first.
- The match list changes heavily between feature sets or thresholds for this player.
- Position mismatch: the player's FPL position may not reflect their role. There is no data signal for this. It can only be flagged by a person.
- The player changed club mid-season, so the season rate mixes two contexts.

## 6.5 Face validity examples (E6)

Full season, 450+ minutes, v0.1 features, Euclidean.

| Query | v0.1 reported | Re-run (v0.2) | Cosine | No FPL indices |
|---|---|---|---|---|
| Mbeumo (MUN, MID) | Kluivert, Ndoye, Barnes, Saka, Rogers | Saka, Ndoye, Kluivert, Barnes, Rogers | Same as re-run | Ndoye, Saka, Kluivert, Gibbs-White, Le Fée |
| Haaland (MCI, FWD) | Barry, Isak, Muniz, N. Jackson, Calvert-Lewin | Barry, Isak, Muniz, Calvert-Lewin, Havertz | Barry, Isak, Muniz, Calvert-Lewin, N. Jackson | Same as cosine |
| De Cuyper (BHA, DEF) | Pedro Porro, Bogle, O'Reilly, Calafiori, Gvardiol | Pedro Porro, O'Reilly, Bogle, Calafiori, Robertson | Pedro Porro, O'Reilly, Bogle, Calafiori, Hume | Bogle, Pedro Porro, O'Reilly, Calafiori, Hume |

- The re-run reproduces 13 of the 15 v0.1 names. Differences are at rank 5 and in the order.
  - The v0.1 script was not kept, so the cause cannot be confirmed.
  - The differences are themselves consistent with section 5.3: ranks within the top 5 are close together.
- Matches remain plausible under every variant. **Plausibility is not validation** (method 1).

---

# 7. Known analytical limitations

1. **Output only.** No passing, progression, carrying, shooting volume, duels, aerials, pressing or location data. Similarity cannot capture role or style (section 2.4).
2. **Four positions.** Roles within DEF and MID are only partly recovered by output data (section 3.7).
3. **Low reliability at mid-season.** Odd/even overlap is 0.10–0.14 for DEF and MID. Reliability for FWD can't yet be distinguished from random (E4).
4. **Small pools for GKP and FWD.** 20 and 13 players at 900+. Percentiles are coarse (4–5 points per player).
5. **Results depend on choices not yet validated.** The feature set, distance and threshold each change roughly 20–40% of matches (E7, E8).
6. **FPL composites.** The most reliable MID and DEF statistics (`threat`, `creativity`) cannot be explained (section 4.8).
7. **Team effects.** Team-defence statistics, and partly saves and defensive actions, reflect the team. There is no possession or team-style data to adjust with.
8. **Rare events.** Goals and assists are noisy over short periods. Expected statistics are more consistent.
9. **Historical comparison.** Defensive statistics only exist from 2025/26 and expected statistics from 2022/23. There is no club or position history. Historical match-level data does not exist before 2026/27.
10. **Club changes.** Season rates mix clubs (section 4.6).
11. **One snapshot.** All results are from gameweek 15. Double gameweeks, corrections and late-season behaviour are untested (DATA_SOURCE_ANALYSIS.md section 10).

---

# 8. Open decisions for architecture and implementation

These are open decisions only; none is decided here. Phase 5 is where the similarity decisions are made.

| # | Decision | Evidence so far | Options |
|---|---|---|---|
| 1 | **Feature set per position** | Reliability and relevance differ by position (E2, section 3). Correlated pairs (E3). | Per-position sets, or one set for all outfield players. Drop one of each correlated pair or not. |
| 2 | **FPL indices (`threat`, `creativity`)** | Reliable for MID and DEF, but not explainable. Removing them changes about a fifth of matches. | Include, exclude, or show separately. |
| 3 | **Feature weighting** | Weighting did not change stability (E5), but changes matches (E7). | Equal; by category; by reliability; user-adjustable (FR-27, P1). |
| 4 | **Distance measure** | Stability is about the same. 24–30% of matches differ between Euclidean and cosine. | Euclidean, cosine, or another. Decide on explainability and expert review. |
| 5 | **Minimum minutes (FR-28)** | v0.1 proposed 900 as a *starting value*. At gameweek 15 that leaves FWD 13 and GKP 20. 28–41% of outfield matches change between 450 and 900 (E8). | A fixed value, a value that rises with gameweek, or a share of available minutes. Combined with shrinkage or not. |
| 6 | **Sample-size handling** | Shrinkage changed 4–14% of matches, with no stability gain at gameweek 15 (E5, E7). | None; shrinkage; confidence display only. |
| 7 | **Historical data in similarity** | Defensive statistics only from 2025/26 (section 4.5). | Current season only; current plus 2025/26; historical for display only. |
| 8 | **Match window** | Season to date is the only option tested. | Season to date; last *n* matches; current club only. |
| 9 | **Abstention thresholds (FR-30)** | Signals in section 6.4. | Values to set after the season-end evaluation. |
| 10 | **Percentile minimum pool** | v0.1 proposed hiding percentiles for pools under 15. Still consistent with E1. | Keep or adjust. Always show the pool size. |
| 11 | **Role clustering** | Not tested | Phase 5 option |
| 12 | **Release evaluation timing (FR-67)** | Results at gameweek 15 are a lower bound. | Season end (19 gameweeks per half), or a rolling 38 gameweeks. |

**v0.1 scope changes already applied to REQUIREMENTS.md** (kept for traceability):
- FR-22 uses the four FPL positions.
- FR-67 uses top-10 for DEF and MID, and top-5 for GKP and FWD.
- REQUIREMENTS 6.3 sets the historical grain: per match from 2026/27, per season before that (DATA_SOURCE_ANALYSIS.md 5.4).

v0.1's Phase 5 inputs are now open decisions 1, 2, 5 and 10 above, instead of fixed values:
- 900 minimum minutes;
- excluding `bps`, `influence`, `ict_index` and `defensive_contribution`;
- hiding percentiles for pools under 15.

**The evidence still supports excluding `bps`, `influence`, `ict_index` (except as the FR-67 baseline) and `defensive_contribution`** (sections 2.1, 4.7, 4.8).

**Resolved after review (OQ-13, 2026-12-17).** AC-121 now matches FR-67. The release check passes for a position group when the method's **mean** Jaccard overlap, at FR-67's top-K (10 for DEF and MID, 5 for GKP and FWD), exceeds both the ICT-per-90 baseline and random selection. Otherwise the limitation is documented and shown to users for that group. The 95% interval is not a pass condition. Timing remains open (decision 12).

---

# 9. Recommendations for V1

These recommend evidence and next steps. They do not select an algorithm or weights.

1. **Keep Similar Player Search in V1 as an exploratory tool,** as v0.1 concluded. Describe it as finding players with similar FPL-measured output per 90 within the same FPL position. The data supports this (sections 1, 3), and FR-26, BR-08 and NFR-31 require it.
2. **Prefer statistics that are measured or come from an expected-goals model.** The evidence favours xG, xA, tackles, CBI, recoveries and saves over FPL composites, for explainability (FR-26, NFR-28). Whether to keep `threat` and `creativity` is open decision 2.
3. **Choose features per position on reliability evidence (section 3), not one uniform list.** Drop features with no consistent signal for a position. Recheck reliability at season end.
4. **Keep excluding `defensive_contribution`, `bps`, `bonus`, `influence` and `ict_index` from similarity** (`ict_index` stays as the FR-67 baseline). Keep excluding `expected_goal_involvements`, which equals xG + xA.
5. **Treat team-defence statistics (goals conceded, xGC, clean sheets) as context, not individual traits.** Whether they are features at all is part of open decision 1.
6. **Show uncertainty with every result:** minutes, pool size, and matches as a group, not a precise ranking (section 5.3). Plan the FR-30 abstention signals in section 6.4.
7. **Treat FWD and GKP results as low confidence until the season-end evaluation shows otherwise.**
8. **Build the expert-reviewed comparable-player set** (section 6.2, method 1) **before fixing any configuration.** Stability alone cannot choose between configurations (section 6.3).
9. **Repeat E2, E4, E5, E7 and E8 at season end,** or on the most recent 38 gameweeks, as the FR-67 release check.
10. **Do not use past seasons for similarity features** until open decision 7 is settled. If they are used for display (FR-48), mark statistics that weren't recorded as unavailable (section 4.5).
11. **Make no change to product requirements from this review.** The open decisions belong to Phase 5 and the architecture stage.

---

# 10. Changes from version 0.1

| Change | Reason |
|---|---|
| **Added** sections 0, 2 (all 26 statistics, with reliability), 3 (positions, including cross-position analysis), 4 (data preparation), 5.1 and 5.3 (approaches; separation between ranks), 6 (validation), 7 (limitations), 8 (open decisions) and 9 (recommendations) | Requested scope |
| **Retained and confirmed:** per-90 agreement (276 players); stability results (exact replication, E4); percentile resolution; correlated pairs; face-validity conclusions; historical grain; v0.1 scope changes already applied to REQUIREMENTS | Reproduced |
| **Corrected** pool counts (section 3.5): v0.1 counted strictly above the threshold | Re-run |
| **Corrected** face-validity lists to the re-run. Two rank-5 names differ from v0.1. | Re-run. The v0.1 script was not kept. |
| **Reclassified** v0.1's "Decision" items (900 minimum minutes; feature exclusions; percentile pool of 15) as open decisions with evidence. The exclusions remain recommended. | Algorithm and threshold decisions are outside this review |
| **Corrected** the claim that position-aware comparison and custom discovery are fully feasible "as specified". Limits are now listed: sections 3.6 and 3.7, and DATA_SOURCE_ANALYSIS.md section 3. | More precise |
| **Fixed references** to DATA_SOURCE_ANALYSIS.md v0.3: historical availability is section 5 (was 4); raw archive section 8 and terms section 7 are unchanged | Restructured document |
| **Post-review update (2026-12-17):** section 5.2 explains the use of the mean rather than the median; section 8 records the AC-121 resolution (OQ-13) | Approved resolution |

---

**End of ANALYTICAL_FEASIBILITY v0.2**
