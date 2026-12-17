# PL-Dashboard
## Similarity Model

**Version:** 0.2.1  
**Status:** Draft, for review  
**Related Documents:** ROADMAP.md (7.3, 7.4), FEATURE_ENGINEERING.md (v0.1), EDA_REPORT.md (v0.1.1), ANALYTICAL_FEASIBILITY.md (v0.2, sections 5, 6, 8 and 9), REQUIREMENTS.md (FR-22 to FR-30, FR-67, NFR-27, NFR-28, NFR-30), ACCEPTANCE_CRITERIA.md (AC-121, AC-122)  
**Phase:** 5.3 — Similarity Model Development

---

**How to read this version.** It contains two kinds of evidence, kept apart:
- **The primary result** (sections 2–4): the analysis whose decision rule was fixed before the run. It is unchanged in v0.2 apart from wording and the corrections marked **Correction (v0.2)** or **Correction (v0.2.1)** in place. The original text is kept next to each correction.
- **Post-hoc robustness analyses** (section 5): added after a methodological audit of v0.1, findings F1–F9. They test the primary result. They do not replace it, and none of them was fixed before the run.

Section 11 lists every correction to v0.1 and to v0.2. All findings are scoped to dataset 3 (2026/27, gameweeks 1–15).

---

# 1. Summary

## 1.1 Primary result (pre-registered)

**Result: inconclusive.** Under the pre-registered rule, the experiments cannot tell the candidate similarity configurations apart, in any position.

**No algorithm is recommended.** This follows the rule fixed before the run (section 2.3) and the approved instruction for 5.3: "A documented inconclusive result is better than an unjustified winner." In every position:
- the group of configurations not distinguished from the most stable one has **14 to 77** members (9 to 39 in the post-hoc check, section 3.2);
- the shortlist rule allows at most 3.

**What the experiments do establish:**
1. **DEF and MID:** every one of the 192 configurations beats both FR-67 baselines (ICT per 90 and random selection).
2. **GKP and FWD:** only 30 and 14 configurations beat both baselines (AC-121 test). This matches ANALYTICAL_FEASIBILITY recommendation 9.7.
   > **Correction (v0.2):** these 30 and 14 passes use intervals that are not adjusted for testing 192 configurations. After adjustment (section 5.4), **no** GKP or FWD configuration demonstrates that it beats both baselines. Point 1 (DEF and MID) survives adjustment.
   >
   > **Correction (v0.2.1):** the point-estimate means of 151 GKP and 170 FWD configurations do exceed both baseline means. Whether AC-121's "shall exceed" refers to the point estimate or to statistical evidence is unresolved (section 9, decision 11).
3. **The feature set changes match lists the most.** On average, changing only the set keeps 63–70% of matches. Changing only the metric or the normalisation keeps 78–82%.
4. **Reliability weighting gives the highest stability in every position, but the comparison is circular** (section 3.2). Excluding it changes the top configuration but not the outcome, which remains inconclusive.
5. **Euclidean distance concentrates each match's explanation in fewer features than Manhattan.** That is relevant to FR-26 and NFR-28, but it doesn't make Euclidean more stable.
   > **Correction (v0.2.1):** the two shares are not the same quantity. Euclidean shares are of the squared distance and Manhattan shares of the distance itself, and squaring concentrates shares mechanically (section 4.2).
6. **Changing the minutes level changes many matches:** between 450+ and 900+ pools, the median outfield Jaccard overlap is 0.37–0.50 (54–67% of matches kept). This is consistent with E8.

## 1.2 Post-hoc robustness analyses (not pre-registered)

| Analysis | Audit finding | Effect on the primary result |
|---|---|---|
| Multiplicity adjustment (5.4) | F1 | **DEF and MID:** all 192 configurations still beat both baselines. **GKP and FWD:** none does on the adjusted test, though most point estimates exceed both baselines (section 6). |
| Subsampling with re-selection (5.5) | F2 | The outcome is inconclusive in 84% (GKP), 99% (DEF), ≈100% (MID) and 90% (FWD) of 2,000 subsamples. The selected configuration is unstable, especially for GKP and FWD. |
| Neighbour ties (5.1) | F9 | No change to any outcome, reference or group size in these experiments |
| Robust scaling (5.2) | F8 | Robust scaling drops DEF `goals_scored` in every per-half pool, which v0.1 did not disclose. Comparing the scalings on common features, DEF is still inconclusive. |
| Group ablations (5.3) | F7 | Removing a correlated group changes match lists substantially. Stability effects are small and mixed. |
| Exact explanations (4.2) | F3 | The cosine explanation figures in v0.1 were wrong and are replaced. The Euclidean and Manhattan figures are unchanged. |
| Missing-value handling (2.4) | F4–F6 | A rule is now implemented and tested. It excludes no one on dataset 3. |

**What is still not concluded:** no configuration is selected, no production default is set, and no finding here is evidence of footballing quality or scouting usefulness (section 6). AC-122 is outstanding. Every finding applies to dataset 3 (2026/27, gameweeks 1–15) only and is not generalised to a full season or to future seasons.

**What would distinguish the configurations** (section 8):
- the AC-122 football review (ANALYTICAL_FEASIBILITY recommendation 9.8);
- a season-end rerun;
- reliability weights estimated on data the stability test doesn't use.

These belong to 5.4 and later. Nothing in this document selects a method, feature set, normalisation, weighting, minimum-minutes rule or similarity configuration. ANALYTICAL_FEASIBILITY section 8 decisions 1–6 stay open. Section 9 lists every unresolved decision.

---

# 2. Method (primary analysis)

## 2.1 Reproducing the run

| Item | Value |
|---|---|
| Command | `uv run python -m analysis.similarity` (experimental code in `analysis/similarity/`; not C6) |
| Dataset read | **Version 3** (2026/27, final gameweeks 1–15), read-only through the temporary `analysis/eda/source.py` |
| Feature sets | Phase 5.2 candidate sets B0–B3, reused from `analysis.features` (FEATURE_ENGINEERING section 5) |
| Configuration | `analysis/similarity/config.py`, recorded in full in the manifest; seed **20261217**; 1,000 bootstrap resamples |
| Outputs | **12** aggregate tables in `data/analysis/similarity/dataset-3/` (git-ignored, BR-11), with `manifest.json` |
| Output digest (v0.2 run) | `5f7fb508e745173e71141e1bf6d73ea44b7cf5b2e99ed7478e9c79d5c4ae74de` (identical on repeated runs) |
| Output digest (v0.1 run, archived) | `a49faa8ac8bc2fc1e43a9072d91bf5c398d5bf83f7aab4ed121d0a54fe671858` |

**Differences between the v0.1 and v0.2 runs:**
- **10 of the 11 v0.1 tables are byte-identical,** including every table behind the primary result: `stability`, `stability_baselines`, `selection`, `stability_by_factor`, `sensitivity`, `minutes_level`, `feature_relevance`, `feature_relevance_stability`, `missing_check` and `positional_compatibility`.
- **`separation_explainability` changed:** the cosine explanation is corrected (section 4.2), and the columns `contribution_basis`, `contribution_pairs`, `contribution_pairs_skipped` and `decomposition_max_abs_error` are added.
- **`missing_exclusions` is new** (section 2.4).

