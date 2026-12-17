# PL-Dashboard
## Model Evaluation

**Version:** 0.1  
**Status:** Draft, for review  
**Related Documents:** ROADMAP.md (7.4), SIMILARITY_MODEL.md (v0.2.1), FEATURE_ENGINEERING.md (v0.1), ANALYTICAL_FEASIBILITY.md (v0.2, section 6.2 and recommendation 8), REQUIREMENTS.md (FR-67, BR-11), ACCEPTANCE_CRITERIA.md (AC-122)  
**Phase:** 5.4 — Model Evaluation (football review)

---

**How to read this report.** It covers one review of the similarity model's candidate lists by a single reviewer: the project owner, an informed fan who is not a professional scout (section 3). It is separate from the Phase 5.3 report, SIMILARITY_MODEL.md v0.2.1, which it does not change. Phase 5.3 measured stability against statistical baselines. This report records how a person judged the lists.

Every figure is an aggregate. The report contains no player names, no player IDs, no candidate lists and no candidate-level ratings. Query players are referred to only by opaque references (Q01–Q18). The review material itself is kept locally and is git-ignored (BR-11, strict reading: section 3.3).

All findings apply to dataset 3 (2026/27, gameweeks 1–15) and to the four configurations reviewed (section 4.2). They are not generalised further.

---

# 1. Summary

**Result.** Two configurations, **B2 and B3**, were rated significantly higher than random selection. **No configuration was rated significantly higher than the ICT baseline** after the planned adjustment for multiple comparisons. The four configurations were **not distinguishable from each other**, in rating or in recall of the reviewer's nominations.

**No configuration is selected or preferred.** The review provides evidence for a later decision. It does not make that decision.

| Question (family) | Finding |
|---|---|
| F1: rated higher than random? (gate) | **B2 and B3: yes.** Mean difference +0.34 on the 0–3 scale, Holm-adjusted p = 0.017 for each. B0 and B1: not after adjustment (+0.26, adjusted p = 0.043). The gate passed. |
| F2: rated higher than ICT? | **None.** The closest was B3: +0.18, adjusted p = 0.047, against α = 0.025. |
| F3: recalls more of the reviewer's nominations than ICT? | **None.** All adjusted p are 0.24 or above. |
| F4: do configurations differ in rating? | **No.** All adjusted p are 0.73 or above. |
| F5: do configurations differ in recall? | **No.** All adjusted p are 0.38 or above. |

**What this evidence is worth.** These are statistically significant results from **one non-expert, non-independent reviewer** rating 16 query players. In practical terms they are weak (section 6). Several conditions of the review limit what can be read from it (sections 8 and 9).

**AC-122.** The recording requirement is met: 16 reference players across all four position groups were reviewed, and the judgments and the reviewer are recorded. This is **not** the expert-reviewed comparison that ANALYTICAL_FEASIBILITY recommendation 8 calls for (section 7).

---

# 2. Scope

## 2.1 What was evaluated

The review covers one cell of the Phase 5.3 grid: the four Phase 5.2 candidate feature sets **B0, B1, B2 and B3**, each with z-score normalisation, Euclidean distance and equal weights. Pools are full-season 900+ minute pools, with K = 10 for DEF and MID and K = 5 for GKP and FWD (FR-67). There were two controls:
- **ICT:** nearest players on ICT index per 90, within the same position (FR-67 baseline).
- **Random:** a seeded random draw of K players from the same pool.

Other normalisations, metrics and weightings from Phase 5.3 were not reviewed.

## 2.2 Relationship to Phase 5.3

SIMILARITY_MODEL.md v0.2.1 is unchanged. Its primary result (inconclusive) and its AC-121 discussion still stand. This report adds human judgment for four configurations. It does not revisit stability.

---

# 3. Reviewer and review conditions

## 3.1 The reviewer

| | |
|---|---|
| Role | Project owner; sole reviewer |
| Football experience | Informed fan. No professional scouting experience. |
| Independence | **Not independent.** The reviewer owns the project and approved its feature and design decisions. |
| Familiarity with the query players (stated by the reviewer at nomination) | well: 10, somewhat: 5, not_enough: 1 (Q02) |

## 3.2 How the judgments were made

