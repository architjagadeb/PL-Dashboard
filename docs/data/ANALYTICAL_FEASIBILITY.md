# PL-Dashboard
## Analytical Feasibility — Fantasy Premier League Data

**Version:** 0.1  
**Status:** Initial Draft  
**Related Documents:** DATA_SOURCE_ANALYSIS.md, DATA_DICTIONARY.md, REQUIREMENTS.md, ROADMAP.md  
**Product:** PL-Dashboard  
**Scope:** V1 — English Premier League  
**Data used:** FPL API, season 2026/27, gameweeks 1–15, retrieved 2026-12-16

---

# 1. Summary

| Capability | Requirements | Feasible with FPL data? | Scope change |
|---|---|---|---|
| Per-90 statistics | FR-16 | **Yes** | None |
| Position-relative percentiles | FR-17 (P1) | **Yes, with limits.** The forward and goalkeeper pools are small. | Show the pool size next to each percentile. |
| Position-aware comparison | FR-13, FR-22 | **Partly.** Only 4 positions exist. | Position groups are fixed to GKP, DEF, MID and FWD. |
| Similar player search | FR-20 to FR-26, FR-28 | **Yes, as an exploratory tool.** It beats both baselines, but match lists are noisy until players have more minutes. | Higher minimum minutes. Composite FPL indices excluded. |
| Similarity evaluation | FR-67 | **Yes, with one change.** Top-10 can't be tested in pools of about 20 players. | Use top-5 for GKP and FWD. |
| Custom player discovery | FR-31 to FR-37 | **Yes** | None |
| Player comparison | FR-38 to FR-44 | **Yes** | None |
| Performance monitoring | FR-45 to FR-50 | **Yes for this season.** Earlier seasons have totals only. | Historical grain set (section 6). |

No P0 capability has to be dropped. The changes in section 8 narrow some requirements to what the data supports.

---

# 2. Per-90 statistics (FR-16)

**Feasible.** Every counting statistic comes with exact minutes, both season to date and per match.

- Formula: `stat ÷ minutes × 90`. Our formula agreed with FPL's own `expected_goals_per_90` for all 276 players with 450+ minutes.
- Per-90 values can be calculated for:
  - goals, assists, xG and xA;
  - tackles, clearances/blocks/interceptions (CBI) and recoveries;
  - saves, goals conceded and xG conceded;
  - cards.
- **Not available:** passes, progressive actions, dribbles, aerial duels, pressures, shots and touches. The PRD already records this (PRD 7.3).
- **Do not use `defensive_contribution`.** FPL calculates it differently by position:
  - DEF: CBI + tackles;
  - MID and FWD: CBI + tackles + recoveries;
  - GKP: always 0.
  
  Use the three components instead.
- **Low-minute inflation.** A player with 20 minutes and one goal shows 4.5 goals per 90. Per-90 values for players below the threshold are shown with a low-sample warning (FR-28, FR-30).

# 3. Positions and comparison groups (FR-22)

FPL gives each player one fixed position for the season, with no sub-positions:

| Position | Players | 90+ minutes | 450+ minutes | 900+ minutes |
|---|---|---|---|---|
| GKP | 77 | 23 | 20 | 19 |
| DEF | 223 | 148 | 101 | 65 |
| MID | 303 | 185 | 127 | 55 |
| FWD | 80 | 40 | 25 | 13 |

Counts are after gameweek 15. Pools grow through the season, the 900+ minute pool most of all.

**Effects:**
- Full-backs and centre-backs share the DEF group, and wingers, defensive midfielders and number 10s share MID. Similarity partly recovers these roles from the data: an attacking full-back's nearest matches are other attacking full-backs (section 5.2).
- FPL sometimes lists a player in a different position from their actual role. For example, some wingers are listed as forwards. The product must say "FPL position" rather than "position".
- Role clustering within a position group could separate full-backs from centre-backs. It is a Phase 5 option, not a V1 requirement.

# 4. Position-relative percentiles (FR-17, P1)

**Feasible, with limits.**

| Pool (450+ minutes) | Size | One player equals |
|---|---|---|
| MID | 127 | 0.8 percentile points |
| DEF | 101 | 1.0 point |
| FWD | 25 | 4.0 points |
| GKP | 20 | 5.0 points |

Percentiles for forwards and goalkeepers are coarse, and a single player moves them noticeably.

**Decision:**
- Show the pool and its size next to every percentile, for example "82nd percentile among 25 FWD with 450+ minutes".
- Do not show percentiles when a pool has fewer than 15 players.

# 5. Similar player search (FR-20 to FR-30)

## 5.1 Features

Recommended feature set, using per-90 values, standardised within each position group:

| Group | Features |
|---|---|
| DEF, MID, FWD | goals, assists, xG, xA, FPL threat, FPL creativity, tackles, CBI, recoveries |
| DEF also | xG conceded |
| GKP | saves, goals conceded, xG conceded, recoveries |

**Excluded:**
- `bps` and `influence`: FPL scoring composites, and strongly correlated with goals (r = 0.92 for forwards).
- `ict_index`: kept as the FR-67 baseline only.
- `defensive_contribution`: see section 2.
- All price, ownership and transfer fields.

