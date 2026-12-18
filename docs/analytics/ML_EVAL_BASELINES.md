# PL-Dashboard
## Evaluation Harness: Baseline Results

**Version:** 0.1
**Status:** Draft, for the owner's review (Phase C, ML_ROADMAP Stage 2)
**Related Documents:** ML_ROADMAP.md (section 4), analytics/SIMILARITY_MODEL.md (Phase 5.3 stability), data/ML_DATA.md
**Date:** 2026-12-18

---

All figures are aggregates over positions. There are no player names, IDs or lists (BR-11). The full results file is git-ignored under `ml/eval/results/` (run `20261218T175445Z`). Reproduce it with `uv run python -m ml.eval`, with seed 20261218, dataset 3 (2026/27, gameweeks 1–15).

# 1. What the harness measures

**Self-retrieval.**
- Each qualified player's gameweeks are split into two halves:
  - odd versus even gameweeks;
  - gameweeks 1–8 versus 9–15.
- A per-90 profile is built from each half with V1's own code.
- Each half-A profile is compared with every half-B profile in the same position, and the reverse.
- A good method ranks the player's own other-half profile first.

**Qualification.** At least **270 minutes in each half**, with 450 as a check (owner decision 3, 2026-12-18). The 270 threshold gives the same pool as Phase 5.3: 20 GKP, 91 DEF, 97 MID and 21 FWD.

**Metrics:**
- **Recall@k:** the share of queries whose own profile ranks in the top k. Ties count against the method.
- **MRR:** the mean of 1/rank.
- **Top-10 overlap:** the Jaccard overlap of a player's 10 nearest others in each half, the Phase 5.3 measure.
- **Random baselines:** recall@k = k/n and MRR = H(n)/n.
- **Uncertainty:** 95% bootstrap intervals over players. A player's two directions are averaged, so they are not counted twice.

**Methods:**

| Method | What it is |
|---|---|
| `v1_exact` | The frozen V1 exactly: B0 features (5 GKP, 7 outfield), z-score within each half's position pool, Euclidean distance, equal weights, all through V1's engine |
| `v1_all_features` | The same method on every usable per-90 statistic: 17 GKP, 22 DEF and MID, 20 FWD. A statistic is dropped if it has no variation in a half |
| `euclidean_league_scaled` | Euclidean on all statistics, z-scored over the whole league instead of within the position |
| `cosine` | Cosine distance on all statistics, z-scored within the position. It compares the shape of a profile, not its size |
| `pca_euclidean` | z-score, then the principal components explaining 90% of the variance (NumPy SVD), then Euclidean. Learned, so it is fitted fold by fold on other players only (the leakage rule) |

**The 26 statistics and per 90.** V1 turns 25 of the 26 statistics into per-90 rates. It leaves out **minutes**, because minutes are the denominator: minutes per 90 minutes is always 90 (`analysis/eda/frames.py` `NOT_FEATURES`).

# 2. Results: odd/even gameweeks, 270+ minutes per half

| Method | Pos | n | R@1 (95% CI) | R@5 | R@10 | MRR | Top-10 overlap |
|---|---|---|---|---|---|---|---|
| *random* | GKP | 20 | 0.05 | 0.25 | 0.50 | 0.18 | |
| v1_exact | GKP | 20 | 0.05 (0.00–0.12) | 0.40 | 0.62 | 0.23 | 0.36 |
| v1_all_features | GKP | 20 | 0.15 (0.03–0.33) | 0.45 | 0.68 | 0.30 | 0.41 |
| euclidean_league_scaled | GKP | 20 | 0.10 (0.00–0.23) | 0.47 | 0.60 | 0.28 | 0.40 |
| cosine | GKP | 20 | 0.15 (0.03–0.30) | 0.42 | 0.72 | 0.32 | 0.38 |
| pca_euclidean | GKP | 20 | 0.17 (0.05–0.33) | 0.47 | 0.75 | 0.34 | 0.44 |
| *random* | DEF | 91 | 0.01 | 0.05 | 0.11 | 0.06 | |
| v1_exact | DEF | 91 | 0.04 (0.01–0.07) | 0.21 | 0.31 | 0.13 | 0.10 |
| v1_all_features | DEF | 91 | 0.07 (0.03–0.12) | 0.23 | 0.34 | 0.17 | 0.11 |
| euclidean_league_scaled | DEF | 91 | 0.05 (0.02–0.09) | 0.20 | 0.34 | 0.15 | 0.11 |
| cosine | DEF | 91 | 0.09 (0.04–0.15) | 0.25 | 0.38 | 0.19 | 0.11 |
| pca_euclidean | DEF | 91 | 0.10 (0.05–0.16) | 0.24 | 0.37 | 0.19 | 0.10 |
| *random* | MID | 97 | 0.01 | 0.05 | 0.10 | 0.05 | |
| v1_exact | MID | 97 | 0.07 (0.03–0.12) | 0.24 | 0.39 | 0.17 | 0.13 |
| v1_all_features | MID | 97 | 0.13 (0.08–0.20) | 0.25 | 0.37 | 0.22 | 0.13 |
| euclidean_league_scaled | MID | 97 | 0.09 (0.04–0.13) | 0.25 | 0.34 | 0.18 | 0.12 |
| cosine | MID | 97 | 0.13 (0.08–0.20) | 0.26 | 0.40 | 0.22 | 0.14 |
| pca_euclidean | MID | 97 | 0.09 (0.05–0.14) | 0.26 | 0.40 | 0.20 | 0.13 |
| *random* | FWD | 21 | 0.05 | 0.24 | 0.48 | 0.17 | |
| v1_exact | FWD | 21 | 0.14 (0.02–0.26) | 0.50 | 0.71 | 0.30 | 0.38 |
| v1_all_features | FWD | 21 | 0.31 (0.14–0.50) | 0.57 | 0.71 | 0.44 | 0.36 |
| euclidean_league_scaled | FWD | 21 | 0.24 (0.07–0.40) | 0.50 | 0.64 | 0.36 | 0.37 |
| cosine | FWD | 21 | 0.31 (0.14–0.50) | 0.64 | 0.69 | 0.45 | 0.36 |
| pca_euclidean | FWD | 21 | 0.19 (0.07–0.33) | 0.57 | 0.69 | 0.36 | 0.35 |
| *random* | ALL | 229 | 0.02 | 0.09 | 0.17 | 0.08 | |
| v1_exact | ALL | 229 | 0.06 (0.04–0.09) | 0.27 | 0.41 | 0.17 | 0.16 |
| v1_all_features | ALL | 229 | 0.13 (0.09–0.17) | 0.29 | 0.41 | 0.23 | 0.17 |
| euclidean_league_scaled | ALL | 229 | 0.09 (0.06–0.12) | 0.27 | 0.39 | 0.19 | 0.17 |
| cosine | ALL | 229 | 0.13 (0.09–0.17) | 0.30 | 0.45 | 0.24 | 0.17 |
| pca_euclidean | ALL | 229 | 0.11 (0.08–0.15) | 0.30 | 0.45 | 0.22 | 0.17 |