The v0.1 outputs, report and code are archived, with SHA-256 checksums, in `data/analysis/similarity/dataset-3-v0.1/` (git-ignored).

**Code version (v0.2.1 disclosure):** every Phase 5.3 manifest, primary and post-hoc, records git commit `df299bc` with `git_dirty: true`. The Phase 5.3 analysis code was uncommitted when these outputs were produced, so the manifests do not identify the exact code version. They do record the configuration, seeds, dataset, environment and output hashes.

This document reports aggregates only: no player names or player IDs.

## 2.2 Configurations compared

Each configuration is one feature set × one normalisation × one metric × one weighting. That gives **192 per position**, always computed within one FPL position (FR-22).

| Factor | Values |
|---|---|
| Feature set | B0 (proposed baseline), B1 (+ FPL indices), B2 (+ team defence), B3 (+ recommendation 9.4 exclusions) |
| Normalisation, within the pool | z-score, min-max, robust (median and IQR), percentile rank. A feature that is undefined under a method (IQR = 0) is dropped for that configuration and recorded. |
| Metric | Euclidean, Manhattan, cosine, **hybrid**: candidates ordered by the average of their Euclidean and cosine ranks, ties by Euclidean distance |
| Weighting | **Equal**; **category** (equal total weight per category: attacking, defensive, goalkeeping, team defence, FPL scoring); **reliability** (each feature weighted by its split-half ρ, with negative values set to 0) |

**Notes:**
- Hard filters (position and minutes) apply to every configuration. Hybrids that use clustering are left to 5.5, as approved.
- Ties in a neighbour list are broken by row order, so runs are deterministic.
  > **Correction (v0.2, F9 disclosure):** "row order" is the internal player key, so ties favour players with lower keys. The hybrid sums **ordinal** ranks, so tied distances get different ranks. Section 5.1 shows neither choice changed any result in these experiments on dataset 3.
- User-adjustable weights (FR-27, P1) are out of scope.

## 2.3 Decision rule, fixed before the run