- **Screening.** The reviewer confirmed whether they could assess each drawn query player (section 4.3).
- **Nominations (stage A).** The reviewer used **AI-assisted research**: another AI assistant summarised players' roles from web sources such as club and Premier League profiles. The reviewer made every keep and remove decision and approved every rationale. The nominations were revised from 75 to 56 before the lock. Sources are recorded for only 3 of the 56 nominations, at domain level, in a local file that is not part of the lock. The rest are "not recorded".
- **Ratings (stage B).** The reviewer rated a blinded packet. It showed names, clubs and positions only, with no ranks, scores or list labels, and no answer key existed on disk. The agreed rules were: the reviewer's own judgment, no statistical look-ups, no similar-player tools, and the packet not shared with the other assistant. This report records those rules as agreed. It cannot independently verify that they were followed.
- **Claude's role.** Claude (the coding assistant used for this project) built and ran the workflow, validated forms and transcribed the reviewer's chat answers into the forms. It did not make nominations or give ratings. It declined requests to do so, because AI-made judgments would replace the reviewer's own.

## 3.3 BR-11 and handling of review material

BR-11 is read strictly (decided 2026-12-17): FPL data and anything derived from it is not shared with anyone. The review material is stored only in the git-ignored workspace, whose folder is restricted to the owner's account. Two exposures are recorded:
- player names and clubs from the rosters, the query list and the packet passed through the conversation with Claude, at the owner's request;
- roster and query names were given to the other AI assistant during nomination research.

---

# 4. Method

The design was approved before any review material existed. It was implemented and tested on synthetic data before the freeze, and it was not changed after any ratings were seen.

## 4.1 Reproducibility record

| Item | Value |
|---|---|
| Dataset | version 3; 2026/27; latest final gameweek 15; finished 2026-12-17T11:18:12Z |
| Frozen inputs | frozen once at 2026-12-17T18:16Z; freeze digest `71ff51c4…`; configuration digest `1a3c786a…` (configuration record locked separately, `b7f4d3cc…`) |
| Selection lock | `67d15509…` |
| Nominations lock | `92f1f174…` (56 nominations) |
| Packet | `aae43f2a…` (335 items) |
| Ratings lock | `ff714b39…` (335 ratings) |
| Analysis outputs | digest `6ad8e193…` |
| Seed | 20261217 |
| Code | `analysis/evaluation/` at commit `4fdafd3` with uncommitted changes (`git_dirty: true`): **the evaluation code was not yet committed when the analysis ran** |
| Environment | Python 3.14.2, NumPy 2.5.5, pandas 3.1.2, SQLite 3.50.4, macOS |

Every stage after the freeze reads only the frozen, hash-checked inputs, and each stage verifies the full lock chain. Unblinding rebuilt the candidate lists from the frozen inputs, and they matched the issued packet. The workspace, `data/analysis/evaluation/dataset-3/`, is git-ignored.

## 4.2 Lists and packet

Six lists were built for each query player: B0–B3, ICT and random. Each excludes the query player and contains no duplicates. The packet held each query player's unique candidates once, in a shuffled order: 335 items for 18 query references.

## 4.3 Query players