# 3. Paired comparison with V1 (MRR difference on the same players)

The interval is a 95% bootstrap over players. A * marks an interval that excludes 0.

| Method | Setting | GKP | DEF | MID | FWD | ALL |
|---|---|---|---|---|---|---|
| v1_all_features | odd/even 270 | +0.07 | +0.03 | +0.04 | +0.15* | **+0.05 (+0.02 to +0.08)*** |
| v1_all_features | first/second 270 | +0.02 | +0.02 | +0.06* | +0.18* | **+0.05 (+0.02 to +0.08)*** |
| v1_all_features | odd/even 450 | +0.05 | +0.03 | −0.01 | −0.02 | +0.01 (−0.03 to +0.06) |
| v1_all_features | first/second 450 | +0.04 | +0.03 | +0.10* | +0.07 | **+0.06 (+0.02 to +0.10)*** |
| cosine | odd/even 270 | +0.09 | +0.05* | +0.04* | +0.15* | **+0.06 (+0.03 to +0.09)*** |
| cosine | first/second 270 | +0.05* | +0.04 | +0.07* | +0.15* | **+0.06 (+0.03 to +0.09)*** |
| pca_euclidean | odd/even 270 | +0.11 | +0.06* | +0.02 | +0.07 | +0.05 (+0.02 to +0.08)* |
| euclidean_league_scaled | odd/even 270 | +0.05 | +0.01 | +0.01 | +0.06 | +0.02 (−0.01 to +0.05) |

The full set (all four settings for every method) is in the results report.

# 4. What the numbers mean

**Every method is well above random, but no method recognises most players.**
- At 270+ minutes, V1 ranks a player's own other half first for 6% of queries, against 2% by chance.
- It ranks him in the top 10 for 41%, against 17% by chance.
- Half a season of FPL per-90 data identifies a player only loosely. This is consistent with Phase 5.3's low list overlaps.

**More features help a little.**
- Using all usable per-90 statistics instead of B0's 5 or 7 raises MRR by about 0.05 overall: 0.17 to 0.23 on odd/even.
- The gain holds in three of the four settings. At 450 minutes on odd/even it disappears, with fewer players and wider intervals.
- Cosine on all statistics does about as well. PCA does not add anything beyond all-features Euclidean.
- League-wide scaling is no better than V1. Scaling within the position, as V1 does, is the right choice.

**By position:**
- **FWD** gains the most from extra statistics (+0.15 to +0.18 MRR at 270), but with only 21 players the intervals are wide.
- **DEF** and **MID** gain modestly.
- **MID is not the weakest by this measure:** its MRR (0.17 for V1) is above DEF's (0.13).
- **GKP** and **FWD** have small pools, so their random baselines are high and their intervals span most of the range.

**Two splits, one story.**
- Odd/even measures *consistency* within the same period.
- First/second half also includes real change over the season (form, role, opponents).
- The results agree in direction, so the gain from more features is not an artefact of one split.

# 5. Where each method is weak

- **Self-retrieval rewards stable statistics, not football similarity.** A statistic that is stable for a player (saves, starts per 90, BPS) helps a method find him, even if it says little about how he plays. A higher score means *more consistent*, not *more meaningful*.
- **`v1_all_features` includes FPL scoring composites** (BPS, bonus, ICT, influence, creativity, threat) and team-level statistics (clean sheets, goals conceded, xGC). The Phase 5.4 decision deliberately kept composites out of V1. Part of the gain may come from them. A follow-up variant without composites would tell how much.
- **Team-level statistics** are shared by team-mates. They can pull a player towards his own club's players rather than himself.
- **Cosine** ignores how much a player does, only the mix, so a low-volume and a high-volume player with the same mix look identical.
- **PCA** keeps only 90% of the variance and is fitted per fold. With 20 GKP or 21 FWD, each fold trains on about 16 players, so its components are noisy.
- **Small pools.** With 9 to 21 players (GKP, FWD, and every position at 450), one player moves recall@1 by 5 to 11 points.
- **Multiplicity.** The paired table has 80 intervals, so a few marked * would appear by chance. The consistent overall result across settings is the finding, not any single cell.

# 6. What this does and does not change

- V1 in the product is unchanged. These are evaluation results only.
- Stage 3 (learned weights, Gaussian mixtures) now has a baseline to beat: `v1_all_features` and `cosine`, not only `v1_exact`.
- Any learned method must be scored on held-out players. The harness enforces this, and a test with a deliberately memorising method proves it.

# 7. Threshold experiment (owner request, 2026-12-18)

`uv run python -m ml.eval.thresholds`, run `20261218T182428Z`.

**Thresholds:** 405 (automatic: 30% of 90 × 15 gameweeks), 450 and 900 season minutes.

**How each threshold is applied:**
- **Covered:** players in the product pool, with season minutes at or above the threshold.
- **n:** players whose halves each hold their share of the threshold (threshold × gameweeks in the half ÷ 15).
- **Stability:** the Phase 5.3 list stability, the Jaccard overlap between halves of each player's product-length list (5 for GKP and FWD, 10 for DEF and MID).