Recorded in `config.py` before any result was seen:
1. **Baseline test:** a configuration passes for a position when the paired player-bootstrap 95% interval of (its mean Jaccard − ICT baseline mean) lies above 0, **and** the interval of its mean Jaccard lies above the exact random expectation (AC-121, FR-67).
2. **Reference:** among passing configurations, the one with the highest mean Jaccard is the reference. Any passing configuration whose paired interval of (its mean − the reference's) includes 0 is **not distinguished** from it.
3. **Outcome:**
   - **"shortlist"** if at most 3 configurations are not distinguished;
   - **"inconclusive"** if more are;
   - **"none beats baselines"** if no configuration passes.

   No winner is named from point estimates.

**Notes on the rule:**
- **Wording (v0.2):** v0.1 called these configurations "indistinguishable". That overstated the claim. The rule shows only that the data do not distinguish them, not that they are equivalent. The table columns keep their original names (`indistinguishable_from_reference`, `indistinguishable`) so output hashes stay comparable.
- **The intervals are not adjusted for testing 192 configurations.** Section 5.4 adds an adjusted test as a post-hoc analysis. The rule itself is unchanged.

**Stability measure (FR-67):**
- Each player's top-K matches in odd gameweeks are compared with their top-K in even gameweeks, using the Jaccard overlap and its mean over players.
- K = 10 for DEF and MID, 5 for GKP and FWD.
- Players need 270+ minutes in each half: the primary threshold, as in ANALYTICAL_FEASIBILITY E4/E5. 360 and 450 are also run.
- **Random baseline:** the exact expected Jaccard of two random K-player lists, not a simulation.
- **ICT baseline:** nearest players on `ict_index` per 90, within the same position.

**Baseline check:** the ICT and random baselines reproduce E4: ICT 0.06, 0.08, 0.15 and 0.15 for DEF, MID, FWD and GKP; random 0.062, 0.058, 0.155 and 0.164.

## 2.4 Missing values (rule added in v0.2)

v0.1 relied on the observation that dataset 3 has no undefined features in any eligible pool. v0.2 adds an explicit rule, implemented and tested, so that a future dataset cannot silently fill a gap with zero:
- **Season totals:** a NULL in any played match row (minutes > 0, or minutes NULL) makes that player's total NULL. A NULL in a zero-minute row is ignored. A recorded zero stays zero. A player with no match rows gets zeros.
- **Pools:** odd and even halves are filtered together, so every configuration compares the same players.
  - A feature missing for the whole pool is dropped from that pool.
  - A player missing any other usable feature is **excluded** from the pool.
  - Both are recorded in `missing_exclusions`.
- **Guards:** normalisation and neighbour search stop with an error if an undefined value reaches them.

This is an analysis rule for Phase 5.3 only. It is not an approved C6 production rule (section 9, decision 8).

**On dataset 3:** `player_match` has no NULLs (9,950 rows, 4,626 with minutes > 0). **No player and no feature is excluded in any of the 20 pools** (`missing_exclusions`). The 5.1 and 5.2 output digests are unchanged by this rule.

---

# 3. Stability and the decision rule (primary result)

## 3.1 Outcome (270+ per half)

| Position | Players | K | ICT baseline | Random | Range across 192 configurations | Passing baselines (unadjusted) | Not distinguished from best | **Outcome** |
|---|---|---|---|---|---|---|---|---|
| GKP | 20 | 5 | 0.150 | 0.164 | 0.111–0.296 | 30 | 29 | **Inconclusive** |
| DEF | 91 | 10 | 0.059 | 0.062 | 0.081–0.163 | **192** | 17 | **Inconclusive** |
| MID | 97 | 10 | 0.079 | 0.058 | 0.110–0.155 | **192** | 77 | **Inconclusive** |
| FWD | 21 | 5 | 0.153 | 0.155 | 0.133–0.286 | 14 | 14 | **Inconclusive** |

**Interpretation:**
- **DEF and MID clear AC-121 under any configuration.** Which configuration is best cannot be told from stability.
- **GKP and FWD clear it in only a minority of configurations:** 16% and 7%. Their best intervals are wide: 0.19–0.42 for GKP and 0.22–0.36 for FWD. With 20–21 players, the stability test has little power.
  > **Correction (v0.2):** "clear AC-121" here means passing the unadjusted rule. After multiplicity adjustment (section 5.4), DEF and MID still clear it in all 192 configurations, but GKP and FWD clear it in **none**.
  >
  > **Correction (v0.2.1):** both statements use the statistical reading of AC-121's "shall exceed": an interval or test, not the point estimate. On point estimates, 151 GKP and 170 FWD configurations exceed both baseline means. Which reading AC-121 uses is unresolved (section 9, decision 11).
- **Selection bias.** The "best" of 192 configurations is biased upward, so its lead over the rest is overstated. The rule's paired intervals are not adjusted for 192 comparisons, so the indistinguishable groups are, if anything, too small. That makes "inconclusive" the conservative reading.
  > **Correction (v0.2, F1 and F2):** the last two sentences are withdrawn as unproven.
  > - Not adjusting for 192 comparisons makes the **baseline passes too generous**: the GKP and FWD passes do not survive adjustment (section 5.4).
  > - Whether the not-distinguished groups are too small was never tested, so "inconclusive" was not shown to be the conservative reading.
  > - The post-hoc subsampling in section 5.5 finds that the inconclusive outcome persists when the best configuration is re-selected in each subsample. That is evidence that the outcome is not an artefact of choosing the best configuration on the full sample. **It is not a test of whether the original intervals cover the true values.**
- **The B0 configuration closest to ANALYTICAL_FEASIBILITY's reference** (z-score, Euclidean, equal weights) gives DEF 0.096, MID 0.126, GKP 0.167 and FWD 0.189. It passes the baselines for DEF and MID only. Its paired difference from each position's best lies entirely below 0 (upper bounds −0.011 to −0.036), but that best is itself one of 14–77 configurations not distinguished from one another.

## 3.2 Which factors matter for stability

Mean Jaccard at 270+ per half, averaged over the other three factors:

| Factor | Value | GKP | DEF | MID | FWD |
|---|---|---|---|---|---|
| Set | B0 | 0.209 | 0.106 | 0.128 | 0.200 |
| | B1 | 0.170 | 0.109 | 0.139 | 0.194 |
| | B2 | 0.192 | **0.123** | 0.127 | 0.196 |
| | B3 | 0.188 | 0.109 | 0.138 | 0.181 |
| Weighting | equal | 0.178 | 0.101 | 0.130 | 0.185 |
| | category | 0.181 | 0.104 | 0.133 | 0.185 |
| | reliability | **0.210** | **0.131** | **0.137** | **0.208** |
| Metric | Euclidean | 0.191 | 0.108 | 0.133 | 0.186 |
| | Manhattan | 0.206 | 0.115 | 0.129 | 0.193 |
| | cosine | 0.176 | 0.113 | 0.134 | 0.203 |
| | hybrid | 0.184 | 0.111 | 0.136 | 0.188 |
| Normalisation | z-score | 0.191 | 0.110 | 0.133 | 0.181 |
| | min-max | 0.186 | 0.110 | 0.127 | 0.201 |
| | robust | 0.199 | 0.117 | 0.136 | 0.181 |
| | percentile | 0.183 | 0.110 | 0.137 | 0.208 |

- **Metric and normalisation differences are small:** at most 0.03 for GKP, DEF and MID.
- **Reliability weighting is highest in every position.** All 17 configurations in DEF's not-distinguished group use it, and so do the references for every position.
- **Why that cannot be credited:** the reliability weights are the odd/even rank correlations of each feature, computed from the same halves the stability test compares. Weighting towards features that agree across halves mechanically raises agreement across halves.
- **Post-hoc check, labelled as such:** applying the same rule without the reliability-weighted configurations still gives **inconclusive** everywhere:

  | Position | Configurations | Passing | Not distinguished from best |
  |---|---|---|---|
  | GKP | 128 | 9 | 9 |
  | DEF | 128 | 128 | 27 |
  | MID | 128 | 128 | 39 |
  | FWD | 128 | 9 | 9 |
- **DEF B2:** adding team-defence statistics gives DEF the highest set average (0.123). This is stability, not individual relevance: team-defence statistics describe the club (recommendation 9.5), so their stability may partly reflect club context.
- **Note (v0.2, post-hoc disclosure, F8):** the DEF robust-scaling figures above are computed **without `goals_scored`**, which robust scaling drops in every DEF per-half pool. Section 5.2 compares the scalings on a common feature set.

## 3.3 Small samples (stricter per-half minimums)

| Position | 270: players / random / passing | 360 | 450 |
|---|---|---|---|
| GKP | 20 / 0.164 / 30 | 20 / 0.164 / 28 | 19 / 0.174 / 33 |
| DEF | 91 / 0.062 / 192 | 74 / 0.077 / 192 | 57 / 0.102 / 192 |
| MID | 97 / 0.058 / 192 | 74 / 0.077 / 190 | 44 / 0.137 / 105 |
| FWD | 21 / 0.155 / 14 | 15 / 0.232 / 102 | 9 / 0.471 / 28 |

"Passing" counts are unadjusted (section 2.3).

- Raising the per-half minimum raises every configuration's stability. For example, the MID median rises from 0.134 to 0.173 to 0.261.
- **It also raises the random baseline as pools shrink.** At 450 per half, only 105 MID configurations pass. FWD is down to 9 players, where 5 matches are more than half of the 8 other forwards.
- This repeats ANALYTICAL_FEASIBILITY finding 2 in section 5.2: more minutes help more than any change of method, but the gain over random grows slowly.

---

# 4. Sensitivity, explanation and robustness (full season)

## 4.1 How much each factor changes the matches

Mean Jaccard overlap between configurations that differ in **one factor only**, at 450+:

| Factor changed | GKP | DEF | MID | FWD | Share of matches kept* |
|---|---|---|---|---|---|
| **Feature set** | 0.52 | 0.46 | 0.47 | 0.54 | **63–70%** |
| Weighting | 0.67 | 0.60 | 0.71 | 0.70 | 75–83% |
| Metric | 0.67 | 0.65 | 0.65 | 0.68 | 79–81% |
| Normalisation | 0.68 | 0.65 | 0.64 | 0.69 | 78–82% |

\* 2J ÷ (1 + J), for the range of the four positions. At 900+ the overlaps are similar or higher (`sensitivity`).

**Extremes by pair of values:**
- **Closest:**
  - robust vs z-score: 0.80–0.84;
  - Euclidean vs hybrid: 0.79–0.80;
  - category vs equal weights: 0.76–0.85.
- **Furthest apart:**
  - B1 vs B2: 0.35–0.45;
  - cosine vs Manhattan: 0.50–0.54;
  - reliability vs equal weights: 0.46–0.64.

The feature set (open decision 1) therefore matters most for who is matched. That is consistent with ANALYTICAL_FEASIBILITY E7.

## 4.2 Explanation (FR-26, NFR-28) — corrected in v0.2

For each query and each of its top-K matches, each feature's share of the distance is measured. **v0.2 uses an exact, metric-specific decomposition.** For every metric except the hybrid, each feature's term is non-negative and the terms sum to the distance. Every pair is checked, and the run stops if any sum is off by more than 10⁻⁹.

| Metric | Feature f's term (weights w, values a and b) | What the shares add up to |
|---|---|---|
| Euclidean | w_f (a_f − b_f)² | the **squared** Euclidean distance |
| Manhattan | w_f \|a_f − b_f\| | the Manhattan distance |
| Cosine | ½ w_f (a_f/‖a‖_w − b_f/‖b‖_w)², where ‖x‖_w = √(Σ w x²) | the cosine distance, 1 − cos, exactly |
| Hybrid | none | no additive decomposition exists |

- **Checks:** the largest error across all pairs and both levels is 6.5×10⁻¹⁶ for cosine, 2.1×10⁻¹⁴ for Euclidean and 7.1×10⁻¹⁵ for Manhattan. No pair was skipped: no eligible player has a zero vector.
- **Zero-norm profiles:** cosine distance treats a zero-norm profile as distance 1 from every player, while the decomposition skips such pairs. There are 0 on dataset 3.
- **Shares across metrics are not the same quantity** (v0.2.1). Euclidean and cosine terms are squared differences; Manhattan terms are absolute differences. Squaring concentrates shares mechanically, so differences in concentration between Euclidean or cosine and Manhattan partly reflect the quantity measured, not only how the metric matches players.
- **What v0.1 got wrong:** it measured cosine as "the positive part of the weighted product". That quantity does not decompose the cosine distance, so the v0.1 cosine figures are **superseded**. The Euclidean and Manhattan definitions were already correct, and their figures are unchanged.

The table gives medians over configurations, at 450+:

| Metric | Top feature's share | Top 3 features' share | Effective number of features |
|---|---|---|---|
| Euclidean | 0.39–0.53 | **0.77–0.93** | 2.6–4.0 |
| Manhattan | 0.27–0.43 | 0.62–0.86 | 3.4–5.9 |
| Cosine (v0.2, exact) | 0.38–0.52 | 0.77–0.91 | 2.7–4.0 |
| ~~Cosine (v0.1, superseded)~~ | ~~0.33–0.47~~ | ~~0.74–0.93~~ | ~~2.9–4.4~~ |
| Hybrid | (no single decomposition) | | |

- **Euclidean concentrates a match's explanation in about three features**: the top 3 cover 77–81% outfield and 93% GKP. GKP sets have 4–9 features against 7–13 outfield, so GKP concentration partly reflects having fewer features.
- **Cosine, measured correctly, is about as concentrated as Euclidean:** 77–80% outfield and 91% GKP. v0.1 understated how concentrated it is.
- **Manhattan spreads it wider:** 62–68% outfield, as a share of the distance itself rather than its square (see above).
- **Shorter explanations are not shown to be better ones.** Whether they make sense is the AC-122 / method 6 review.
- **The hybrid has no single additive explanation.** It would need two explanations or a substitute (FR-26).

**How close matches are** (median of distance to the K-th match ÷ distance to the 1st − 1, at 450+):
- Euclidean 0.40–0.62; Manhattan 0.43–0.70.
- As in E10, the K-th match is typically only 40–70% further away than the first. That supports showing matches as a group, not as a precise ranking.
- Cosine distances are on a different scale and are not compared here. No eligible player has a zero-distance nearest match.

## 4.3 Minimum minutes (pool level; E8 repeated)

The same 900+ query players were matched from the 450+ pool and from the 900+ pool. Values are medians across the 192 configurations:

| Position | 450+ pool | 900+ pool | Overlap of match lists (range) | Share of 450+ matches under 900 minutes |
|---|---|---|---|---|
| GKP | 21 | 20 | 0.88 (0.73–0.97) | 5% |
| DEF | 102 | 65 | 0.50 (0.40–0.58) | 34% |
| MID | 128 | 55 | 0.37 (0.32–0.46) | 47% |
| FWD | 25 | 13 | 0.45 (0.35–0.61) | 38% |

The minimum-minutes rule (FR-28, open decision 5) changes outfield matches about as much as the feature set does, **under every configuration**.

## 4.4 Feature relevance (leave one feature out)

Results for B0, equal weights, across all normalisation × metric combinations:
- **Dropping any single feature changes many matches.** Median overlap with the full list is 0.51–0.76 at 450+ (68–86% of matches kept), and 0.58–0.85 at 900+.
- **But it changes odd/even stability very little.** The median change is within ±0.05 for every feature and position.
- **Largest stability changes:** both are GKP. Dropping CBI raises stability by a median 0.049; CBI has split-half ρ 0.03 for GKP (FEATURE_ENGINEERING 5.1). Across configurations, GKP changes range from −0.12 to +0.11.

No single feature is decisive for consistency, but each feature shapes who is matched. Per-feature tables are `feature_relevance` and `feature_relevance_stability`. Section 5.3 removes correlated **groups** of features together.

## 4.5 Missing values and dropped features

- **No eligible player has an undefined feature** at either level, in any position (`missing_check`). Section 2.4 describes the explicit rule added in v0.2.
- Per-90 values are undefined only for zero minutes, and those players are never in a pool.
- Past seasons are not used (open decision 7).
- Features undefined under a normalisation (IQR = 0) are dropped for that configuration and recorded in the `dropped` column, for example GKP `tackles` under robust scaling.
  > **Correction (v0.2, F8):** that example was incomplete. Robust scaling drops GKP `tackles` only in the 900+ season pool. It also drops **DEF `goals_scored` in every DEF per-half pool** (270, 360 and 450), for all four sets, and v0.1 did not say so. Every DEF robust-scaling stability figure, including the DEF reference configuration, is therefore computed without goals. See section 5.2.

## 4.6 Positional compatibility (FR-22)

As context only, the three outfield positions were pooled at 450+ on B0, which is the same seven features for all three. The table gives the share of each player's top 10 who share their FPL position:

| Query position | Across the 16 normalisation × metric combinations | Random expectation |
|---|---|---|
| DEF | 0.75–0.80 | 0.40 |
| MID | 0.74–0.81 | 0.50 |
| FWD | 0.72–0.83 | 0.09 |

Matches are strongly organised by position even without position filtering. This agrees with E9, and FR-22's within-position pools remove the remaining 17–28% cross-position matches.

---

# 5. Post-hoc robustness analyses (not pre-registered)

**Status of this section.** Every analysis here was designed after the v0.1 results were seen, in response to the audit. They are robustness investigations. **They do not replace the primary result in section 3, which remains the pre-registered finding.** None of them was used to choose a configuration, and the results of one were not used to tune another.

**Reproducing:**

| Command | Contents | Output (git-ignored) | Digest |
|---|---|---|---|
| `uv run python -m analysis.similarity.sensitivity` | 5.1–5.4: 16 tables | `data/analysis/similarity-sensitivity/dataset-3/` | `ba7568b5d3c3b1e14eba4b00c3305ee7daf3642e2c9b892613d851ef8de9213a` |
| `uv run python -m analysis.similarity.sensitivity.resampling_run` | 5.5: 5 tables | `data/analysis/similarity-sensitivity/resampling/dataset-3/` | `ffbb4a69d60b4b355a17baa2a99299dbd5f31e0eb26c30bbd5c900ea0e0a828d` |

- **Determinism:** both commands give identical digests on repeated runs. Seeds and settings are recorded in each manifest.
- **Check against the primary run:** the sensitivity run reapplies the primary rule and confirms it reproduces the primary references, group sizes and pass counts exactly (`consistency_with_primary`).

## 5.1 Neighbour ties (F9)

The primary run breaks distance ties by internal player key (section 2.2). This analysis repeats the run with ties broken at random (20 seeds), and the hybrid with average ranks in place of ordinal ranks.

| | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| Configurations with a tie at the K-th place for at least one query | 7 | 9 | 7 | 6 |
| …of which the mean Jaccard varied across the 20 seeds | 5 | 5 | 5 | 2 |

- **Where ties occur:** all 29 configurations with a tie at the K-th place use percentile scaling: 25 Manhattan, 2 Euclidean and 2 hybrid. Of the 17 whose mean varied across seeds, 15 use Manhattan and 2 Euclidean.
- **Size of the effect:** the deterministic mean differs from the median over seeds by at most 0.006. The widest range across seeds for any configuration is 0.014.
- **The rule's outcome:** all 20 seeds give the same passing count, reference, not-distinguished count and outcome as the primary run, in every position (`ties_rule_by_seed`).
- **Hybrid with average ranks:** identical mean Jaccard in all 192 hybrid configurations (`hybrid_average_rank`).

**Conclusion:** in these experiments on dataset 3, the tie-breaking rule changed no outcome, reference or group size. This does not show that it would make no difference on other datasets.

## 5.2 Robust scaling (F8)

**Dropped features** (`robust_dropped_features`): robust scaling drops a feature when its interquartile range is 0.
- **DEF `goals_scored`:** most defenders score no goals, so its IQR is 0. It is dropped from all four sets at every per-half threshold.
- **GKP `tackles`:** dropped only in the 900+ season pool.

**Comparing scalings on a common feature set** (`common_features_*`): any feature that robust scaling drops is removed from every scaling, so the four are compared on the same features.

| DEF mean Jaccard at 270+ (averaged over set, metric and weighting) | z-score | min-max | robust | percentile |
|---|---|---|---|---|
| Primary (robust without goals, others with) | 0.110 | 0.110 | 0.117 | 0.110 |
| Common features (all without goals) | 0.121 | 0.120 | 0.117 | 0.114 |

- **On common features, robust scaling no longer has the highest DEF stability** (z-score 0.121, robust 0.117). This is consistent with its primary-run lead coming from the dropped goals feature, but does not prove it.
- **The rule's outcome:** on common features, DEF has 192 passing and **19** not distinguished, still **inconclusive**, and the reference is unchanged. GKP, MID and FWD are unaffected, since nothing is dropped at 270+.

**Small IQRs** (`robust_small_iqr`): a small but non-zero IQR inflates a feature's scaled values.
- **Flag:** a feature is flagged when its share of scaled variance exceeds twice the equal share. 48 of 1,112 defined cases are flagged. This is a descriptive flag, not a test.
- **Largest case:** GKP `expected_assists`, with IQR/SD as low as 0.41, up to 0.76 of the scaled variance, and scaled values up to 10.6.
- **All flagged features:** GKP `expected_assists` and `expected_goal_involvements`; FWD `assists`, `expected_goals`, `recoveries`, `expected_goals_conceded`, `expected_goal_involvements`, `tackles` and `threat`; DEF `assists`; MID `influence`.

Robust scaling can therefore be dominated by one feature in small pools. Whether that is acceptable is unresolved (section 9).

## 5.3 Correlated-group ablations (F7)

Four correlated groups were each removed together from sets B0–B2, using equal weights and all 16 normalisation × metric combinations. The groups are:
- goals and xG;
- assists and xA;
- tackles, CBI and recoveries;
- team defence (`clean_sheets`, `goals_conceded`, `expected_goals_conceded`).

**Coverage** (`ablation_coverage`):
- 96 group × set × pool cases are complete, 15 are partial (all GKP: the group is only partly present in the set) and 33 are absent (the group isn't in the set).
- The team-defence group is present only in B2.

**Effect on who is matched:** Jaccard overlap of each player's top-K with and without the group, at 450+: the mean over players, then the median over the 16 normalisation × metric combinations (`ablation_lists`):

| Group removed (set) | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| Tackles, CBI and recoveries (B0) | 0.42† | 0.32 | 0.32 | 0.47 |
| Goals and xG (B0) | absent | 0.42 | 0.51 | 0.50 |
| Assists and xA (B0) | 0.58† | 0.50 | 0.43 | 0.53 |
| Team defence (B2, the only set that contains it) | 0.47 | 0.41 | 0.37 | 0.45 |

† Partial removal: only part of the group is present in the GKP set.

**Effect on stability** at 270+ per half (`ablation_stability`). Each change has a paired 95% interval, **not adjusted for multiplicity**. The counts are configurations out of 16 whose interval excludes 0:
- **Removing tackles, CBI and recoveries lowers stability** for DEF (15 of 16 in B0) and MID (15 of 16 in B0; 14 and 15 in B1 and B2).
- **Removing goals and xG raises DEF stability** (11 of 16 in B0 and in B2) and lowers MID B2 stability (11 of 16).
- **Everything else:** effects are small and mixed. Every group × position × set median change is within ±0.05.

**Conclusion:** every correlated group shapes who is matched, more than any single feature does (section 4.4). The stability effects are descriptive: they are unadjusted, and stability is not quality. They do not select a feature set.

## 5.4 Multiplicity adjustment of the baseline test (F1)

The primary baseline test (section 2.3, step 1) uses an unadjusted 95% interval for each of the 192 configurations. This analysis asks which baseline claims survive when all 192 are tested together.

**Method:**
- **The adjustment:** Romano–Wolf step-down max-T, with studentised statistics and **10,000 paired player-bootstrap resamples** (seed 20261217). It controls the family-wise error rate approximately, under the bootstrap's assumptions (see the resampling-design bullet below).
- **Two families, one per baseline:** each tests all 192 configurations at 270+ per half.
  - **vs ICT:** each player's Jaccard minus their ICT-baseline Jaccard.
  - **vs random:** each player's Jaccard minus the exact random expectation.
  - Both families use the **same** resamples, so the dependence between configurations and between baselines is kept.
- **Level:** one-sided α = 0.025 in each family, matching the lower bound of the primary rule's 95% interval.
- **Beats-both criterion** (this report's statistical reading of AC-121; section 9, decision 11): a configuration beats the baselines only if **both** adjusted tests reject.
  - **Error bounds (corrected in v0.2.1):** for any one configuration, the probability of a false "beats both" claim is at most 0.025. Across all configurations, a false claim can come from a false rejection in either family, so the joint bound across both families is 0.05 (union bound), not 0.025.
  - **Stricter joint level:** at a per-family α of 0.0125, which gives a joint 0.025, the counts are unchanged: DEF 192, MID 192, GKP 0, FWD 0. The largest DEF and MID adjusted p-values are 0.010 and 0.003. The conclusions below hold at either level.
- **Degenerate cases:**
  - A configuration with no variation in its observed differences would be untestable and never rejected. This happened 0 times.
  - A resample with no variation uses the observed standard error. This happened in 1 (GKP, vs ICT), 2 (GKP, vs random) and 1 (FWD, vs random) of 1.92 million configuration × resample cells.
  - A standard error below 10⁻¹² × max(1, max|D|), where D are the configuration's per-player differences, counts as zero.
- **The v0.1 approximation is superseded:** an earlier normal-approximation estimate (Holm) was never confirmed and is replaced by these figures.
- **Limitation of the resampling design** (v0.2.1): players are resampled as if their per-player Jaccard values were independent, with neighbour lists held fixed. Each player's Jaccard depends on the whole pool, through normalisation and the candidate set. The shared resamples keep the dependence between configurations, not between players within a configuration. With 20–21 GKP and FWD players and a discrete Jaccard at K = 5, error control is approximate. The same applies to the primary rule's intervals (section 10).

**Results by position and baseline** (`multiplicity_summary`, `multiplicity_by_config`):

| | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| Players / K | 20 / 5 | 91 / 10 | 97 / 10 | 21 / 5 |
| **Primary rule** (unadjusted intervals): passes both baselines | 30 | 192 | 192 | 14 |
| Unadjusted studentised test: beats ICT / random / both | 26 / 26 / 21 | 192 / 192 / 192 | 192 / 192 / 192 | 12 / 38 / 12 |
| **Adjusted: beats ICT** | **0** | **192** | **192** | **0** |
| **Adjusted: beats random** | **0** | **192** | **192** | **0** |
| **Adjusted: beats both (AC-121)** | **0** | **192** | **192** | **0** |
| Smallest adjusted p vs ICT | 0.151 | <0.001 | <0.001 | 0.057 |
| Smallest adjusted p vs random | 0.121 | <0.001 | <0.001 | 0.040 |
| Largest adjusted p vs ICT / random | 0.991 / 1.000 | 0.010 / 0.004 | 0.003 / <0.001 | 0.875 / 0.965 |

<0.001 includes the floor of 1/10,001 (about 0.0001).

**Which original baseline claims are supported:**
1. **DEF beats both baselines in all 192 configurations: supported.** Every configuration rejects both adjusted tests, and the weakest has adjusted p 0.010 (vs ICT).
2. **MID beats both baselines in all 192 configurations: supported.** The weakest has adjusted p 0.003 (vs ICT).
3. **GKP has 30 configurations that beat both baselines: not supported.** No configuration rejects either adjusted test. The smallest adjusted p is 0.151 vs ICT and 0.121 vs random.
4. **FWD has 14 configurations that beat both baselines: not supported.** No configuration rejects the adjusted ICT test; the smallest adjusted p is 0.057. One configuration reaches adjusted p 0.040 vs random, which is above 0.025, so it does not reject either.

**Point estimates** (v0.2.1): items 3 and 4 concern statistical evidence. The point-estimate means of 151 of 192 GKP and 170 of 192 FWD configurations exceed both baseline means, and all 192 do for DEF and MID (`multiplicity_by_config`). Which reading AC-121 uses is unresolved (section 9, decision 11).

The primary rule and its section 3.1 outcome are unchanged. These adjusted results are reported alongside it and do not replace it. No configuration is named as a baseline-beating winner, and none is selected.

## 5.5 Subsampling with re-selection (F2)

**Question:** is the inconclusive outcome an artefact of choosing the best configuration on the full sample? And how stable is that choice?

**Method:**
- **Subsamples:** each position's common odd/even pool at 270+ per half is subsampled **without replacement** to m = ⌈0.8n⌉ players, **2,000 times**, each with its own seed derived from 20261217.
- **Nothing is carried over from the full sample.** Inside every subsample, everything is rebuilt from that subsample alone:
  - normalisation and reliability weights;
  - neighbour lists for all 192 configurations, with the position's fixed K;
  - the ICT baseline and the exact random expectation for m players;
  - the **unchanged** primary rule, including its 1,000-resample bootstrap, the re-selected reference and the not-distinguished group.
- **Not tuned on section 5.4:** these results use the original unadjusted rule.
- **Check of the computation:** the faster computation used here reproduces the primary per-player Jaccard values exactly on the full pool for all four positions (`resampling_full_pool_check`). The run stops if it doesn't.
- **Why without replacement:** a duplicated player would be their own nearest neighbour at distance 0.

**Pool sizes and limits:**

| | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| Pool n → subsample m | 20 → 16 | 91 → 73 | 97 → 78 | 21 → 17 |
| K (fixed) and K as a share of the other m − 1 players | 5 (33%) | 10 (14%) | 10 (13%) | 5 (31%) |
| Random expectation: full pool → subsample | 0.164 → 0.214 | 0.062 → 0.078 | 0.058 → 0.073 | 0.155 → 0.199 |
| Valid subsamples | 2,000 | 2,000 | 2,000 | 2,000 |

- **The small GKP and FWD pools limit this analysis.** Their subsamples are 16–17 players drawn from the same 20–21, so they overlap heavily. 2,000 subsamples are not 2,000 independent observations and do not make up for the small underlying pool.
- **A subsample is a smaller pool,** which raises every configuration's stability and the random expectation. This is the pool-size effect in the table below.

**(a) Does the primary outcome change?** (`resampling_summary`)

| Outcome per subsample | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| Inconclusive | 1,684 (84%) | 1,978 (99%) | 1,999 (≈100%) | 1,804 (90%) |
| Shortlist | 232 | 22 | 1 | 136 |
| None beats baselines | 84 | 0 | 0 | 60 |

**The shortlists are selection outcomes, not evidence of a robust winner** (`resampling_by_resample`):
- **GKP and FWD:** 230 of 232 and 134 of 136 occur because only 1–3 configurations pass the baseline test at all in that subsample. They name 51 (GKP) and 33 (FWD) different references.
- **DEF:** 22 shortlists (1.1%). 20 of them name the full-sample reference. That configuration uses robust scaling, which drops DEF goals (section 5.2), and reliability weights, which are circular (section 3.2).
- **MID:** one shortlist.

**Interpretation:** the inconclusive outcome persists under re-selection. That strengthens confidence that it is not simply an artefact of selecting the best configuration on the full sample. **It is not a coverage test of the original intervals,** and it does not show that those intervals were conservative.

**(b) Selection stability** (reported separately from baseline performance):

| | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| Re-selected reference differs from the full-sample reference (or none passes) | 94% | 49% | 98% | 93% |
| Distinct configurations selected as reference | 90 | 45 | 57 | 95 |
| Most frequently selected configuration: share of subsamples with a reference | 12% | 51% | 22% | 20% |
| Full-sample rank of the selected configuration (median) | 11 | 1 | 14 | 10 |
| Selected configuration's mean Jaccard: median (5th–95th percentile) | 0.366 (0.308–0.442) | 0.190 (0.174–0.210) | 0.194 (0.181–0.209) | 0.356 (0.312–0.412) |
| Not-distinguished group size: median (5th–95th percentile) [full sample] | 15 (1–40) [29] | 31 (8–53) [17] | 52 (17–104) [77] | 22 (1–57) [14] |
| **Selection optimism** (median): selected score − the same configuration's average over all subsamples | **0.069** | **0.012** | **0.013** | **0.063** |
| Pool-size effect (median over 192): subsample average − full-sample mean | 0.054 | 0.024 | 0.028 | 0.052 |

- **The selection is unstable, especially for GKP and FWD.** Their reference changes in more than 90% of subsamples, across 90 or more different configurations.
- **Selection optimism is large for GKP and FWD:** 0.069 and 0.063. In the full sample, the median configuration's mean exceeds the higher baseline by 0.023 (GKP) and 0.037 (FWD), and the largest margin is 0.132 and 0.131. The optimism is therefore about 3× (GKP) and 1.7× (FWD) the median margin, and about half the largest. It is about 0.01 for DEF and MID.
- **DEF is the only position with a moderately repeatable selection.** Even there, its full-sample reference is selected in only about half of subsamples, and that reference depends on the dropped-goals and circular-weights issues above.
- **The most frequently selected configurations are not named here,** because none is a candidate for selection.

**(c) Baseline performance of the re-selected configuration** (descriptive only):
- **A configuration passes the unadjusted baseline test (so a reference exists)** in 95.8% (GKP), 100% (DEF), 100% (MID) and 97.0% (FWD) of subsamples.
- **The configuration with the highest mean Jaccard also passes** in 89.9%, 100%, 100% and 95.0%.
- **These rates are not AC-121 evidence.** They use the unadjusted rule on overlapping subsamples. Section 5.4's adjusted result, that no GKP or FWD configuration demonstrates it beats both baselines, stands.

## 5.6 What the post-hoc analyses change

| Primary claim (v0.1) | After the post-hoc analyses |
|---|---|
| Outcome inconclusive in every position | **Unchanged** in these experiments: under tie-breaking variants (5.1) and the common feature set (5.2), and it persists under re-selection (5.5). |
| DEF and MID: all 192 configurations beat both baselines | **Supported** after multiplicity adjustment (5.4) |
| GKP 30 and FWD 14 configurations beat both baselines | **Not supported** after adjustment: 0 and 0 (5.4). Point estimates exceed both baselines for 151 and 170 (section 9, decision 11). |
| "Inconclusive" is the conservative reading | **Withdrawn** as unproven (3.1). Persistence under re-selection is shown; coverage is not tested. |
| Cosine explanation shares | **Superseded** by the exact decomposition (4.2) |
| Robust scaling's DEF lead | **Consistent with the dropped goals feature,** not proven (5.2) |

---

# 6. AC-121 conclusion

AC-121 requires the selected method's mean Jaccard to "exceed" both the ICT-per-90 and random baselines at the FR-67 top-K, "or the limitation shall be documented and shown to users for that group". No method has been selected, and AC-121 applies to the selected method at the FR-67 release evaluation. This section therefore states only what the **candidate** results show on **dataset 3 (2026/27, gameweeks 1–15), at 270+ minutes per half**. They are not generalised to a full season or to future seasons.

- **DEF and MID:** all 192 candidate configurations beat both baselines after multiplicity adjustment, on the measured stability criterion, and their point estimates exceed both baselines too. This is evidence that the candidates pass the stability test on this dataset. **It does not establish that a future selected method meets AC-121.** That method may use another configuration, minimum-minutes rule or sample-size handling, and must be evaluated at the FR-67 release evaluation.
- **GKP and FWD:** the answer depends on how AC-121's "shall exceed" is read. That reading is unresolved (section 9, decision 11):

  | Reading of "shall exceed" | GKP | FWD |
  |---|---|---|
  | Point estimate: mean Jaccard above both baseline means | 151 of 192 | 170 of 192 |
  | Statistical evidence: both multiplicity-adjusted tests reject (5.4) | 0 of 192 | 0 of 192 |

  Under the statistical reading, no candidate demonstrated that it beats both baselines, and AC-121 then requires the limitation to be documented **and shown to users** for GKP and FWD. A season-end rerun may change this finding (section 8).
- **Documenting is not showing.** This report documents the GKP and FWD limitation. **It does not implement the user-facing display,** and AC-121's requirement to show the limitation to users is not met by this document. How the limitation is shown (FR-30, NFR-30, ANALYTICAL_FEASIBILITY decision 9) is unresolved (section 9, decision 3).

**What this conclusion does not say:**
- It is not evidence of footballing quality or scouting usefulness. Stability is consistency between odd and even gameweeks, not correctness (ROADMAP 7.4: "A numerical similarity score alone will not be treated as evidence of model quality").
- It does not name a winning configuration or select a production default.
- It is not AC-122. No reference players have been reviewed. AC-122's review must stay separate from any tuning, with at least 10 reference players reviewed before any configuration is fixed.

---

# 7. Evidence for the open decisions (none decided)

| ANALYTICAL_FEASIBILITY section 8 decision | Evidence from 5.3 |
|---|---|
| 1 Feature set | Changes matches the most (4.1). Stability cannot separate the sets (3.2). DEF B2 gains stability from team-level statistics. Removing one correlated group from B0 changes 26–52% of matches (median overlaps 0.32–0.58; 5.3). |
| 2 FPL indices | B1 is not distinguished from B0 on stability. It keeps 75–83% of matches relative to B0 (B0–B1 overlap 0.60–0.71). |
| 3 Weighting | Category weights barely change matches (0.76–0.85 overlap with equal). Reliability weights lead on stability, but circularly (3.2). |
| 4 Distance measure | Not separable on stability. Euclidean and, correctly measured, cosine give the most concentrated explanations, though as shares of squared quantities they are not directly comparable with Manhattan's; the hybrid has none that is additive (4.2). |
| 4a Normalisation (part of decision 4's configuration) | Robust scaling drops DEF goals and can be dominated by one small-IQR feature (5.2). |
| 5 Minimum minutes | Changes outfield matches as much as the feature set (4.3). Stricter minimums raise stability, and the random baseline with it (3.3). |
| 6 Sample-size handling | Not re-tested. FEATURE_ENGINEERING 7 found no real gain from shrinkage. |
| 9 Abstention thresholds | **GKP and FWD: no configuration demonstrates that it beats both baselines after adjustment** (5.4, section 6), although point estimates exceed both for 151 and 170 configurations. This is relevant to FR-30 and AC-121's "shown to users", depending on the reading of AC-121 (section 9, decision 11). |

---

# 8. What would make the comparison conclusive

These are options for 5.4 and later. None is started or decided.

1. **The AC-122 football review** (ANALYTICAL_FEASIBILITY method 1, recommendation 9.8). It is the only planned evidence that tests usefulness rather than stability. Since the feature set and the minutes level move matches the most, configurations that differ on those would give the review the most contrast.
2. **A season-end rerun** (recommendation 9.9). With 19 gameweeks per half, the paired intervals narrow. The pre-registered rule can be rerun unchanged, and sections 5.4 and 5.5 can be rerun with it. This is the main planned way for GKP and FWD to gain power.
3. **Non-circular reliability weights,** estimated on data the stability test doesn't use, such as earlier gameweeks or another season. Past seasons hold only season totals (`player_past_season`), so a split-half estimate from them is not possible with the current data.

---

# 9. Unresolved decisions

Phase 5.3 resolves none of the following. Each needs an explicit decision later.

| # | Decision | Status and relevant evidence |
|---|---|---|
| 1 | **Similarity configuration** (feature set, normalisation, metric, weighting) | Not selected. The primary result is inconclusive (3.1), and selection is unstable under subsampling (5.5). |
| 2 | ANALYTICAL_FEASIBILITY section 8 decisions 1–6 and 9 | Open (section 7) |
| 3 | **How the GKP and FWD limitation is shown to users** (AC-121, FR-30, NFR-30) | Required by AC-121 under the statistical reading (decision 11). The mechanism is not decided: abstention, a warning, or a limited display. **Not implemented;** documenting it in this report does not meet AC-121. |
| 4 | Whether future evaluations use the multiplicity-adjusted test as the primary rule | Not decided. The adjusted test is post-hoc here (5.4). |
| 5 | Handling of zero or small IQRs under robust scaling | Not decided (5.2). Options include not using robust scaling, a floor on the IQR, or keeping the feature unscaled. |
| 6 | Tie-breaking rule for production | Not decided. It made no difference here (5.1). |
| 7 | Use of reliability weights | Not decided. They are circular with the stability test (3.2), and non-circular estimates are not possible with current data (section 8, item 3). |
| 8 | Missing-value rule for production (C6) | The analysis rule in 2.4 is not a production decision. |
| 9 | AC-122 football review | Not started. It must stay separate from tuning, with at least 10 reference players reviewed before any configuration is fixed. |
| 10 | Minimum-minutes rule (FR-28) | Open (4.3, 3.3) |
| 11 | **Reading of AC-121's "shall exceed"** | Not decided. **Point estimate:** the mean Jaccard is above both baseline means. On dataset 3 this holds for 151 GKP, 192 DEF, 192 MID and 170 FWD configurations of 192. **Statistical evidence:** both multiplicity-adjusted tests reject (5.4): 0 GKP, 192 DEF, 192 MID and 0 FWD. The pre-registered rule and section 5.4 use statistical evidence; that is an analysis choice, not a decision on AC-121. |

---

# 10. Limitations

1. **Gameweek 15 only.** GKP and FWD pools are 20–21 players at the primary threshold.
2. **The primary rule's intervals are not adjusted for 192 comparisons, and the best configuration is biased upward** (3.1). The missing adjustment made the GKP and FWD baseline passes too generous: none survives adjustment (5.4). Whether it also affected the not-distinguished groups was not tested. The upward bias of the selected configuration is measured in section 5.5: about 0.06–0.07 for GKP and FWD, and 0.01 for DEF and MID. (v0.1 stated that both effects favour the "inconclusive" reading; that statement is withdrawn, section 11.)
3. **Reliability weights are circular with the stability test** (3.2).
4. **Stability is not quality.** A configuration can be consistent and still unhelpful (ROADMAP 7.4: "A numerical similarity score alone will not be treated as evidence of model quality").
5. **Explanation shares measure concentration, not correctness** (4.2).
6. **Season to date only.** Club changes are not handled (ANALYTICAL_FEASIBILITY 4.6).
7. **The feature sets come from 5.2 rules** (the 80% rare cut-off), and **database access is temporary** until C4's read interface exists.
8. **The post-hoc analyses were designed after the results were seen** (section 5). Their own interval-based statements (5.3, 5.5) are unadjusted, apart from section 5.4.
9. **The subsampling analysis is limited by the small GKP and FWD pools,** whose subsamples overlap heavily (5.5). It measures selection variability, not interval coverage.
10. **The paired player bootstrap treats players as independent.** Each player's Jaccard depends on the whole pool, but the primary intervals, the ablation intervals (5.3) and the multiplicity test (5.4) resample players with neighbour lists held fixed. Sharing resamples keeps the dependence between configurations, not between players. With 20–21 GKP and FWD players and a discrete Jaccard at K = 5, error control is approximate.
11. **The code version is not pinned in the manifests** (2.1): the analysis code was uncommitted when the outputs were produced.

---

# 11. Corrections from v0.1

| Where | v0.1 | v0.2 | Audit finding |
|---|---|---|---|
| Throughout, except v0.1's withdrawn sentence quoted verbatim in 3.1 | "indistinguishable" | "not distinguished": the data do not distinguish them, which is not the same as equivalent. Column names unchanged. | Wording |
| 1.1 point 2, 3.1, 7 | GKP 30 and FWD 14 configurations beat both baselines | Unadjusted. After adjustment: none (5.4). | F1 |
| 3.1, limitation 2 | Unadjusted intervals make "inconclusive" the conservative reading | Withdrawn as unproven. Persistence under re-selection shown (5.5); coverage not tested. | F1, F2 |
| 4.2 | Cosine share = positive part of the weighted product | Exact decomposition of 1 − cos. Figures replaced; v0.1 values kept as superseded. | F3 |
| 2.2 | Ties broken by "row order" | Discloses: internal player key; ordinal ranks in the hybrid. No effect on results (5.1). | F9 |
| 4.5 | Robust scaling example: GKP `tackles` | Also DEF `goals_scored` in every per-half pool (5.2) | F8 |
| 2.4 (new) | No explicit missing-value rule | Rule implemented and tested. No exclusions on dataset 3. | F4–F6 |
| 2.1 | 11 tables, digest `a49faa8a…` | 12 tables, digest `5f7fb508…`. 10 tables byte-identical. | — |

No primary stability, baseline, selection or factor figure changed.

**Corrections in v0.2.1** (audit of v0.2; no output changed):

| Where | v0.2 | v0.2.1 |
|---|---|---|
| 6 | "Whichever configuration is eventually selected, the stability requirement of AC-121 is met for DEF and MID" | Candidate results on dataset 3 only; a selected method must be evaluated at the FR-67 release evaluation |
| 1.1, 3.1, 5.4, 6, 7, 9 | GKP and FWD "fail" AC-121 without saying which reading | Both readings reported (point estimates 151 and 170; adjusted tests 0 and 0). The reading is unresolved (decision 11). |
| 5.4 | Error of "beats both" claims ≤ 0.025 | ≤ 0.025 per configuration; ≤ 0.05 jointly. Unchanged counts at a joint 0.025. |
| 5.4 | Largest DEF adjusted p "0.011" (rounded twice) | 0.010 (exactly 105/10,001 = 0.010499) |
| 5.1 | "Configurations with any tie at the K-th place: 5 / 5 / 5 / 2" | 7 / 9 / 7 / 6 with a tie; 5 / 5 / 5 / 2 whose mean varied across seeds. Conclusion limited to these experiments. |
| 5.4, 10 | "Controls the family-wise error rate" | Approximately, under the bootstrap's independence assumption |
| 4.2, 1.1, 7 | Concentration compared across metrics | Squared and linear shares are not the same quantity |
| 5.5 | Optimism "comparable to the whole gap" | Compared with measured margins |
| 5.2 | Robust lead "reflected" the dropped goals | "Consistent with", not proven. Full list of flagged features. |
| 6, 9 | Limitation documented | States that the user-facing display is not implemented and AC-121 is not met by this document |
| 2.1, 10 | — | Manifests record uncommitted code (`git_dirty: true`) |
| 10.2 | v0.1 statement plus a withdrawal | Restated cleanly; the original is kept in the table above and in the v0.1 archive |
| 1.1, 2.4, 3.2, 4.2, 5.3, 5.4, 8 | Minor wording | Wording, labelling and precision only |

---

# 12. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-17 | First version, from the Phase 5.3 run on dataset 3 (gameweeks 1–15) |
| 0.2 | 2026-12-17 | Corrections from the methodological audit (section 11), marked in place with the original text kept. Explicit missing-value rule (2.4). Post-hoc robustness analyses, labelled as such (section 5): ties, robust scaling, group ablations, multiplicity adjustment, subsampling with re-selection. AC-121 conclusion (section 6). Unresolved decisions (section 9). Primary result unchanged. Live primary outputs regenerated. |
| 0.2.1 | 2026-12-17 | Corrections from an audit of v0.2 (section 11): AC-121 conclusion scoped to candidate results; both readings of "shall exceed" reported and left open (decision 11); joint error bound; tie counts; bootstrap limitation; wording. No figure from the outputs changed and no experiment was rerun. |

---

**End of SIMILARITY_MODEL v0.2.1**
