# PL-Dashboard
## Position percentiles (ML_ROADMAP Stage 3, step 4)

Built 2026-12-19. NumPy only. **In the UI since 2026-12-22,** on the player profile's Percentiles tab (ML_ROADMAP decision 4).

- **Code:** `ml/profiles/percentiles.py`
- **Aggregate run:** `uv run python -m ml.profiles`
- **Tests:** `tests/ml_profiles/test_percentiles.py`

# 1. What a percentile is here

For one statistic and one position, the pool is every player of that position with at least the **current threshold's minutes**: V1's `SimilaritySettings.min_minutes`, read (not changed), which is 900 today. Players below the threshold get no percentile.

Within the pool, a player's percentile is:

> 100 × (players with a lower per-90 value + ½ × players with the same value, him included) / pool size

This is the standard "mid-rank" percentile, chosen because of ties:
- Players who share a value share one number.
- In a pool of 4 with values 1, 2, 3, 4, the percentiles are 12.5, 37.5, 62.5 and 87.5, so nobody is at an exact 0 or 100.
- Three players on 0 and one on 5 give 37.5, 37.5, 37.5 and 87.5.

The per-90 values come from V1's own code (`ml.data.frames.per90`), so a percentile always matches the per-90 figure V1 shows. Players who left the league this season stay in the pool, as in V1.

# 2. Rules

1. **Per statistic only.** Each number comes from one statistic alone.
2. **Within the player's own position pool, at the current threshold.**
3. **Never averaged, summed or combined across statistics.**
   - The module has no function that does it.
   - A test checks that changing one statistic changes no other statistic's percentiles.
   - Another checks that the module has no function named like a mean, score, overall or rating.
   - A combined percentile would be a quality rating.
4. **Labelled as where a player sits, not quality.** See section 4.

# 3. Which statistics

**Candidates:** player-level per-90 rates only:
- goals, assists, xG, xA;
- clearances, blocks and interceptions (CBI), recoveries, tackles;
- saves, penalties saved;
- yellow cards, red cards, own goals, penalties missed.

**Excluded, with reasons:**

| Statistic | Why |
|---|---|
| Bonus, BPS, influence, creativity, threat, ICT index | FPL scoring composites. A percentile of a rating is a rating. |
| Clean sheets, goals conceded, xG conceded | Team-level outcomes. They describe the team, not the player, and were the team-identity leak in the similarity work. |
| Defensive contribution, xG involvements | Sums of other statistics. Using them would combine statistics. |
| Starts | Not a per-90 quantity. |

**Withheld per position:** a statistic is not given for a position when fewer than half of that pool have any. Then most of the pool shares one tied value and the number says little, as with red cards.

**On the current dataset** (dataset 3, to gameweek 15, 900+ minutes):

| Position | Players | Statistics given | Withheld (fewer than half have any) |
|---|---|---|---|
| GKP | 20 | xA, CBI, recoveries, saves | goals, assists, xG, tackles, penalties saved, cards, own goals, penalties missed |
| DEF | 65 | assists, xG, xA, CBI, recoveries, tackles, yellow cards | goals, saves, penalties saved, red cards, own goals, penalties missed |
| MID | 55 | goals, assists, xG, xA, CBI, recoveries, tackles, yellow cards | saves, penalties saved, red cards, own goals, penalties missed |
| FWD | 13 | goals, assists, xG, xA, CBI, recoveries, tackles, yellow cards | saves, penalties saved, red cards, own goals, penalties missed |

**Ties that remain:**
- 46% of defenders have 0 assists, a third of midfielders 0 goals, and 35% of goalkeepers 0 xA.
- These players share one percentile, and the label says how many share it.
- For the continuous statistics (xG, xA, CBI, recoveries, tackles), the largest tie is 1–2 players.

**Small pools:**
- **Forwards (13):** one place moves the percentile by about 8 points. These are coarse.
- **Goalkeepers (20):** one place moves it by 5 points.

The label says so for any pool under 20.

# 4. How they would be labelled

The label states **counts** and the comparison group in plain words, with the percentile as a secondary figure.

"Other" players means the pool size minus the player himself. With the current pool of 55 midfielders, that is 54. The values below are made up for illustration:

> 2.50 tackles per 90: more than 40 of the 54 other midfielders with 900+ minutes (percentile 74 in this group).

> No tackles so far; 19 of the 54 other midfielders with 900+ minutes also have none.

> … Small group (13 players): one place moves the percentile by 8 points.

**Rules for any future display:**
- **Say what is compared:** the statistic, per 90, the position and the threshold. The season and the latest gameweek go alongside.
- **"More than N of M"** or **"percentile P in this group"**. Never "top 10%", "elite", "good", "poor", "best", "worst", "rank", "better than", or a medal or position number.
  - The tests check the label text for these words.
  - "More" describes the count of an event. For yellow cards it is plainly not praise, which is the point: the wording is the same for every statistic.
- **One colour scale, from dim to bright** (owner decision, 2026-12-22; it was "no colour scale"). It shows how far along the pool the value sits, always with the number beside it, and never red to green: high is not good for every statistic. No traffic lights, stars or score-like bars.
- **One statistic per line.** Never a radar or a summary figure that adds them up visually: the area of a radar chart is itself a combination.
- **Ties and small groups are said in words,** as above.

# 5. Tests (synthetic data)

- **The formula:** exact mid-rank values, with and without ties.
- **Pools:**
  - only players at or above the threshold get a percentile;
  - the pool size is that position's count;
  - changing every midfielder leaves every defender's percentiles unchanged;
  - the threshold moves the pool (450, 900, 1,300).
- **Never combined:**
  - reshuffling one statistic changes no other statistic's percentiles;
  - the output has one row per (player, statistic) and no aggregate column;
  - no function in the module is named like an average, score or rating.
- **Withheld statistics:**
  - a statistic held by 10% of the pool is withheld, with its reason;
  - the excluded composites, team outcomes and sums are never candidates.
- **Labels:**
  - exact wording for a pool of 55, so "54 other" (the pool minus the player), including the "none so far" case and the small-group note;
  - none of the quality words appear.