All positions together:

| Split | Threshold | Covered | n | Method | MRR | Random MRR | MRR ÷ random | Stability | Random stability |
|---|---|---|---|---|---|---|---|---|---|
| odd/even | auto 405 | 289 | 266 | v1_exact | 0.16 | 0.07 | 2.3 | 0.11 | 0.07 |
| odd/even | auto 405 | 289 | 266 | v1_all_features | 0.20 | 0.07 | 2.9 | 0.12 | 0.07 |
| odd/even | 450 | 276 | 256 | v1_exact | 0.16 | 0.07 | 2.2 | 0.11 | 0.07 |
| odd/even | 450 | 276 | 256 | v1_all_features | 0.20 | 0.07 | 2.8 | 0.12 | 0.07 |
| odd/even | 900 | 153 | 137 | v1_exact | 0.24 | 0.12 | 2.1 | 0.21 | 0.14 |
| odd/even | 900 | 153 | 137 | v1_all_features | 0.26 | 0.12 | 2.2 | 0.21 | 0.14 |
| first/second | auto 405 | 289 | 229 | v1_exact | 0.17 | 0.08 | 2.2 | 0.11 | 0.08 |
| first/second | auto 405 | 289 | 229 | v1_all_features | 0.21 | 0.08 | 2.8 | 0.13 | 0.08 |
| first/second | 450 | 276 | 215 | v1_exact | 0.18 | 0.08 | 2.2 | 0.12 | 0.08 |
| first/second | 450 | 276 | 215 | v1_all_features | 0.22 | 0.08 | 2.8 | 0.14 | 0.08 |
| first/second | 900 | 153 | 121 | v1_exact | 0.26 | 0.13 | 2.1 | 0.22 | 0.16 |
| first/second | 900 | 153 | 121 | v1_all_features | 0.30 | 0.13 | 2.4 | 0.25 | 0.16 |

**Coverage by position:**

| Threshold | GKP | DEF | MID | FWD | All |
|---|---|---|---|---|---|
| 405 | 21 | 105 | 137 | 26 | 289 |
| 450 | 21 | 102 | 128 | 25 | 276 |
| 900 | 20 | 65 | 55 | 13 | 153 |

**Paired MRR difference, all-features V1 minus V1 (95% CI):**

| Split | 405 | 450 | 900 |
|---|---|---|---|
| odd/even | +0.04 (+0.01 to +0.06) | +0.04 (+0.02 to +0.07) | +0.01 (−0.02 to +0.05) |
| first/second | +0.05 (+0.02 to +0.08) | +0.05 (+0.02 to +0.08) | +0.04 (+0.01 to +0.09) |

**What it means:**
- **Raising the threshold mostly shrinks the pool.** Raw MRR and stability rise from 450 to 900, but so do their random expectations. Relative to random, V1 scores about **2.1–2.3×** at every threshold.
- **The cost of 900 is coverage:** 153 players against 276 at 450 (45% fewer). MID halves (128 to 55) and FWD halves (25 to 13). GKP barely changes.
- **The automatic 30% rule (405 now) behaves like 450.** Unlike a fixed number, it rises with the season: 540 at gameweek 20, 675 at 25 and 1,026 at 38.
- **All-features V1 helps most at the lower thresholds** (+0.04 to +0.05 MRR). At 900 the gain is smaller and only clear on the first/second split.
- **Caveat:** within one threshold, the half-profiles come from about half the minutes the product uses. The results compare thresholds with each other; they do not measure the product's lists directly.

# 8. Cross-season test (owner request, 2026-12-18)

`uv run python -m ml.eval.crossseason`, run with 2025/26 as the past season.

**Setup:**
- **Queries:** players with 900+ minutes in 2025/26 and the threshold this season.
- **Candidates:** this season's whole position pool at that threshold.
- **Profiles:** last season's profile from its season totals; this season's from gameweeks 1–15.

**Statistics available in past-season totals:**
- **2025/26:** all 26 recorded, so all 25 per-90 rates are shared and used.
- **2024/25:** lacks CBI, recoveries and tackles.
- **2022/23 and 2023/24:** also lack defensive contribution.

Only 2025/26 is used.

All positions together (MRR difference from V1 with its 95% CI):

| This season | Queries | Candidates | Method | R@1 | R@10 | MRR | Random MRR | vs V1 |
|---|---|---|---|---|---|---|---|---|
| 450+ | 179 | 276 | v1_exact | 0.08 | 0.42 | 0.19 | 0.06 | |
| 450+ | 179 | 276 | v1_all_features | 0.08 | 0.42 | 0.19 | 0.06 | +0.00 (−0.03 to +0.04) |
| 450+ | 179 | 276 | cosine | 0.06 | 0.44 | 0.18 | 0.06 | −0.00 (−0.04 to +0.04) |
| 450+ | 179 | 276 | pca_euclidean | 0.08 | 0.40 | 0.19 | 0.06 | +0.00 (−0.04 to +0.04) |
| 900+ | 102 | 153 | v1_exact | 0.13 | 0.63 | 0.28 | 0.10 | |
| 900+ | 102 | 153 | v1_all_features | 0.15 | 0.62 | 0.28 | 0.10 | +0.00 (−0.06 to +0.06) |
| 900+ | 102 | 153 | cosine | 0.13 | 0.63 | 0.28 | 0.10 | −0.00 (−0.07 to +0.06) |
| 900+ | 102 | 153 | pca_euclidean | 0.13 | 0.60 | 0.28 | 0.10 | −0.01 (−0.07 to +0.05) |

Per position, the results file has every figure.
- **FWD and GKP** gain from all features or PCA (for example FWD at 450: +0.18), but with 6 to 13 queries.
- **DEF and MID** are slightly, not significantly, *worse* with all features.

