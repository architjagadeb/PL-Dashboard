# PL-Dashboard
## Model Decision

**Version:** 0.1  
**Status:** Draft, for review. **No decision in this document has been made.**  
**Related Documents:** ROADMAP.md (7, 8), SIMILARITY_MODEL.md (v0.2.1), MODEL_EVALUATION.md (v0.1), FEATURE_ENGINEERING.md (v0.1), ANALYTICAL_FEASIBILITY.md (v0.2, sections 3.5, 4.8, 6.4, 8 and 9), REQUIREMENTS.md (FR-23, FR-26 to FR-30, FR-67, NFR-28, NFR-30, NFR-31, BR-03, BR-08, BR-11), ACCEPTANCE_CRITERIA.md (AC-036 to AC-039, AC-047 to AC-052, AC-121, AC-122), SYSTEM_ARCHITECTURE.md (C6, S3, OQ-03, OQ-08, OQ-13)  
**Phase:** 5.5 — Model Decision

---

**How to read this document.** It sets out the open model-selection questions for V1. Each question section has the same five parts, kept apart:

| Part | What it contains |
|---|---|
| **Existing requirements** | What approved project documents already require. Quoted, not reinterpreted. |
| **Evidence** | Results from Phases 5.1–5.4, with their sources. No new analysis was run; gaps are named. |
| **Options** | The realistic choices, each with its case for and against. |
| **Recommendation** | The drafting assistant's (Claude's) view. **A recommendation is not a decision**, and none has been approved. |
| **Reserved for the owner** | What only the owner decides. Section 10 collects these, with space to record each decision. |

- **Nothing here changes the project** (requirements, acceptance criteria, roadmap, configuration or code) until the owner records a decision in section 10.
- **Proposals** that would affect another document are labelled **Proposal**. No other document has been edited.
- **Scope:** all evidence is from dataset 3 (2026/27, gameweeks 1–15).

---

# 1. Summary

**The central question:** should a similarity configuration be selected for V1 now, used provisionally, or left until more evidence exists?

**The evidence does not single out a configuration:**
- **Stability (Phase 5.3):** no configuration could be told apart from many others in any position (SIMILARITY_MODEL 3.1).
- **Football review (Phase 5.4):** B2 and B3 were rated above random. None was rated above ICT, and B0–B3 could not be told apart (MODEL_EVALUATION 1).
- **The two configurations the review favours have design concerns of their own.**
  - B3 adds the statistics ANALYTICAL_FEASIBILITY recommendation 4 excludes, including `ict_index` itself.
  - B2 adds team-defence statistics, which recommendation 5 treats as context rather than individual traits (FEATURE_ENGINEERING 5; section 3 below).

**Recommendation (not a decision): defer approving a configuration until the season-end release evaluation (option A).** If Similar Player Search should be usable in V1 before then, an **experimental provisional default** (option B) is compatible with deferral. **Selecting a configuration now on the evidence** (option C) is not recommended. Section 3 weighs all three.

**Phase 6 is not blocked by deferral.**
- **Infrastructure** can proceed now: a configuration-agnostic engine, a confidence status and everything outside similarity.
- **User-facing Similar Player Search** depends on reserved decisions (section 9).

