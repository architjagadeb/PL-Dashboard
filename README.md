# PL-Dashboard

A Premier League dashboard with two modes. **Fan mode** answers questions like "who's the next Saka?". **Scout mode** gives you leaders, comparisons, player types, forecasts and similar players.

It never gives a player an overall rating. Players are ranked only by a statistic you can name, and a forecast reaches the app only if it beats a simple baseline.

![The finder: a star on the right, and the young players with the most similar numbers on the left](docs/images/finder.png)

*All players and clubs in these screenshots are made up.*

## Do the models work?

Measured on the 2026/27 season to gameweek 15 (683 players, 9,950 player-gameweeks). Everything is retested as the season goes on.

### Forecasts: three of seven targets beat the baseline

Each forecast covers the next 3 gameweeks. The model is gradient boosting, tested only on gameweeks it had not seen. It has to beat the better of two baselines: the player's last 5 gameweeks, or their season so far.

| Target | Baseline error | Model error | Difference (95% interval) | Result |
|---|---|---|---|---|
| Minutes, 3-gameweek total | 35.67 | **33.84** | −1.83 (−3.11 to −0.49) | **Better, in the app** |
| Expected goals per 90 | 0.11 | **0.09** | −0.01 (−0.02 to −0.01) | **Better, in the app** |
| Expected assists per 90 | 0.06 | **0.05** | −0.01 (−0.01 to −0.00) | **Better, in the app** |
| Clearances, blocks, interceptions per 90 | 1.26 | 1.24 | −0.02 (−0.10 to +0.06) | Not proven, left out |
| Recoveries per 90 | 1.32 | 1.26 | −0.06 (−0.15 to +0.01) | Not proven, left out |
| Tackles per 90 | 0.69 | 0.67 | −0.02 (−0.06 to +0.03) | Not proven, left out |
| Saves per 90 | 0.98 | 1.08 | +0.11 (−0.05 to +0.29) | Not proven, left out |

Error is the mean absolute error, so lower is better.

- **Goals and assists looked like big wins, and were rejected.** Most players score nothing in 3 gameweeks, so the model learned to say "about zero" for everyone. That lowers the error and tells you nothing.
- **Forecast ranges aim to hold 80% of outcomes.** After calibration they held 83% for expected goals and expected assists. Minutes ranges held 91%, so they are wider than they need to be.
- **The chance of playing is well calibrated.** When the model said about 85%, players played 86% of the time.

### Similar players: 13 alternatives, none clearly better

Nobody has a list of which players are "truly" similar. So the test hides who a player is, and checks whether the method can find them again from a separate set of their matches. It does this twice: odd against even gameweeks, and last season against this one.

The score is mean reciprocal rank: 1.0 means the right player always comes first.

| Method | Odd / even gameweeks | Last season / this season |
|---|---|---|
| Random guess | 0.12 | 0.10 |
| **The method in the app** | **0.24** (0.20 to 0.29) | **0.29** (0.23 to 0.35) |
| Closest challenger: cosine with shrinkage | 0.27 (0.22 to 0.32) | 0.32 (0.26 to 0.38) |
| Mahalanobis distance | 0.23 (0.19 to 0.28) | 0.23 (0.17 to 0.29) |

Players with 900+ minutes, 95% intervals in brackets.

- **The method in the app** compares 7 per-90 statistics (5 for goalkeepers) within a position. It does two to three times better than chance, which is useful but far from certain.
- **The challenger's lead could be noise,** so the app's method stays. The two meet again at gameweek 20.
- **Adding every statistic seemed to help, but mostly found the player's club.** The gain came from team results and Fantasy Premier League's own scores, and it vanished against last season.

### Player types: midfielders only

Types are shown only when they survive retesting. Midfielders split into two groups. Defenders looked just as clear, but a defender's type in odd gameweeks said nothing about their type in even ones, so they get none. There are too few goalkeepers and forwards to try.

**More detail:** [a ten-minute summary](docs/analytics/ML_FINDINGS.md), then the full results for [similarity](docs/analytics/ML_EVAL_BASELINES.md), [forecasts](docs/analytics/ML_FORECAST_BASELINES.md) and [player types](docs/analytics/ML_PLAYER_TYPES.md).