**What it means:**
- **A profile from last season finds the player this season about 3× as well as random** (MRR 0.19 against 0.06 at 450).
- **Across seasons, the extra statistics stop helping.** Within a season, all-features beat V1 by about 0.05 MRR; across seasons the difference is 0.00. The within-season gain therefore comes partly from statistics that are stable within a season but not across seasons, which fits the composites (BPS, bonus, ICT) and team-level statistics (clean sheets, goals conceded, xGC), since teams and roles change between seasons. V1's B0 set holds up as well as anything here.
- **Known limits:**
  - Last season's profile covers a full season; this season's covers 15 gameweeks.
  - Position is this season's, because FPL's past rows have none.
  - Players who changed club or role are included.
  - FPL scoring rules can change between seasons, which affects the composites.
  - League-wide scaling is not run here: it needs one pool across positions, and section 4 already found it no better.

# 9. The two exams in plain words

Every method is judged on two exams. Both ask the same question: **if we hide who a player is, can the method pick him out of the crowd from a second, separate look at his numbers?** A method that does this well describes a player by what is stable about him, which is what "similar players" should rest on. Neither exam judges whether a player is good.

**Exam 1: halves (within this season).**
- **How:** split this season's gameweeks in two (odd and even, or first and second half). Build each player's profile from each half separately, then search for each half-profile among the other half's profiles.
- **What it rewards:** a description that is stable from week to week inside one season, at one club, in one role.
- **Weaknesses:**
  - Both halves share the same club, team-mates, manager and role. Statistics that describe the team (clean sheets, goals conceded) or that FPL builds from many actions (BPS, bonus, ICT) are stable within a season for team reasons, so they make a player easy to find without saying much about his own game.
  - Each half has about half the minutes, so profiles are noisier than the product's season profiles.
  - Odd/even halves share the same run of form; first/second halves share less, but have fewer players with enough minutes.

**Exam 2: cross-season (last season → this season).**
- **How:** build a profile from last season's FPL season totals, and search for it among this season's profiles.
- **What it rewards:** a description that survives a summer: a new season, often a new role, sometimes a new club.
- **Weaknesses:**
  - Last season's profile is a full season; this season's is 15 gameweeks.
  - Position is this season's, because FPL's past rows carry none.
  - Only players with a Premier League season behind them can be tested, so newly promoted or signed players are absent from the queries (but present as candidates).
  - FPL's scoring rules can change between seasons, which moves the composites.
  - Players who changed club or role are harder to find through no fault of the method. That is why the exam reports movers and stayers separately (section 11).

**Why both:** a method can do well on the halves exam by learning things that hold for a season and not beyond, so the halves exam alone flatters it. The cross-season exam catches that, but it is small and noisy. A method that wins both has found something real about the player.

**Metrics, the same on both exams:**
- **R@1, R@5, R@10:** how often the player is found first, in the top 5, in the top 10.
- **MRR:** the average of 1 / rank (1 = always first). This is the headline, because it uses the whole rank.
- **Top-10 overlap:** how much a player's 10 nearest others agree between the two looks (Jaccard).

All come with 95% bootstrap intervals over players, and every figure is shown next to its random expectation, because a smaller pool is easier to search.

**Overlap with small pools.** On the cross-season exam the overlap is computed among the players tested, so with few of them a top-10 list is nearly everyone. For example, 6 forwards at 900 gives an overlap of 1.0 for any method. The random expectation is printed beside it; read the gap, not the number.

# 10. Combined table (owner request, 2026-12-19)

`uv run python -m ml.eval.thresholds --fixed 900`, `uv run python -m ml.eval.crossseason --this-minutes 405 900`, then `uv run python -m ml.eval.combined`.

**Reading the table:**
- **MRR (95% CI):** halves is odd/even gameweeks, all positions; cross-season is 2025/26 totals (900+ minutes) against this season's pool.
- **vs V1:** the paired MRR difference from V1 on the same players.
- **Verdict:** the decision rule (ML_ROADMAP section 5), applied by `ml.eval.combined.verdict`.
- **The new method,** "V1 all stats minus composites and team stats" (`v1_football`): V1's method on the 16 per-90 statistics left after removing BPS, bonus, ICT, influence, creativity, threat, clean sheets, goals conceded and expected goals conceded.