**Strongly correlated pairs** (|r| > 0.8, 450+ minutes):
- MID: xG and threat (0.83), xA and creativity (0.87).
- DEF: xA and creativity (0.84).

These pairs give extra weight to attacking output. Phase 5 should test dropping one of each pair. FR-26 explanations must name the features, not the FPL index.

## 5.2 Face validity (450+ minutes, 9 features, Euclidean distance on z-scores)

| Query | Nearest 5 |
|---|---|
| Mbeumo (MUN, MID) | Kluivert, Ndoye, Barnes, Saka, Rogers |
| Haaland (MCI, FWD) | Barry, Isak, Muniz, N. Jackson, Calvert-Lewin |
| De Cuyper (BHA, DEF) | Pedro Porro, Bogle, O'Reilly, Calafiori, Gvardiol |

The results are plausible:
- Mbeumo's matches are wide forwards and attacking midfielders.
- Haaland's are central strikers.
- De Cuyper's are attacking full-backs, even though FPL does not separate full-backs from centre-backs.

FR-67 also requires a review by a person with football knowledge. These examples are not that review.

## 5.3 Stability (the FR-67 test, run early)

**Method:**
- The FR-67 test: split gameweeks 1–15 into odd and even halves.
- Keep players with 270+ minutes in each half.
- Build each player's nearest matches from each half separately.
- Measure the Jaccard overlap between the two lists, averaged over players.

**Mean Jaccard overlap:**

| Group | Pool | K | Model | ICT baseline | Random |
|---|---|---|---|---|---|
| DEF | 91 | 10 | **0.10** | 0.06 | 0.06 |
| MID | 97 | 10 | **0.14** | 0.08 | 0.05 |
| FWD | 21 | 10 | 0.35 | 0.37 | 0.33 |
| GKP | 20 | 10 | 0.45 | 0.36 | 0.36 |
| FWD | 21 | 5 | **0.15 to 0.18** | 0.15 | 0.14 |
| GKP | 20 | 5 | **0.24** | 0.15 | 0.15 |

**Findings:**
1. **For DEF and MID, the model beats both baselines,** at about 2–3 times the random overlap. The features carry a real, repeatable signal.
2. **The absolute overlap is low.** Each half has only about 7 gameweeks, so per-90 rates are noisy. An exact top-10 list for a single player will change from week to week. This mid-season figure is a lower bound, and the test should be repeated at season end with about 19 gameweeks per half.
3. **Top-10 is not a usable test for FWD and GKP.** A top-10 list is half of a 20-player pool, so even random lists overlap at 0.33. With K = 5, the model is above random for GKP and only slightly above it for FWD.

**Decision:** Similarity stays P0 as an exploratory tool, with these conditions:
- **Minimum minutes** for appearing in recommendations: 900 (FR-28). The old prototype used 90, which is too low. This is a starting value, to be adjusted in Phase 5.
- **Show matches as a group**, such as "closest 10", with the leading shared features. Do not imply that rank 3 is meaningfully closer than rank 4.
- **FR-30 message** when the query player is below the threshold, or the pool is too small for a stable result.
- **FR-67:** use K = 5 for GKP and FWD. Run the release check at season end, or on the most recent 38 gameweeks.

# 6. Performance monitoring and history (FR-45 to FR-50)

| Need | Data | Feasible |
|---|---|---|
| Recent trend (FR-47) | Per-match `history`, current season | Yes |
| Compare this season with earlier seasons (FR-48) | `history_past` season totals | Yes, at season level only |
| Match-level history for past seasons | Not provided by the API | **No.** Only what PL-Dashboard captures itself. |
| Club and position in past seasons | Not in `history_past` | **No.** Past seasons show totals without club or position. |

**Historical grain decision:**
- Per match from 2026/27 onwards, captured by PL-Dashboard.
- Per season for 2025/26 and earlier, from `history_past`.

This depends on capturing 2026/27 match data before the season ends in May 2027 (see DATA_SOURCE_ANALYSIS.md, sections 4 and 8).

# 7. Custom discovery and comparison (FR-31 to FR-44)

**Feasible as specified.** Filtering, ranking and side-by-side comparison only need the stored per-90 values, minutes, age, club and position.

There is one limit. Comparing players across positions with `defensive_contribution` would be misleading (section 2), so comparisons use its components.

# 8. Scope changes

These change wording and thresholds only. No requirement is added or removed, so the traceability matrix is unaffected.

| # | Document | Change |
|---|---|---|
| 1 | REQUIREMENTS FR-22 | Position-aware comparison uses the four FPL positions (GKP, DEF, MID, FWD). |
| 2 | REQUIREMENTS FR-67 | Top-10 matches for DEF and MID. Top-5 for GKP and FWD, whose pools are too small for top-10. |
| 3 | REQUIREMENTS 6.3 | Historical grain: per match from 2026/27, per season before that. |
| 4 | Phase 5 inputs (this document) | Minimum minutes 900. Exclude `bps`, `influence`, `ict_index` and `defensive_contribution` from similarity features. Show percentile pool sizes and hide percentiles for pools under 15. |

Not changed yet:
- **Deployment scope.** It depends on the terms decision in DATA_SOURCE_ANALYSIS.md, section 7.

---

**End of ANALYTICAL_FEASIBILITY v0.1**