## What's in it

| Fan mode | Scout mode |
|---|---|
| **Who's next:** young players with numbers like a star's | **Leaders:** any statistic, total or per 90, season or last 5 gameweeks |
| **Player page:** the season in plain sentences | **Player page:** percentiles, trends, forecasts and similar players |
| **Player card:** an image to download or copy | **Player map:** any two statistics on a chart, with player types |
| **X or Y?** who leads on what | **Compare:** 2 to 4 players on every statistic |
| **Leaderboards** | **Shortlist:** saved in your browser, with CSV export |

| | |
|---|---|
| ![Player page](docs/images/player.png) | ![Leaders](docs/images/leaders.png) |
| ![Compare](docs/images/compare.png) | ![Player map](docs/images/map.png) |

## Try it with made-up players

You need [uv](https://docs.astral.sh/uv/) and Node.js. No real data is needed: this builds 20 invented clubs and 280 invented players.

```sh
uv sync
(cd web && npm ci)

# Build the made-up season, then its percentiles and forecasts (about a minute)
PYTHONPATH=. uv run python web/e2e/synthetic/build_db.py demo.local
uv run python -m ml.serve --database demo.local/synthetic.sqlite --archive none --out demo.local/insights

# Start the API, and leave it running
uv run python -m backend.api --database demo.local/synthetic.sqlite
```

In a second terminal:

```sh
cd web && npm run dev
```

Then open http://localhost:5173.

## Run it with real data

The data comes from the Fantasy Premier League API and is **not included in this repository**. Check its terms before you use or share it.

```sh
mkdir -p data
uv run python -m backend.database.migrate data/pl_dashboard.sqlite
uv run python -m backend.ingestion.update    # about 20 minutes: at most one request a second
uv run python -m backend.api
```

Start the website as above. On a Mac, `uv run python -m backend.ingestion.schedule install` runs the update every day at 06:00. While a gameweek is still being confirmed, an update is rejected and the last good data stays in place.

The API accepts connections only from your own computer, unless you start it with `--public HOST`.

### Publishing it, with accounts

On a public site fan mode is open and scout mode needs a free account ([ADR-0006](docs/decisions/ADR/ADR-0006-accounts.md)).

1. In a Supabase project's SQL editor, run `supabase/migrations/0001_shortlist.sql`, then `supabase/checks/shortlist_rules.sql`.
2. Copy `web/.env.example` to `web/.env.production.local` and fill it in. It holds no secrets, and git ignores it.
3. Try it locally: `uv run python -m backend.api --accounts https://<project>.supabase.co` and `cd web && npm run dev:accounts`.
4. `uv run python scripts/build_site.py` builds the upload folder. It stops if the sign-in settings are missing.

## How it fits together

```mermaid
flowchart LR
    FPL[Fantasy Premier League API] --> Archive[Raw archive]
    Archive --> Checks[Validation]
    Checks --> DB[(SQLite)]
    DB --> ML[Percentiles, forecasts, player types]
    DB --> API[FastAPI]
    ML -->|JSON file| API
    API --> Web[React website]
```

| Folder | What it holds |
|---|---|
| `backend/` | Data collection, validation, the database, similar players and the API |
| `ml/` | The test harness, experiments, forecasts, percentiles and player types |
| `analysis/` | Early data exploration and similarity research |
| `web/` | The website: React, TypeScript and Tailwind. [How it is designed](web/DESIGN.md) |
| `docs/` | Requirements, decisions, data notes and results |

## Tests

```sh
uv run pytest -q                       # Python: about 5 minutes
cd web && npm test && npm run lint     # website
npx playwright install chromium        # once, before the browser checks
npm run e2e                            # accessibility, layout and touch sizes in a real browser
```

Every test uses made-up players.

## Limits

- **It is early in the season.** With 15 gameweeks, small differences between methods cannot be told apart.
- **It sees only what the source records.** There is no passing, dribbling, pressing or position on the pitch.
- **Forecasts do not know about injuries or suspensions yet.** That data is being collected.
- **Similar numbers do not mean a similar style,** and nothing here says who is the better player.