**Main setting: 900 season minutes (V1's threshold)**

Halves: 137 players (of 153 covered). Cross-season: 102 players.

| Method | Halves MRR (95% CI) | Halves vs V1 | Cross-season MRR (95% CI) | Cross-season vs V1 | Wins on both |
|---|---|---|---|---|---|
| Random | 0.12 | | 0.10 | | |
| V1 exact | 0.24 (0.20–0.29) |  | 0.29 (0.23–0.35) |  | (baseline) |
| V1 all stats | 0.26 (0.21–0.31) | +0.01 (-0.02 to +0.05) | 0.27 (0.21–0.33) | -0.02 (-0.08 to +0.04) | no |
| V1 all stats minus composites and team stats | 0.24 (0.19–0.28) | -0.01 (-0.04 to +0.02) | 0.28 (0.22–0.34) | -0.01 (-0.07 to +0.04) | no |
| Cosine | 0.28 (0.23–0.34) | +0.04 (-0.00 to +0.08) | 0.30 (0.24–0.36) | +0.01 (-0.06 to +0.07) | no: not separated from V1 |
| PCA then Euclidean | 0.27 (0.22–0.32) | +0.02 (-0.02 to +0.07) | 0.29 (0.23–0.36) | +0.00 (-0.06 to +0.07) | no: not separated from V1 |

**Second setting: automatic 30% threshold (405 minutes at gameweek 15)**

Halves: 266 players (of 289 covered). Cross-season: 188 players.

| Method | Halves MRR (95% CI) | Halves vs V1 | Cross-season MRR (95% CI) | Cross-season vs V1 | Wins on both |
|---|---|---|---|---|---|
| Random | 0.07 | | 0.06 | | |
| V1 exact | 0.16 (0.13–0.18) |  | 0.19 (0.15–0.23) |  | (baseline) |
| V1 all stats | 0.20 (0.16–0.23) | +0.04 (+0.01 to +0.06) | 0.19 (0.15–0.23) | +0.00 (-0.04 to +0.04) | no: not separated from V1 |
| V1 all stats minus composites and team stats | 0.16 (0.14–0.19) | +0.00 (-0.02 to +0.03) | 0.18 (0.15–0.22) | -0.01 (-0.04 to +0.02) | no |
| Cosine | 0.20 (0.17–0.24) | +0.04 (+0.02 to +0.07) | 0.19 (0.15–0.23) | +0.00 (-0.04 to +0.05) | no: not separated from V1 |
| PCA then Euclidean | 0.21 (0.17–0.24) | +0.05 (+0.02 to +0.08) | 0.20 (0.15–0.24) | +0.01 (-0.03 to +0.05) | no: not separated from V1 |

**What it means:**
- **No method passes the decision rule.** At either threshold, none separates from V1 on either exam.
- **The halves gain of "all stats" comes from the composites and team statistics.** Remove them (`v1_football`) and the gain disappears: +0.00 on halves at 405, against +0.04 with them. The same method gains nothing across seasons either. So those statistics make a player easy to find within a season without carrying over to the next.
- **The other two methods, cosine and PCA,** gain on the halves exam at 405 (+0.04, +0.05, both clear on the paired test) and gain nothing across seasons. Under the rule that is "not separated", and in plain words **the exams do not agree.** On neither exam do the intervals separate from V1's.
- **V1's 7 statistics hold up as well as anything across seasons.**

# 11. Movers and stayers (cross-season exam)

FPL's past-season rows carry no club. Each player's `team_join_date` (the day he joined his current club), read from the archived bootstrap and never stored, sorts the queries into three groups:
- **Stayers:** joined before 2025/26 began (15 August 2025).
- **Movers:** joined after it ended (24 May 2026), so a different club last season.
- **Mid-season movers:** joined during 2025/26, so last season's totals mix two clubs.

**Limits:** a loan's join date is the loan's; a player who left and came back has his latest join date; a promoted or relegated club counts as the same club.

| Threshold | Players tested | Stayers | Movers | Mid-season movers |
|---|---|---|---|---|
| 900 | 102 | 79 | 12 | 11 |
| 405 | 188 | 138 | 30 | 20 |

**MRR, V1 exact (random in brackets):**

| Threshold | Stayers | Movers | Mid-season movers |
|---|---|---|---|
| 900 | 0.28 (0.10) | 0.28 (0.10) | 0.34 (0.11) |
| 405 | 0.19 (0.06) | 0.11 (0.05) | 0.25 (0.07) |

**What it means:**
- **At 405, movers are harder to find** (MRR 0.11 against 0.19 for stayers), as a new club and role would predict. At 900 the 12 movers are as findable as stayers, but the interval is wide (0.15 to 0.46).
- **Cosine does clearly better than V1 on movers:** +0.11 at 405 (+0.02 to +0.22) and +0.25 at 900 (+0.05 to +0.48). It compares the *shape* of a profile, not its size, so it may survive a change in how much a player does at a new club.
  - With 12 to 30 players this is a lead, not a finding.
  - Cosine is clearly *worse* on mid-season movers at 405 (−0.11).
  - It is no better than V1 on stayers.
- **Stayers carry the exam** (75 to 77% of queries), so the "all players" row is mostly a stayers result.

Full per-position, per-group results with R@1/5/10, MRR and overlap (each with its interval) are in `ml/eval/results/crossseason-*.md`, which is git-ignored.

# 12. What this suggests for V2 (for the owner's decision; nothing is changed)

1. **Threshold.** Below 900 the quality relative to random is unchanged and coverage almost doubles. The automatic 30% rule tracks the season without a fixed number. Re-check at gameweeks 20, 25 and 38 before choosing.
2. **Features.** Neither "all stats" nor "all stats minus composites and team stats" earns its place: the first helps only within a season, the second helps on neither exam. V1's 7 statistics stay the working set.
3. **Next methods.** Shrinkage (pulling low-minute profiles towards the position average) is the natural next step for a lower threshold. Cosine's lead on movers is worth re-testing at gameweek 20, when more movers qualify. Every one is judged by the decision rule.

# 13. Stage 3, step 1: shrinkage and the fair re-test (2026-12-19)

`uv run python -m ml.experiments.stage3` (NumPy only). Every method here uses V1's 7 statistics (5 for goalkeepers). V1 and the app are unchanged.

## 13.1 What shrinkage does, in plain words

A per-90 number from 300 minutes is much less certain than one from 1,500 minutes. Shrinkage replaces each number with a better guess, a mix of the player's own number and his position's average:

estimate = w × player's number + (1 − w) × position average, where w = minutes ÷ (minutes + k)

- **k, the strength, is in "pseudo-minutes".** A player with k minutes is pulled halfway to the average; one with ten times k is pulled about 9%.
- **"One strength":** a single k for all statistics, picked from 0, 45, 90, 180, 360, 720 or 1,440.
- **"Per statistic" (empirical Bayes):** each statistic's k comes from how noisy it is compared with how much players really differ: k = 90 × noise ÷ real spread.
  - The noise is measured from how much a player's two halves disagree.
  - The real spread is the observed spread minus that noise.
  - One multiplier (0, 0.25, 0.5, 1, 2 or 4) is then tuned; 1 is pure empirical Bayes.
- **Both grids include 0,** so tuning can switch shrinkage off.

**Decisions and why:**
- **Scaling after shrinkage uses V1's own scale** (the observed pool's mean and SD). Re-standardising the shrunk numbers by their own spread would undo the pull for any statistic where everyone is pulled alike, and a statistic that is mostly noise would get its full weight back. Keeping V1's scale also keeps "1 SD" meaning the same thing in the explanations.
- **Tuning uses training players only.** Each exam splits players into 5 folds. For each fold, the noise, the average, the strength (and PCA, where used) are fitted on the other 4 folds' players, and only the fifth is scored. The tuning score is the exam's own retrieval among those training players.
  - Tests check that no fit sees a scored player.
  - They also check that changing a held-out player's numbers does not change what the fold learned.