- **The draw:** 16 query players, 4 per position and 2 per minutes stratum (split at the position's median minutes).
- **Screening:** players were drawn in seeded queue order. Screening was restarted once (section 8.1). In the final screening, all of the first two players in every queue were accepted.
- **Repeats:** two query references (Q17 and Q18) repeat Q15 (FWD) and Q03 (DEF) for a consistency check. They have no nominations.

## 4.4 Measures

- **Score:** the mean rating (0 not similar to 3 very similar) of a list's K members for one query player. It is defined only if at least ⌈K/2⌉ members were rated.
- **Recall:** the share of the reviewer's in-pool nominees for that query player that appear in the list. It is undefined when there are no in-pool nominees (Q02).
- **Sensitivity variants:**
  - unknowns counted as 0 or as 3 (bounds);
  - scores without unsure ratings;
  - scores without the reviewer's own nominees;
  - recall using only high- and medium-confidence nominees.

## 4.5 Tests

- **Sign-flip test:** exact, over query players. It assumes the per-query differences are independent and symmetric about zero under the null.
- **Holm adjustment:** within each family. There is no control across families; F1 acts as a gate instead.
- **α:** 0.025 one-sided for F1–F3; 0.05 two-sided for F4–F5.
- **Bootstrap intervals:** position-stratified, 10,000 resamples, 95%. These are **descriptive only**, and probably too narrow with 4 query players per position.
- **Interpretation flags (fixed in advance):**
  - "supported against both controls" requires F2 **and** F3;
  - "preferred by the review" requires F4 against every other configuration.
  - Neither flag selects a configuration.

---

# 5. Results

## 5.1 By list

There were 120 rated list members per list (16 query players). There were no unknown ratings.

| List | Mean score | Share rated 0 | Mean recall | Hits (of 56 nominees) |
|---|---|---|---|---|
| B0 | 2.044 | 0.075 | 0.226 | 14 |
| B1 | 2.038 | 0.083 | 0.242 | 15 |
| B2 | 2.119 | 0.083 | 0.344 | 20 |
| B3 | 2.125 | 0.067 | 0.308 | 19 |
| ICT | 1.944 | 0.075 | 0.204 | 12 |
| Random | 1.781 | 0.192 | 0.259 | 15 |

Recall was averaged over 15 query players; Q02 had no nominees.

## 5.2 Planned tests (F1–F5)

n is the number of query players. "Difference" is the mean of a − b. The 95% intervals are descriptive.

| Family | a vs b | n | Difference [95% CI] | p | Holm p | Rejected |
|---|---|---|---|---|---|---|
| F1 score > random | B0 vs random | 16 | +0.262 [0.088, 0.438] | 0.021 | 0.043 | no |
| | B1 vs random | 16 | +0.256 [0.075, 0.438] | 0.028 | 0.043 | no |
| | **B2 vs random** | 16 | **+0.338** [0.162, 0.512] | 0.004 | **0.017** | **yes** |
| | **B3 vs random** | 16 | **+0.344** [0.162, 0.519] | 0.004 | **0.017** | **yes** |
| F2 score > ICT | B0 vs ICT | 16 | +0.100 [−0.012, 0.206] | 0.084 | 0.167 | no |
| | B1 vs ICT | 16 | +0.094 [−0.006, 0.200] | 0.094 | 0.167 | no |
| | B2 vs ICT | 16 | +0.175 [0.062, 0.281] | 0.021 | 0.063 | no |
| | B3 vs ICT | 16 | +0.181 [0.081, 0.281] | 0.012 | 0.047 | no |
| F3 recall > ICT | B0 vs ICT | 15 | +0.021 [−0.068, 0.121] | 0.383 | 0.562 | no |
| | B1 vs ICT | 15 | +0.038 [−0.053, 0.140] | 0.281 | 0.562 | no |
| | B2 vs ICT | 15 | +0.140 [−0.013, 0.290] | 0.060 | 0.238 | no |
| | B3 vs ICT | 15 | +0.103 [0.009, 0.203] | 0.062 | 0.238 | no |
| F4 score, pairs (two-sided) | B0 vs B1 | 16 | +0.006 [−0.062, 0.088] | 1.000 | 1.000 | no |
| | B0 vs B2 | 16 | −0.075 [−0.150, −0.006] | 0.191 | 0.957 | no |
| | B0 vs B3 | 16 | −0.081 [−0.156, −0.006] | 0.121 | 0.727 | no |
| | B1 vs B2 | 16 | −0.081 [−0.175, 0.012] | 0.213 | 0.957 | no |
| | B1 vs B3 | 16 | −0.088 [−0.212, 0.025] | 0.267 | 0.957 | no |
| | B2 vs B3 | 16 | −0.006 [−0.094, 0.088] | 1.000 | 1.000 | no |
| F5 recall, pairs (two-sided) | B0 vs B1 | 15 | −0.017 [−0.050, 0.000] | 1.000 | 1.000 | no |
| | B0 vs B2 | 15 | −0.119 [−0.222, −0.021] | 0.078 | 0.391 | no |
| | B0 vs B3 | 15 | −0.082 [−0.140, −0.030] | 0.062 | 0.375 | no |
| | B1 vs B2 | 15 | −0.102 [−0.208, −0.006] | 0.125 | 0.500 | no |
| | B1 vs B3 | 15 | −0.066 [−0.127, −0.007] | 0.188 | 0.562 | no |
| | B2 vs B3 | 15 | +0.037 [−0.090, 0.166] | 0.641 | 1.000 | no |

**Interpretation flags:**
- **Beats random:** B2 and B3 only.
- **Supported against both controls:** none (no F2 or F3 rejection).
- **Preferred by the review:** none (no F4 rejection).

Several descriptive intervals exclude zero where the test does not reject, for example B0 vs B2 and B3 in F4 and F5. These intervals are not adjusted and are likely too narrow (section 4.5), so they are not evidence of a difference.

## 5.3 Sensitivity checks

| Variant | Effect on the planned result |
|---|---|
| Unknown counted as 0 or as 3; scores without unsure ratings | **Identical to the main result.** The final ratings contain no unknown or unsure marks, so these checks test nothing in this review. |
| Scores without the reviewer's own nominees | **Only B3 beats random:** +0.394, Holm p = 0.011. B0, B1 and B2 do not (Holm p = 0.061 each; B2 n = 14). No configuration beats ICT; B3 has Holm p = 0.034. |
| Recall with only high- and medium-confidence nominees | No F3 or F5 rejection (all Holm p ≥ 0.85). |

The B2 result is therefore partly carried by candidates the reviewer had nominated. The B3 result is not.

## 5.4 By position (descriptive only)

Mean score by position, with 4 query players each. These are too few for conclusions about a position.

| Position | B0 | B1 | B2 | B3 | ICT | Random |
|---|---|---|---|---|---|---|
| GKP | 2.10 | 2.10 | 2.15 | 2.30 | 1.85 | 2.10 |
| DEF | 1.55 | 1.50 | 1.55 | 1.65 | 1.55 | 1.38 |
| MID | 2.28 | 2.30 | 2.28 | 2.30 | 2.28 | 1.55 |
| FWD | 2.25 | 2.25 | 2.50 | 2.25 | 2.10 | 2.10 |

**The difference from random comes mainly from midfield.** In GKP and FWD, the lists cover most of each small pool: a forward query player's unique candidates were 8–11 of 12 possible. Lists there can hardly differ from random. Random expected recall was 0.42 for FWD and 0.26 for GKP.

## 5.5 Nominations

There were 56 in-pool nominations for 15 query players, and none was out of pool.

| Category | Medium confidence | Low confidence |
|---|---|---|
| Retrieved by at least one configuration | 17 | 9 |
| Retrieved by no configuration | 19 | 11 |

30 of the 56 nominees appear in none of the four configurations' lists.

## 5.6 Consistency (Q17 and Q18)

The 40 repeated pairs agree exactly (quadratic weighted kappa 1.0). **This is not evidence of reliability.** The repeats were rated in the same table as their originals, with the originals visible, so identical ratings show recall of earlier answers, not independent agreement (section 8.4).

---

# 6. Statistical significance and practical evidence

- **Significance.** Under the planned tests, B2 and B3 were rated higher than random, and nothing else reached significance.
- **Size.** The B2 and B3 advantage over random is about a third of a rating point on a 0–3 scale. Even random candidates averaged 1.78, close to "similar". The scale was used compressed: no unknowns, and 16% zeros overall.
- **Against ICT.** The B2 and B3 point estimates exceed ICT by about 0.18, but this is within what chance and adjustment allow. ICT is a single-feature baseline, so the review does not show that the feature-based configurations add value over it.
- **Recall.** Recall does not separate the lists in any useful way: random's recall (0.26) is higher than B0, B1 and ICT. Recall depends on the nominations, which were AI-assisted and are mostly not retrieved by any configuration.
- **Source of the effect.** The effect is concentrated in midfield, and for B2 partly in the reviewer's own nominees.

**Practical reading:** this is weak evidence that B2 and B3 produce lists a non-expert judges as somewhat better than random. The review found no statistically significant evidence that any configuration outperforms the ICT baseline under the planned tests, or that one configuration outperforms another.

---

# 7. AC-122 conclusion

AC-122: "Given that candidate results exist, when at least 10 reference players across position groups are reviewed, then the judgments and reviewer shall be recorded."

- **Recording requirement: met.** 16 reference players across GKP, DEF, MID and FWD were reviewed. The judgments are locked in the local workspace, and the reviewer is recorded here (section 3).
- **Expert validation: not met.** ANALYTICAL_FEASIBILITY section 6.2 (method 1) and recommendation 8 call for comparisons agreed by a person with football knowledge, and an expert-reviewed set built before any configuration is fixed. This review was made by a non-expert, non-independent owner with AI-assisted research. It should not be described as expert validation.

---

# 8. Deviations from the working design

## 8.1 Screening restart

The reviewer reported mistakes in the first Round 1 screening answers. With the reviewer's approval, the 12 files recording later screening answers and rounds were **deleted, not archived**, and Round 1 was answered again. The original issued Round 1 form was kept and reused, so the same 8 players were asked about in the same order.

**Consequence:** before the restart, the reviewer had already seen 19 queue names (all of Round 1, the second player of every queue and the third of three queues). The restarted answers could in principle have been influenced by knowing who came next. No earlier answers survive to compare.

## 8.2 Q02 familiarity

At nomination, the reviewer marked Q02 `not_enough` and made no nominations. All 34 of Q02's packet candidates were nevertheless rated, with no unknown or unsure marks. Q02 is included in all score-based tests as given; it does not enter recall.

## 8.3 The final ratings table superseded the batch review

After a first full table (no zeros), the reviewer went through 108 items in batches: all of Q02 and every item rated 1. That review kept every rating at 1 and added 3 unsure flags and 1 unknown, all on Q02. The reviewer then submitted a **final table**, which was locked. Compared with the batch result:
- 54 items changed to 0;
- the 4 Q02 flags were removed: the three unsure flags and one unknown flag were removed; two of the four items were finalised as 0 and two as 1.

The locked table is the reviewer's final judgment. The batch working note is kept locally.

## 8.4 Q17 and Q18 are not independent reliability evidence

The working design used two repeats as a small consistency diagnostic. Both repeats were rated in the same table as their originals, so section 5.6's perfect agreement does not measure reliability.

## 8.5 Nominations: AI-assisted research, and the lock label

- **Research.** Nominations drew on AI-summarised web profiles (section 3.2). Most sources were not recorded.
- **Lock label.** The nominations lock's automatic purpose label reads "independent expert nominations". It is inaccurate for this review and was left unedited, because editing a lock file would undermine it. The correct description is in section 3.

## 8.6 Exposure of names (BR-11)

See section 3.3.

---

# 9. Limitations

1. **One reviewer, not expert and not independent.** There is no inter-rater agreement, and no way to separate the reviewer's view from football reality.
2. **Small sample:** 16 query players, 4 per position. The position results are descriptive only, and the bootstrap intervals are probably too narrow.
3. **The rating scale was compressed.** Random averaged 1.78, and there were no unknowns or unsures. This reduces the differences the tests can detect, and makes the bounds and no-unsure sensitivity checks uninformative.
4. **Recall is weak as a measure here.** Random recall exceeds three of the five non-random lists, and 30 of 56 nominees are in no configuration's list.
5. **The reviewer's own nominees appear in the packet** (they are unavoidably not blind). Excluding them removes the B2 result (section 5.3).
6. **GKP and FWD cannot discriminate:** the lists cover most of their small pools.
7. **Selection.** Familiarity screening favours better-known players, and only the first two of each queue were used.
8. **Scope.** One dataset (gameweeks 1–15) and one cell of the configuration grid (z-score, Euclidean, equal weights, 900+ minutes).
9. **Multiplicity.** Holm controls error only within each family, not across F1–F5. F1 acts as a gate instead.
10. **Process.** The screening restart (8.1), the superseded batch review (8.3), the repeats rated alongside their originals (8.4) and the uncommitted analysis code at run time (4.1).

---

# 10. Unresolved decisions

None of these is decided by this report.

1. **Configuration choice.** None is selected. This review weakly favours B2 and B3 over random, but does not separate them from ICT or from B0 and B1.
2. **Whether further review is needed** before any configuration is fixed: for example, an expert or independent reviewer, which under strict BR-11 would require a deliberate amendment. Other options are a re-review on a later dataset, or blind repeats rated in a separate sitting.
3. **How AC-122 is reported in project status:** "recording requirement met, not expert validation" (section 7), or otherwise.
4. **Whether to correct the lock label in code** for future runs (section 8.5).
5. **Committing** the evaluation code and this report.

---

# 11. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-18 | First version, from the Phase 5.4 review on dataset 3 (gameweeks 1–15) |

---

**End of MODEL_EVALUATION v0.1**
