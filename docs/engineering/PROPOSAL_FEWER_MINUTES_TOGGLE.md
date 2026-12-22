# PL-Dashboard

## Proposal: "Include players with fewer minutes" on the Similar tab

**Status:** approved 2026-12-19 (Stage 7).
- **Backend:** built in Phase 7A, as written in section 3. It adds one read-only helper endpoint, `GET /api/v1/similar/options`, which tells the frontend the opt-in threshold and whether the switch is available (see STAGE7_INSIGHTS.md).
- **Frontend:** built in Phase 7C (2026-12-22), with one change from section 1: the switch sits above the results frame, not under the list header, so it keeps keyboard focus while the other list loads.

**Decision it follows:** the V1.1 decision. **900 minutes stays the default.** Lists below 900 minutes are available only when the scout asks for them, and are always marked low confidence with their reasons.

**Evidence:** `docs/ML_ROADMAP.md` (V1.1 proposal) and `docs/analytics/ML_EVAL_BASELINES.md` sections 7 and 13.

---

## 1. What the scout sees

- **The toggle.** A switch on the Similar tab, under the list header, reads "Include players with fewer minutes". It is **off** by default, every time the tab opens, and its state lives in the URL (`?fewer=1`) so a link reproduces the view.
- **When it is on:**
  - The list is built from a larger pool: every player at or above the **opt-in threshold** (section 2), not only those with 900+.
  - A player under 900 minutes, whose Similar tab today says the list is unavailable, gets a list.
  - The header says which pool is in use, for example "Players with 459+ minutes (30% of the minutes possible so far)".
  - The list is always **low confidence**. The reasons use the existing "Why confidence is low" block, for example "minimum minutes set to 459: only 900+ was validated (Phase 5.4 review)". Rows under 900 minutes keep the existing "Under validated minutes" chip.
- **When it is off:** the tab is exactly what it is today, and the request is the same request.

Nothing else changes: the comparison, the shortlist, the profile and the directory. No score, tier or ranking of quality is added.

## 2. The opt-in threshold

opt-in minutes = min(900, max(450, round(0.3 × 90 × final gameweeks)))

- **0.3 × 90 × final gameweeks** is the automatic 30% threshold the owner chose to study.
- **450 is the owner's floor** (2026-12-18): no player under 450 minutes is ever compared. At gameweek 15 the 30% rule gives 405, so the floor applies and the opt-in threshold is **450**. The rule rises above the floor from gameweek 17 (459).
- **900 is the cap.** From gameweek 34 the 30% rule passes 900 (918). The toggle would then be stricter than the default, so it is hidden: everyone with a list already has one.

## 3. Backend changes

The frozen configuration, the service and the existing endpoints are not edited.

1. **A new endpoint, `GET /api/v1/players/{player_id}/similar/extended`.** Same query parameters (`limit`) and the same response model (`SimilarResponse`) as `/similar`.
   - **Why a new endpoint rather than a parameter on `/similar`:** the ground rules say the existing API endpoints are not changed, and a separate route keeps the validated path byte-for-byte as it is.
   - **Pool:** it builds a settings value for each request with `dataclasses.replace(SimilaritySettings(), min_minutes=opt_in_minutes)`. This is a copy of the frozen settings with one field changed. `settings.py` is not edited.
   - **Ranking and explanations:** the same `similar_players` service, so the per-feature contributions and "Matches on" / "Differs on" are computed exactly as in V1.
2. **Confidence: no new code.** `service._confidence` already adds "minimum minutes set to N: only 900+ was validated" whenever `min_minutes < validated_min_minutes`, plus the existing reasons: a query player under 900, candidates under 900, and the GKP/FWD caution. Every extended list is therefore low confidence.
3. **Metadata.** The response's `pool.min_minutes` carries the opt-in threshold, `pool.validated_min_minutes` stays 900, and `meta.similarity_configuration_version` stays `experimental-b0-v1`. It is the same method with a different pool, not a new model.
4. **Threshold helper.** A small, tested function `opt_in_minutes(final_gameweeks)` implements the formula in section 2. The final-gameweek count comes from the dataset metadata the API already reads.
5. **Tests (synthetic data):**
   - `/similar` returns exactly what it returned before the change, for every 900+ player of the synthetic dataset. This is a snapshot test.
   - `/similar/extended` is always low confidence, and includes players between the opt-in threshold and 900.
   - The floor (450) and the cap (900) of `opt_in_minutes`.
   - A player under the opt-in threshold gets the existing abstention, not a list.

## 4. Frontend changes

The frontend is frozen. This is the UI work the owner would be approving.

1. **API client and hooks:** `api.similarExtended(id, limit)` in `web/src/api/client.ts` and `useSimilarExtended` in `web/src/api/hooks.ts`, with a separate query key (`['similar-extended', id, limit]`) so the two lists are never mixed in the cache.
2. **The Similar tab** (`web/src/pages/player/SimilarPlayers.tsx`):
   - the switch, from the existing shadcn component set, bound to the `fewer` URL parameter in the same way as `limit`;
   - the pool line in the header ("Players with N+ minutes …").
   - Everything else, including the confidence flag, the reasons list, the chip and the explanations, is already rendered from the response and needs no change.
3. **Copy:**
   - Switch label: "Include players with fewer minutes".
   - Helper text: "Adds players with N+ minutes. These lists were not part of the validated review and are shown as low confidence."
   - No wording that implies better or worse players.
4. **Tests:**
   - The switch is off by default, and turning it on adds `?fewer=1` and calls the extended endpoint.
   - The header shows the pool.
   - Turning it off restores the default request.
   - The axe accessibility check passes with the switch on and off.
   - Synthetic data only (BR-11).

## 5. How the 153 validated lists stay untouched

- **A separate path.** The default tab calls `/similar` with the frozen settings, as today. Lists from the larger pool come only from `/similar/extended`, and only when the scout turns the switch on.
- **No shared state.** The extended request builds its own pool and settings copy. Nothing is cached between the two endpoints on the server, and the frontend keys them separately.
- **Why an extended list for a 900+ player can differ from its validated list:** adding players to the pool changes the position's z-scores. Those lists are never presented as the validated ones: they are always low confidence, and they appear only with the switch on.
- **A check the owner can run locally:** `uv run python -m backend.similarity.review` already rebuilds every 900+ list with the frozen settings. A new local command would compare them with the Phase 5.4 review files (git-ignored), reporting only "153 of 153 identical". It would run before and after the change. Real lists are never committed (BR-11).
- **Committed test:** the synthetic snapshot test in section 3 shows that the default endpoint's output does not change.

## 6. Open questions for the owner

1. **Toggle state:** should it be remembered per session, or always start off? Recommendation: always off, with the URL only.
2. **Shortlist and comparison:** should the shortlist and comparison show that a player was added from an extended list? Recommendation: no; they don't show list provenance today.
3. **Next season:** should the threshold switch to the 30% rule as the default once the gameweek 20, 25 and 38 re-runs support it? That is a later decision, under the decision rule.