- **Shrunk cosine and PCA use the per-statistic version.** I fixed that choice before seeing any results.

## 13.2 Combined table

The fair re-test rows are "Cosine, V1's 7 stats" and "PCA then Euclidean, V1's 7 stats". The earlier cosine and PCA rows (section 10) used all 25 statistics.

**900 season minutes**

Halves: 137 players (of 153 covered). Cross-season: 102 players.

| Method | Halves MRR (95% CI) | Halves vs V1 | Cross-season MRR (95% CI) | Cross-season vs V1 | Wins on both |
|---|---|---|---|---|---|
| Random | 0.12 | | 0.10 | | |
| V1 exact | 0.24 (0.20–0.29) |  | 0.29 (0.23–0.35) |  | (baseline) |
| V1 + shrinkage (one strength) | 0.25 (0.20–0.29) | +0.00 (-0.01 to +0.02) | 0.30 (0.24–0.36) | +0.01 (-0.01 to +0.03) | no: not separated from V1 |
| V1 + shrinkage (per statistic) | 0.26 (0.22–0.31) | +0.02 (-0.02 to +0.06) | 0.32 (0.25–0.38) | +0.03 (-0.02 to +0.07) | no: not separated from V1 |
| Cosine, V1's 7 stats | 0.25 (0.21–0.30) | +0.01 (-0.01 to +0.03) | 0.30 (0.24–0.37) | +0.01 (-0.03 to +0.06) | no: not separated from V1 |
| Cosine, V1's 7 stats + shrinkage | 0.27 (0.22–0.32) | +0.02 (-0.01 to +0.06) | 0.32 (0.26–0.38) | +0.03 (-0.02 to +0.08) | no: not separated from V1 |
| PCA then Euclidean, V1's 7 stats | 0.22 (0.19–0.26) | -0.02 (-0.04 to +0.00) | 0.29 (0.23–0.36) | +0.00 (-0.02 to +0.03) | no |
| PCA then Euclidean, V1's 7 stats + shrinkage | 0.26 (0.22–0.31) | +0.02 (-0.01 to +0.05) | 0.31 (0.25–0.37) | +0.02 (-0.03 to +0.08) | no: not separated from V1 |

**Automatic 30% threshold (405 minutes at gameweek 15)**

Halves: 266 players (of 289 covered). Cross-season: 188 players.

| Method | Halves MRR (95% CI) | Halves vs V1 | Cross-season MRR (95% CI) | Cross-season vs V1 | Wins on both |
|---|---|---|---|---|---|
| Random | 0.07 | | 0.06 | | |
| V1 exact | 0.16 (0.13–0.18) |  | 0.19 (0.15–0.23) |  | (baseline) |
| V1 + shrinkage (one strength) | 0.16 (0.14–0.19) | +0.01 (-0.01 to +0.02) | 0.19 (0.15–0.23) | +0.00 (-0.01 to +0.02) | no: not separated from V1 |
| V1 + shrinkage (per statistic) | 0.17 (0.14–0.19) | +0.01 (-0.01 to +0.03) | 0.19 (0.16–0.23) | +0.01 (-0.02 to +0.04) | no: not separated from V1 |
| Cosine, V1's 7 stats | 0.16 (0.13–0.18) | -0.00 (-0.02 to +0.01) | 0.18 (0.15–0.22) | -0.00 (-0.02 to +0.02) | no |
| Cosine, V1's 7 stats + shrinkage | 0.18 (0.15–0.21) | +0.02 (-0.00 to +0.05) | 0.21 (0.17–0.25) | +0.02 (-0.00 to +0.05) | no: not separated from V1 |
| PCA then Euclidean, V1's 7 stats | 0.17 (0.14–0.19) | +0.01 (-0.01 to +0.02) | 0.17 (0.14–0.21) | -0.01 (-0.03 to +0.00) | no |
| PCA then Euclidean, V1's 7 stats + shrinkage | 0.15 (0.13–0.18) | -0.00 (-0.03 to +0.02) | 0.17 (0.14–0.20) | -0.02 (-0.04 to +0.01) | no |

## 13.3 What it means

- **No variant passes the decision rule.** None separates from V1 on either exam.
- **Cosine's and PCA's earlier within-season edge came from the extra statistics, not the method.** On V1's 7 statistics:
  - cosine goes from +0.04 to −0.00 at 405, and from +0.04 to +0.01 at 900;
  - PCA goes from +0.05 to +0.01 at 405, and from +0.02 to −0.02 at 900.

  This fits section 10: the gain came from FPL composites and team statistics.
- **Shrinkage gives small gains on both exams, none of them clear.**
  - Per statistic: +0.01 / +0.01 at 405 and +0.02 / +0.03 at 900 (halves / cross-season).
  - Cosine with shrinkage is the best variant at both thresholds (+0.02 / +0.02 and +0.02 / +0.03), and its paired lower bounds sit just below zero. It is the one to watch at the gameweek 20 re-run.
- **Does shrinkage help most at the lower threshold? No, not on this data.**
  - The expectation was that low-minute players are the noisiest, so the pull would matter most at 405. The gains are, if anything, slightly larger at 900.
  - **Likely reason:** at 405 the halves exam's profiles have about 190–216 minutes per half for the least-used players, so shrinkage pulls most of them hard and they bunch near the average, where they are harder to tell apart.
  - **Tuning is unstable** (13.4), which says the retrieval score barely changes with the strength: there is little signal to tune on.
- **Movers and stayers:**
  - At 405, shrinkage lifts movers a little (0.11 to 0.14, +0.02, not clear).
  - Cosine with shrinkage is clearly better than V1 on stayers at 405 (+0.04, interval +0.00 to +0.07).
  - Shrunk PCA is clearly worse on the 20 mid-season movers (−0.09).
  - All mover groups have 11 to 30 players.