| # | Question | Recommendation (not a decision) |
|---|---|---|
| 1 | Configuration | A (defer approval). B is acceptable for V1 use if clearly labelled. C is not recommended. |
| 2 | AC-121 reading | The owner confirms whether OQ-13 already settles it. Show GKP and FWD as low confidence either way. |
| 3 | Minimum minutes | A recorded configuration value, chosen at the release evaluation |
| 4 | Confidence and abstention | Adopt the mechanism now (three states; uncalibrated signals can't trigger abstention). Thresholds later. |
| 5 | ICT's role | Baseline only |
| 6 | Expert validation | No "validated" wording. At least a second, better-designed owner review before approval. External review with BR-11, before Phase 9. |
| 7 | Release evaluation | After gameweek 38, with its rules fixed in advance |
| 8 | Phase 6 | Proceed with infrastructure. User-facing exposure is reserved (D9). |

---

# 2. Evidence base

| Source | What it establishes | What it does not establish |
|---|---|---|
| SIMILARITY_MODEL v0.2.1 (Phase 5.3) | Stability (odd/even gameweeks) of 192 configurations. DEF and MID: all beat both baselines after adjustment. GKP and FWD: none does after adjustment (5.4). The outcome is inconclusive in every position and persists under re-selection (5.5). | Football quality ("stability is not quality", 10.4). Any winning configuration. |
| MODEL_EVALUATION v0.1 (Phase 5.4) | One owner's blinded ratings of four configurations: B0–B3 with z-score normalisation, Euclidean distance, equal weights and 900+ minutes. B2 and B3 rated above random; none above ICT; B0–B3 not distinguishable. | Expert validation (its section 7). Anything about the other 188 configurations. |
| FEATURE_ENGINEERING v0.1 (Phase 5.2) | Definitions of B0–B3. B0 is "the proposed baseline"; B1–B3 are variants (section 5). | Which set is best |
| ANALYTICAL_FEASIBILITY v0.2 | Pool sizes (3.5), abstention signals (6.4), open decisions and the OQ-13 resolution of AC-121 (8), and the V1 recommendations (9) | Any selection: it defers those decisions to Phase 5 |

**What the feature sets are** (FEATURE_ENGINEERING 5):
- **B0:** individual output statistics (measured or expected-goals model), excluding ANALYTICAL_FEASIBILITY recommendation 9.4's list and rare statistics.
- **B1:** B0 plus `threat` and `creativity`.
- **B2:** B0 plus team-defence statistics (`goals_conceded`, `expected_goals_conceded`, `clean_sheets`).
- **B3:** B0 plus recommendation 9.4's exclusions: `bonus`, `bps`, `influence`, `ict_index`, `expected_goal_involvements`, `defensive_contribution`. It was included to show "what changes if they are included".

**Gaps:**
- **No full-season evidence.** Gameweek 15 results are a lower bound (ANALYTICAL_FEASIBILITY decision 12).
- **Human review of one cell of the grid only:** four feature sets with one normalisation, metric, weighting and minutes level.
- **No calibrated threshold** for any abstention signal.

---

# 3. Question 1: the similarity configuration

## Existing requirements
- **FR-23:** "an approved statistical methodology".
- **AC-036:** similarity is calculated "using the approved methodology".
- **ROADMAP 7 completion criterion:** "The selected model has documented justification."
- **ANALYTICAL_FEASIBILITY recommendation 8** (a recommendation, not a requirement): build the expert-reviewed set "before fixing any configuration".

## Evidence
- **Stability cannot choose.** Between 14 and 77 configurations per position are not distinguished from the most stable one, and the shortlist rule allows 3 (SIMILARITY_MODEL 3.1).
- **The choice is unstable.** The re-selected configuration differs from the full-sample one in 94% (GKP), 49% (DEF), 98% (MID) and 93% (FWD) of subsamples (SIMILARITY_MODEL 5.5).
- **The feature set matters most to the matches.** Changing only the set keeps 63–70% of matches (SIMILARITY_MODEL 1.1).
- **The review:**
  - B2 and B3 beat random by +0.34 on the 0–3 scale. B0 and B1 did not after adjustment (+0.26).
  - No configuration beats ICT, and no pair of configurations differs (MODEL_EVALUATION 5.2).
  - Without the reviewer's own nominees, only B3 still beats random (MODEL_EVALUATION 5.3).
- **Design concerns about the favoured sets:**
  - **B3** includes `ict_index`, `influence`, `bps` and `bonus`, which ANALYTICAL_FEASIBILITY recommendation 4 keeps out of similarity ("the evidence still supports excluding" them, section 8). Their formulas are unpublished (4.8). For FWD, these correlate with `goals_scored` at r 0.85–0.92 (FEATURE_ENGINEERING 5). Because B3 contains ICT, its similarity to the ICT baseline is partly built in.
  - **B2** adds team-defence statistics. Recommendation 5 says to treat these as "context, not individual traits", and leaves whether they are features at all to open decision 1.
  - **B0** is FEATURE_ENGINEERING's "proposed baseline" and follows recommendations 2, 4 and 5. It did not beat random after adjustment in the review (+0.26, adjusted p = 0.043, against α = 0.025).

## Options

| | A. Defer approval | B. Experimental provisional default | C. Evidence-based selection now |
|---|---|---|---|
| **What it means** | No configuration approved until the release evaluation. Phase 6 builds and tests with an unapproved development configuration, not shown to users as the product. | One configuration used in V1, labelled experimental wherever results are shown and recorded with every result. It is replaced or confirmed at the release evaluation. | Approve a configuration now as V1's methodology (FR-23), on the Phase 5.3 and 5.4 evidence |
| **Case for** | Matches the evidence. Avoids approving what full-season data could overturn. Keeps the release evaluation pre-registered. | Similar Player Search can be used in V1, and the owner, V1's only user under BR-11, gains real experience of it. Consistent with ANALYTICAL_FEASIBILITY recommendation 1 ("an exploratory tool"). Reversible if results record their configuration version. | Meets the ROADMAP 7 criterion and FR-23 in form. Unblocks Phase 6 fully. For DEF and MID, any of the 192 configurations beats both baselines on stability, so the cost of a wrong choice there is bounded. V1 is private and low-stakes. |
| **Case against** | The ROADMAP 7 criterion stays unmet, and Phase 6 needs a recorded exception (9.3). Similar Player Search has no product configuration until then. | Provisional choices tend to become permanent. The choice between B0–B3 is not settled by evidence, so it must be justified on other grounds. Does not meet FR-23's "approved". | Nothing the evidence offers would justify the approval. The plausible evidence-based choice, B3, is the only set to survive the own-nominee check, but it is not distinguishable from B0–B2 or ICT. It also contradicts recommendation 4, and partly contains the ICT baseline. One non-expert reviewer; recommendation 8 not met. |
| **Which configuration** | None approved. The development configuration is arbitrary and is not evidence. | Reserved. B0 fits the design recommendations; B2 and B3 fit the review. See section 10, D1b. | Reserved. The evidence ranks B3 first, but not significantly. |

## Recommendation (not a decision)
- **Option A** for approval of a configuration.
- **If the owner wants Similar Player Search usable before the release evaluation, option B** can sit alongside A: approval stays deferred, and the provisional default is labelled experimental. On the choice within B, the evidence and the design recommendations point in different directions (B2 and B3 versus B0). This draft does not recommend one.
- **Option C is not recommended.** Its case rests on one non-expert review that does not separate the configurations, and its natural candidate conflicts with an existing recommendation.

## Reserved for the owner
- D1: A, B or C.
- D1b: if B or C, which configuration.

**Carried forward, not decided here** (SIMILARITY_MODEL section 9; they go with any later selection): decision 5 (robust-scaling IQR), decision 6 (tie-breaking), decision 7 (reliability weights) and decision 8 (production missing-value rule, AC-052).

---

# 4. Question 2: AC-121 and how "shall exceed" is read

## Existing requirements
- **AC-121:** "the selected method's mean Jaccard overlap … shall exceed both the ICT-per-90 baseline and random selection, or the limitation shall be documented and shown to users for that group."
- **The OQ-13 resolution** (ANALYTICAL_FEASIBILITY section 8, 2026-12-17; listed as resolved in SYSTEM_ARCHITECTURE): the check passes "when the method's **mean** Jaccard overlap … exceeds both the ICT-per-90 baseline and random selection … The 95% interval is not a pass condition."

**A conflict between documents.** SIMILARITY_MODEL v0.2.1, section 9, decision 11, lists the reading of "shall exceed" as **not decided** and does not mention OQ-13. On its wording, OQ-13 appears to settle the point-estimate reading. This document does not resolve the conflict.

## Evidence
What each reading means on dataset 3, in configurations of 192 (SIMILARITY_MODEL 6):

| Reading | GKP | DEF | MID | FWD |
|---|---|---|---|---|
| Point estimate | 151 | 192 | 192 | 170 |
| Statistical evidence, adjusted | 0 | 192 | 192 | 0 |

- **AC-121 cannot be checked yet.** It applies to the *selected* method at the release evaluation, and none is selected.
- **For GKP and FWD, the point estimates are weak evidence.** Selection optimism (0.069 GKP, 0.063 FWD) is larger than the median configuration's margin over the higher baseline (0.023, 0.037) (SIMILARITY_MODEL 5.5).
- **Documenting is not showing.** Under either reading, any limitation that applies must be shown to users, and no display exists yet (SIMILARITY_MODEL 6).

## Options
1. **Point-estimate reading**, as OQ-13's wording suggests: GKP and FWD would likely pass. Showing a limitation would not be required for them.
2. **Statistical reading:** GKP and FWD fail, so the limitation must be shown.
3. **Point-estimate reading, plus a voluntary low-confidence display for GKP and FWD.**

## Recommendation (not a decision)
- The owner confirms whether OQ-13 settles the reading.
  - **Proposal:** if it does, the next version of SIMILARITY_MODEL marks decision 11 as resolved by OQ-13, keeping its section 6 table for information.
- **Either way, option 3's display:** show GKP and FWD as low confidence until the release evaluation shows otherwise. This follows ANALYTICAL_FEASIBILITY recommendation 7 and the selection-optimism figures above. It goes beyond what AC-121 strictly requires under the point-estimate reading.

## Reserved for the owner
- D2: whether OQ-13 settles the reading.
- D2b: whether GKP and FWD are shown as low confidence regardless of the reading.

---

# 5. Question 3: minimum minutes

## Existing requirements
- **FR-28 and AC-048:** candidates below "a minimum playing-time threshold" that "has been configured" are excluded.
- **BR-03, FR-29 and AC-049:** players below it stay searchable.
- **FR-67(a):** "a documented minimum-minutes rule for each half".
- **ANALYTICAL_FEASIBILITY decision 5:** open.

## Evidence

| Position | 450+ pool | 900+ pool | Median overlap of match lists, 450+ vs 900+ pool |
|---|---|---|---|
| GKP | 21 | 20 | 0.88 |
| DEF | 102 | 65 | 0.50 |
| MID | 128 | 55 | 0.37 |
| FWD | 25 | 13 | 0.45 |

Sources: ANALYTICAL_FEASIBILITY 3.5 and SIMILARITY_MODEL 4.3, at gameweek 15.

- **The threshold changes outfield matches** about as much as the feature set does, under every configuration (SIMILARITY_MODEL 4.3).
- **Stricter per-half minimums raise stability, but also the random baseline,** as pools shrink. At 450 per half, FWD falls to 9 players (SIMILARITY_MODEL 3.3).
- **Pools grow through the season,** most of all at 900+ (ANALYTICAL_FEASIBILITY 3.5).
- **Two different thresholds exist:** the product threshold (FR-28: who can be a candidate) and the evaluation's per-half rule (FR-67(a): 270+ per half in Phase 5.3).

## Options
From ANALYTICAL_FEASIBILITY decision 5: a fixed value (for example 450 or 900); a value that rises with the gameweek; or a share of available minutes. Each can be combined with shrinkage or not. The value can be decided now or at the release evaluation.

## Recommendation (not a decision)
- **Make the threshold a configuration value,** recorded with every result (relevant to OQ-08).
- **Choose its value and form at the release evaluation,** on full-season pools, together with the configuration. **No value is recommended here.**
- **Fix the per-half evaluation rule in advance,** as part of question 7.

## Reserved for the owner
D3: whether the value is decided now or at the release evaluation, and, when decided, the value and form.

---

# 6. Question 4: confidence and abstention

## Existing requirements
- **FR-30, NFR-30 and AC-051:** communicate when reliable analysis cannot be performed.
- **AC-121:** "shown to users" where a limitation applies.
- **NFR-31 and BR-08:** similarity is not proof of equivalence.
- **SYSTEM_ARCHITECTURE C6** returns "a confidence or abstention status".
- **ANALYTICAL_FEASIBILITY decision 9:** threshold values "after the season-end evaluation".

## Evidence
The candidate signals are from ANALYTICAL_FEASIBILITY 6.4. Their readiness is this document's assessment.

| Signal | Readiness |
|---|---|
| Reference player below the minimum minutes, or missing required data | Rule-based; needs no calibration |
| Position group with an AC-121 limitation (GKP, FWD) | Evidence exists (section 4) |
| Small pool: K is a large share of it (for example FWD at 900+: 5 of 12 others) | Rule-based; the cut-off is not decided |
| Nearest match unusually far away; poorly separated ranks | **Not calibrated** |
| Match list changes heavily between feature sets or thresholds | Not calibrated; needs extra computation per request |
| Mid-season club change | Data available; effect not measured |
| Player's FPL position doesn't fit their role | **No data signal**; only a person can flag it |

## Options
1. Decide the mechanism and the thresholds now.
2. Decide the mechanism now, and the thresholds after the release evaluation.
3. Decide both later.

## Recommendation (not a decision)
**Option 2:**
- **A three-state status:** normal, low confidence or abstain.
- **Abstain** on rule-based insufficiency (row 1).
- **Low confidence** for GKP and FWD (row 2), and for small pools once a cut-off is chosen (row 3).
- **Show uncalibrated signals descriptively** (rows 4 and 5). They may not trigger abstention until calibrated.
- **A club change is an information flag.** A position misfit is out of scope for V1 automation.

How the status is presented to users belongs to the interface phase.

## Reserved for the owner
D4: options 1–3, and the signal-to-state mapping.

---

# 7. Question 5: the role of ICT

## Existing requirements
- **FR-67(b):** ICT per 90 is the evaluation baseline.
- **FR-26 and NFR-28:** explanations through contributing features.
- **ANALYTICAL_FEASIBILITY recommendation 4** (a recommendation): `ict_index` "stays as the FR-67 baseline", excluded from similarity.

## Evidence
- **For ICT:**
  - in Phase 5.4, no configuration was rated significantly higher than ICT (MODEL_EVALUATION 5.2);
  - ICT's recall of the reviewer's nominees (0.204) was close to B0 (0.226) and B1 (0.242) (MODEL_EVALUATION 5.1).
- **Against ICT as the model:**
  - on stability, all 192 configurations beat ICT for DEF and MID after adjustment (SIMILARITY_MODEL 5.4);
  - its formula is unpublished (ANALYTICAL_FEASIBILITY 4.8);
  - a single composite cannot give a feature-level explanation (FR-26, NFR-28).

## Options
1. **Baseline only** (its FR-67 role).
2. **A displayed comparator** ("players with a similar ICT per 90").
3. **A fallback model** when the main model abstains.

## Recommendation (not a decision)
**Option 1.**
- A fallback would bring back an unexplainable method exactly where confidence is lowest.
- A displayed comparator adds a second ranking that users could read as a second opinion.

**This rests on stability and explainability, not on judged quality.** The review did not show the feature-based configurations to be better than ICT, and the documentation should keep saying so (MODEL_EVALUATION 6).

## Reserved for the owner
D5: options 1–3.

---

# 8. Question 6: expert validation

## Existing requirements
- **AC-122:** judgments and the reviewer are recorded. This is met (MODEL_EVALUATION 7).
- **BR-11, read strictly:** no FPL-derived material is shared with anyone. It is to be revisited before Phase 9.
- **ANALYTICAL_FEASIBILITY 6.2 (method 1) and recommendation 8** (recommendations, not requirements): an expert-reviewed set before any configuration is fixed. This is not met.

## Evidence
MODEL_EVALUATION sections 3, 8 and 9:
- one reviewer, a non-expert who is not independent;
- AI-assisted nominations;
- a compressed rating scale;
- repeats rated alongside their originals.

## Options

| Option | Case for | Case against |
|---|---|---|
| **A. Accept the owner review as a documented V1 limitation** | Consistent with V1's private, personal use: the owner is also V1's only user. No new process. | Any approved configuration rests on unvalidated evidence |
| **B. A second owner review before approval**, fixing 5.4's design weaknesses (on the season-end dataset; repeats in a separate sitting; unknown and unsure used as intended; no AI-assisted nominations, or sources recorded) | Improves the evidence within BR-11 | Still not expert validation. Costs the owner's time. |
| **C. An external expert or independent reviewer** | The only route to expert validation | Requires a deliberate BR-11 decision, because the reviewer would see FPL-derived lists |

## Recommendation (not a decision)
- **Never describe the model as validated** while only option A or B evidence exists.
- **Before approving any configuration,** carry out at least option B, alongside the release evaluation.
- **Consider option C when BR-11 is revisited before Phase 9.**

## Reserved for the owner
D6: A, B or C, and whether A alone is enough for V1.

---

# 9. Question 7, and question 8: Phase 6

## 9.1 Question 7: the release evaluation

### Existing requirements
- **FR-67:** evaluation "before release".
- **ANALYTICAL_FEASIBILITY decision 12:** timing open; recommendation 9 suggests the season end.

### Evidence
At gameweek 15, GKP and FWD have 20–21 players per half and little statistical power (SIMILARITY_MODEL 3.1). A season-end rerun has 19 gameweeks per half and is the main planned way for GKP and FWD to gain power (SIMILARITY_MODEL 8).

### Options
- After gameweek 38 of 2026/27.
- A rolling 38 gameweeks.
- Earlier, at a fixed gameweek.

### Recommendation (not a decision)
**After gameweek 38 of 2026/27.** Its rules should be fixed in writing **before that data exists**, so the selection stays pre-registered as in 5.3 and 5.4:
- the primary rule, including whether SIMILARITY_MODEL 5.4's adjusted test becomes primary (its decision 4);
- the per-half minutes rule;
- the AC-121 reading;
- how the release evaluation and any option B review combine into a selection.

### Reserved for the owner
D7: the timing, and fixing the rules in advance.

## 9.2 Question 8: what Phase 6 can do under deferral

### Existing requirements
- **ROADMAP 8** lists Phase 5 as a dependency of Phase 6, and its tasks include "Integrate similarity calculations".
- **SYSTEM_ARCHITECTURE:** C6 takes "prepared analytical data and a similarity configuration"; S3 holds the configuration; versioning is open (OQ-08); precompute versus per-request is open (OQ-03).

### Infrastructure that can proceed (does not depend on the selection)

| Work | Why it doesn't depend on the selection |
|---|---|
| Directory, search, filtering, profiles, discovery, comparison, history, data status | Outside similarity |
| C5 metric registry: per-90, pools, percentiles | Shared with Phase 5.6. The percentile minimum pool is a separate decision (ANALYTICAL_FEASIBILITY decision 10). |
| C6 engine, **configuration-agnostic:** reads a configuration from S3 and returns candidates, feature contributions and a status (section 6) | The architecture already separates configuration from engine |
| A similarity API returning the configuration version and status with every result | Works for any configuration |
| Tests of behaviour that holds for any configuration: AC-037 (ranking), AC-038 (reference player excluded), AC-039 (empty state), AC-048 to AC-050 (minutes, eligibility before ranking), AC-051 (insufficient data) | Independent of which configuration is used |
| **Proposal:** resolve OQ-08 (configuration versioning) in Phase 6 | With the configuration expected to change at least once, every result must record what produced it |

### User-facing Similar Player Search that may need to wait

| Item | Waits for |
|---|---|
| Showing results to users at all, and with what label | D1 and D9 |
| Describing results as coming from "the approved methodology" (AC-036) | D1 (option C, or approval after the release evaluation) |
| The AC-121 limitation text for GKP and FWD | D2 and the release evaluation |
| Abstention thresholds shown to users | D4 and the release evaluation |
| AC-047 ("restore the default approved weighting") | An approved weighting; none exists |
| Any wording implying validation | D6 |

**How Similar Player Search appears in V1 under deferral** (reserved, D9):
- (i) shown with an "experimental" label, using option B's provisional default;
- (ii) built but hidden until a configuration is approved;
- (iii) backend only in Phase 6, with the choice made in Phase 7.

No recommendation is made between them. Option (i) requires D1 = B.

**OQ-03** (precompute or compute per request) is not decided here. Under deferral, computing per request avoids storing results from an unapproved configuration. Precomputing would need each stored result tagged with its configuration version.

## 9.3 The Phase 5 completion criteria

- **The criterion is unmet.** Under options A or B, ROADMAP 7's "The selected model has documented justification" stays unmet, and Phase 6's dependency on Phase 5 is formally unsatisfied.
- **Proposal:** record Phase 5 as complete except for model selection, which is deferred to the release evaluation, with Phase 6 proceeding on section 9.2's infrastructure. ROADMAP would not change; the exception would be recorded in section 10 once decided.
- **Phase 5.6 is a second exception.** ROADMAP 7.5 begins "After the core similarity engine is validated". Starting Phase 5.6 first needs the same kind of recorded exception.

---

# 10. Decisions reserved for the owner

None of these is decided. Each recommendation is the drafting assistant's and is not approved. Record each decision in the last column when it is made.

| # | Decision | Recommendation (not a decision) | Owner decision |
|---|---|---|---|
| D1 | Configuration: A defer / B experimental provisional default / C evidence-based selection now | A; B acceptable alongside A; not C | |
| D1b | If B or C: which configuration | None made (section 3) | |
| D2 | Does OQ-13 settle AC-121's reading (point estimate)? | Owner to confirm | |
| D2b | Show GKP and FWD as low confidence regardless | Yes | |
| D3 | Minimum minutes: now or at the release evaluation; later the value and form | At the release evaluation; a recorded configuration value | |
| D4 | Confidence mechanism and signal-to-state mapping | Mechanism now, thresholds later (section 6) | |
| D5 | ICT's role | Baseline only | |
| D6 | Expert validation: A / B / C, and whether A alone is enough for V1 | No "validated" wording; at least B before approval; C with BR-11 before Phase 9 | |
| D7 | Release evaluation timing, with its rules fixed in advance | After gameweek 38, with the rules fixed first | |
| D8 | Record the Phase 5 exception; Phase 6 proceeds on infrastructure | Adopt | |
| D9 | How Similar Player Search appears in V1: (i) / (ii) / (iii) | None made | |
| D10 | Proposals: SIMILARITY_MODEL decision 11 marked as resolved by OQ-13 (section 4); OQ-08 resolved in Phase 6 (9.2) | Owner to accept or reject each | |
| D11 | Phase 5.6 starting before validation (an exception to ROADMAP 7.5) | The owner has already chosen this order; record it | |

---

# 11. Change history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-18 | First version: open model-selection questions after Phases 5.3 and 5.4, with requirements, evidence, options and recommendations kept apart. No decision made. |

---

**End of MODEL_DECISION v0.1**