- **Unshrunk cosine on 7 statistics is clearly worse on movers** at 405 (−0.02), the opposite of section 11's lead for cosine on all 25 statistics. That lead depended on the extra statistics too.

## 13.4 Strengths chosen

Each fold tunes its own strength. Per position there are 10 choices on the halves exam (2 splits × 5 folds) and 5 on the cross-season exam. They scatter across almost the whole grid. For example, V1 per statistic for DEF at 405 on the halves exam picked 4×, 2×, 1×, 0.5×, 0.5×, 0.5×, 2×, 4×, 0.5× and 0.5×. Every fold's choice is in the results file.

Read plainly: the exams cannot tell the strengths apart, so a chosen strength should not be read as a finding. This is the main weakness of the step.

## 13.5 Explanations still work: a worked example (synthetic data)

This example uses two statistics, one position pool of four players, and the position average (tackles 2.0, xG 0.30). The strengths are k = 180 pseudo-minutes for tackles and 900 for xG.

| Player | Minutes | Tackles per 90, observed → shrunk | xG per 90, observed → shrunk |
|---|---|---|---|
| Query | 180 | 3.00 → 2.50 (pulled halfway: minutes = k) | 0.10 → 0.27 |
| Candidate | 1,800 | 1.00 → 1.09 | 0.50 → 0.43 |

V1's explanation code (`backend/similarity/explain.py`, unchanged) runs on the shrunk values, put on V1's scale. `ml/experiments/explain_shrunk.py` adds the observed values to each line:

- Differs on: "Tackles (estimated) per 90: 2.50 vs 1.09 (candidate much lower; 74% of the difference); observed 3.00 vs 1.00"
- Differs on: "xG (estimated) per 90: 0.27 vs 0.43 (candidate higher; 26% of the difference); observed 0.10 vs 0.50"

The shares still add up to 100%, and the per-statistic terms still sum to the squared distance (tested). The scout sees both the estimate the match used and the raw number.

## 13.6 Tests

`tests/ml_eval/test_shrinkage.py`, 15 tests on synthetic data:
- **The formula.**
- **Recovering a known noise and spread.**
- **The scaling decision.**
- **A case where shrinkage clearly helps:** four mostly-noise statistics and half the players with few minutes. MRR rises by more than 0.15 (0.42 to 0.73 in the simulation), for V1, cosine and PCA alike.
- **A case where it changes almost nothing:** all players with 1,500+ minutes. Every weight stays above 0.9, and MRR is the same within 0.03.
- **Tuning can switch shrinkage off.**
- **The leakage checks on both exams.**
- **The fair re-test uses only V1's statistics.**
- **The worked example above.**

# 14. Stage 3, step 2: Mahalanobis and the hybrid (2026-12-19)

`uv run python -m ml.experiments.stage3` now runs steps 1 and 2 together, so this table repeats step 1's rows. They reproduce exactly. NumPy only, V1's 7 statistics, V1 and the app unchanged.

## 14.1 The methods, in plain words

- **Mahalanobis distance.** V1 treats every statistic as separate, so two that move together (xG and goals, CBI and recoveries) count the same information twice. Mahalanobis divides out that overlap using the statistics' covariance in the position pool.
  - The covariance is estimated on training players only, fold by fold.
  - It is computed as ordinary distance after "whitening" the statistics (multiplying by Σ^(−1/2)).
  - A tiny ridge keeps the covariance invertible.
  - It is run with and without the per-statistic shrinkage from step 1.
- **Euclidean plus cosine hybrid.** Euclidean compares how much a player does; cosine compares the mix of what he does. The hybrid blends them: α × Euclidean + (1 − α) × cosine, each divided by its median distance among training players so the two are on the same footing.
  - α runs from 0 (pure cosine) to 1 (pure Euclidean, close to V1) in steps of 0.1.
  - It is tuned per fold on training players only, by the exam's own retrieval.
  - Ties go to the larger α.

## 14.2 Combined table, steps 1 and 2

**900 season minutes**

Halves: 137 players (of 153 covered). Cross-season: 102 players.

| Method | Halves MRR (95% CI) | Halves vs V1 | Cross-season MRR (95% CI) | Cross-season vs V1 | Wins on both |
|---|---|---|---|---|---|
| Random | 0.12 | | 0.10 | | |
| V1 exact | 0.24 (0.20–0.29) |  | 0.29 (0.23–0.35) |  | (baseline) |
| V1 + shrinkage (one strength) | 0.25 (0.20–0.29) | +0.00 (-0.01 to +0.02) | 0.30 (0.24–0.36) | +0.01 (-0.01 to +0.03) | no: not separated from V1 |
| V1 + shrinkage (per statistic) | 0.26 (0.22–0.31) | +0.02 (-0.02 to +0.06) | 0.32 (0.25–0.38) | +0.03 (-0.02 to +0.07) | no: not separated from V1 |
| Cosine, V1's 7 stats | 0.25 (0.21–0.30) | +0.01 (-0.01 to +0.03) | 0.30 (0.24–0.37) | +0.01 (-0.03 to +0.06) | no: not separated from V1 |
| Cosine, V1's 7 stats + shrinkage | 0.27 (0.22–0.32) | +0.02 (-0.01 to +0.06) | 0.32 (0.26–0.38) | +0.03 (-0.02 to +0.08) | no: not separated from V1 |
| PCA then Euclidean, V1's 7 stats | 0.22 (0.19–0.26) | -0.02 (-0.04 to +0.00) | 0.29 (0.23–0.36) | +0.00 (-0.02 to +0.03) | no |
| PCA then Euclidean, V1's 7 stats + shrinkage | 0.26 (0.22–0.31) | +0.02 (-0.01 to +0.05) | 0.31 (0.25–0.37) | +0.02 (-0.03 to +0.08) | no: not separated from V1 |
| Mahalanobis, V1's 7 stats | 0.23 (0.19–0.28) | -0.01 (-0.03 to +0.01) | 0.23 (0.17–0.29) | -0.06 (-0.10 to -0.03) | no |
| Mahalanobis, V1's 7 stats + shrinkage | 0.25 (0.20–0.29) | +0.00 (-0.03 to +0.03) | 0.27 (0.21–0.33) | -0.02 (-0.08 to +0.03) | no |
| Euclidean + cosine hybrid, V1's 7 stats | 0.24 (0.20–0.29) | +0.00 (-0.01 to +0.02) | 0.29 (0.22–0.36) | -0.00 (-0.03 to +0.03) | no |

**Automatic 30% threshold (405 minutes at gameweek 15)**

Halves: 266 players (of 289 covered). Cross-season: 188 players.

| Method | Halves MRR (95% CI) | Halves vs V1 | Cross-season MRR (95% CI) | Cross-season vs V1 | Wins on both |
|---|---|---|---|---|---|
| Random | 0.07 | | 0.06 | | |
| V1 exact | 0.16 (0.13–0.18) |  | 0.19 (0.15–0.23) |  | (baseline) |
| V1 + shrinkage (one strength) | 0.16 (0.14–0.19) | +0.01 (-0.01 to +0.02) | 0.19 (0.15–0.23) | +0.00 (-0.01 to +0.02) | no: not separated from V1 |
| V1 + shrinkage (per statistic) | 0.17 (0.14–0.19) | +0.01 (-0.01 to +0.03) | 0.19 (0.16–0.23) | +0.01 (-0.02 to +0.04) | no: not separated from V1 |
| Cosine, V1's 7 stats | 0.16 (0.13–0.18) | -0.00 (-0.02 to +0.01) | 0.18 (0.15–0.22) | -0.00 (-0.02 to +0.02) | no |
| Cosine, V1's 7 stats + shrinkage | 0.18 (0.15–0.21) | +0.02 (-0.00 to +0.05) | 0.21 (0.17–0.25) | +0.02 (-0.00 to +0.05) | no: not separated from V1 |
| PCA then Euclidean, V1's 7 stats | 0.17 (0.14–0.19) | +0.01 (-0.01 to +0.02) | 0.17 (0.14–0.21) | -0.01 (-0.03 to +0.00) | no |
| PCA then Euclidean, V1's 7 stats + shrinkage | 0.15 (0.13–0.18) | -0.00 (-0.03 to +0.02) | 0.17 (0.14–0.20) | -0.02 (-0.04 to +0.01) | no |
| Mahalanobis, V1's 7 stats | 0.14 (0.12–0.17) | -0.01 (-0.03 to -0.00) | 0.17 (0.13–0.20) | -0.02 (-0.04 to -0.00) | no |
| Mahalanobis, V1's 7 stats + shrinkage | 0.15 (0.12–0.17) | -0.01 (-0.03 to +0.01) | 0.18 (0.15–0.22) | -0.00 (-0.04 to +0.03) | no |
| Euclidean + cosine hybrid, V1's 7 stats | 0.15 (0.13–0.18) | -0.00 (-0.01 to +0.00) | 0.18 (0.15–0.22) | -0.00 (-0.01 to +0.00) | no |

## 14.3 What it means

- **Neither method passes the decision rule.**
- **Mahalanobis is clearly worse than V1:**
  - −0.06 across seasons at 900 (−0.10 to −0.03);
  - −0.01 and −0.02 on the two exams at 405, both clear;
  - shrinkage reduces the loss but doesn't remove it.

  Likely reason: the covariance comes from 13 to 105 players per position and amplifies tiny, noisy directions. Whitening gives a direction with almost no variance the same weight as tackles, so noise there is magnified.
- **The hybrid ties V1:** +0.00 / −0.00 at 900, and −0.00 / −0.00 at 405, with tight intervals.
- **Movers and stayers:**
  - Mahalanobis with shrinkage does better than V1 on the 30 movers at 405 (+0.05, interval −0.00 to +0.11) and on the 12 at 900 (+0.05, not clear).
  - Plain Mahalanobis is clearly worse on stayers at both thresholds (−0.03 at 405, −0.06 at 900).
  - The hybrid tracks V1 on every group.

## 14.4 Is the hybrid's tuned weight stable? No.

Each fold's α (10 per position on the halves exam, 5 on the cross-season exam) covers most of the range:
- **Halves exam at 405:** GKP stays between 0.7 and 1, leaning Euclidean. DEF runs from 0.1 to 1. FWD sits mostly at 0 to 0.4, leaning cosine.
- **Halves exam at 900:** every position runs from 0 or 0.1 up to 0.9 or 1.
- **Cross-season exam at 900:** GKP picks 0 to 0.1 in four folds and 0.8 in one; DEF picks 0.8 to 1.

As with shrinkage (section 13.4), the exams barely tell the settings apart, which is why the tuned hybrid lands on V1's result. The every-fold values are in the results file.

## 14.5 Tests

`tests/ml_eval/test_step2.py`, 9 tests on synthetic data:
- **Whitening reproduces the Mahalanobis formula.**
- **A duplicated statistic counts once,** not twice.
- **Mahalanobis is fitted on training rows only.**
- **The hybrid's ends are exactly Euclidean and exactly cosine.**
- **Known answers for the blend:** tuning picks Euclidean (α ≥ 0.8) when only size tells players apart, and cosine (α ≤ 0.2) when only shape is stable.
- **The hybrid's tuning never sees scored players on either exam.** On the cross-season exam, held-out players also leave the candidate pool.
- **Mahalanobis with shrinkage runs on both exams.**

# 15. Where the method search stands (2026-12-19)

Ten variants have now been scored against V1 on both exams at two thresholds: all statistics, all minus composites, cosine, PCA, shrinkage (two forms), Mahalanobis (two forms) and the hybrid. None passes the decision rule. All of those on V1's 7 statistics sit within about ±0.03 MRR of V1, except Mahalanobis, which is worse.

The intervals are about ±0.03 to ±0.06 wide. On 15 gameweeks of data, the limit is the data, not the method. The search pauses until the gameweek 20 re-run (ML_ROADMAP, Stage 3).
