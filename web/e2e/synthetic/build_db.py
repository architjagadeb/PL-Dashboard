"""Build the synthetic PL-Dashboard database for the browser checks (web/e2e): 20 invented clubs, 280
invented players and 15 gameweeks of random statistics, through the real ingestion pipeline. It holds no
FPL data (BR-11), and its seed is fixed, so every build is the same. Write it outside the repo; the runner
(web/scripts/e2e-synthetic.mjs) uses the system temp folder. Run from the repo root:
    PYTHONPATH=. uv run python web/e2e/synthetic/build_db.py <output dir>
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from tests.ingestion.archive_builder import stats, write_run

RUN = "20261218T060000Z"
GAMEWEEKS = 15
CLUBS = ["Ashford", "Brookvale", "Calder Town", "Dunmore", "Eastwick", "Fernley", "Glenholm", "Harlow Bay",
         "Ironbridge", "Kestrel Park", "Lowmoor", "Marston", "Northgate", "Oakhurst", "Pellham", "Queensferry",
         "Ravensworth", "Stanmore", "Thornbury", "Westholt"]
FIRST = ["Alex", "Ben", "Callum", "Dario", "Eli", "Femi", "Gael", "Hugo", "Ivo", "Jonas", "Kai", "Luca", "Mateo",
         "Nils", "Oren", "Pavel", "Quinn", "Rafa", "Sami", "Tomas", "Umar", "Vito", "Wes", "Yann", "Zeki"]
LAST = ["Abbot", "Brennan", "Castell", "Dorsey", "Ekland", "Farrow", "Garnier", "Holt", "Imrie", "Jarvis", "Kessler",
        "Lindqvist", "Marlow", "Navarro", "Okafor", "Pryce", "Quarry", "Rourke", "Sadler", "Tennant", "Ulrich",
        "Vance", "Whitlock", "Yardley", "Zubiri"]
# Squad shape per club: element_type (1 GKP, 2 DEF, 3 MID, 4 FWD)
SQUAD = [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 3]


def per_match(rng: random.Random, etype: int, minutes: int) -> dict:
    if minutes == 0:
        return stats(minutes=0)
    f = minutes / 90
    def p(x):  # Poisson-ish small counts
        return sum(rng.random() < x * f / 3 for _ in range(3))
    attack = {1: 0.0, 2: 0.05, 3: 0.15, 4: 0.4}[etype]
    create = {1: 0.0, 2: 0.08, 3: 0.2, 4: 0.12}[etype]
    defend = {1: 0.2, 2: 2.5, 3: 1.6, 4: 0.6}[etype]
    xg = round(rng.uniform(0, attack * 1.4) * f, 2)
    xa = round(rng.uniform(0, create * 1.2) * f, 2)
    return stats(
        minutes=minutes, starts=1 if minutes >= 60 else 0,
        goals_scored=p(attack), assists=p(create), clean_sheets=int(rng.random() < 0.3 and minutes >= 60),
        goals_conceded=p(1.2) if etype <= 2 else 0, saves=p(3.5) if etype == 1 else 0,
        yellow_cards=int(rng.random() < 0.12), red_cards=int(rng.random() < 0.01),
        own_goals=int(rng.random() < 0.01), penalties_saved=int(etype == 1 and rng.random() < 0.03),
        penalties_missed=int(etype >= 3 and rng.random() < 0.02),
        bonus=rng.choice([0, 0, 0, 1, 2, 3]), bps=rng.randint(-3, 35),
        influence=round(rng.uniform(0, 40), 1), creativity=round(rng.uniform(0, 30 * (create + 0.1)), 1),
        threat=round(rng.uniform(0, 60 * (attack + 0.05)), 1), ict_index=round(rng.uniform(0, 12), 1),
        clearances_blocks_interceptions=p(defend * 1.5), recoveries=p(defend * 2 + 2), tackles=p(defend),
        defensive_contribution=p(defend * 3),
        expected_goals=xg, expected_assists=xa, expected_goal_involvements=round(xg + xa, 2),
        expected_goals_conceded=round(rng.uniform(0.3, 2.0) * f, 2) if etype <= 2 else 0,
    )


def build(out: Path) -> Path:
    rng = random.Random(20261218)
    teams = [{"id": i + 1, "code": 100 + i, "name": n, "short_name": n.replace(" ", "")[:3].upper()} for i, n in enumerate(CLUBS)]
    events = [{"id": g, "deadline_time": f"2026-{8 + (g + 2) // 4:02d}-{1 + (g * 7) % 27:02d}T17:30:00Z",
               "finished": g <= GAMEWEEKS, "data_checked": g <= GAMEWEEKS, "is_current": g == GAMEWEEKS}
              for g in range(1, GAMEWEEKS + 2)]
    fixtures, fid = [], 1
    ids = [t["id"] for t in teams]
    for g in range(1, GAMEWEEKS + 2):
        order = ids[:1] + ids[1:][g % 19:] + ids[1:][: g % 19]          # circle method
        for i in range(10):
            h, a = order[i], order[19 - i]
            done = g <= GAMEWEEKS
            fixtures.append({"id": fid, "code": 10000 + fid, "event": g,
                             "kickoff_time": f"2026-{8 + (g + 2) // 4:02d}-{2 + (g * 7) % 27:02d}T14:00:00Z",
                             "team_h": h, "team_a": a,
                             "team_h_score": rng.randint(0, 3) if done else None,
                             "team_a_score": rng.randint(0, 3) if done else None})
            fid += 1
    fixture_of = {(f["event"], t): f["id"] for f in fixtures for t in (f["team_h"], f["team_a"])}

    players, history, pid = {}, {}, 1
    names = set()
    for team in teams:
        for slot, etype in enumerate(SQUAD):
            while True:
                first, last = rng.choice(FIRST), rng.choice(LAST)
                if (first, last) not in names:
                    names.add((first, last))
                    break
            starter = slot not in (1, 13)                                 # backup keeper and a squad player
            leaving = rng.random() < 0.04
            players[pid] = {"code": 50000 + pid, "first_name": first, "second_name": last, "web_name": last,
                            "team": team["id"], "element_type": etype, "status": "u" if leaving else "a",
                            "now_cost": 40 + (pid * 7) % 75, "selected_by_percent": f"{(pid * 37) % 500 / 10:.1f}",
                            "birth_date": f"{rng.randint(1992, 2006)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"}
            rows = []
            regular = rng.random()
            for g in range(1, GAMEWEEKS + 1):
                if leaving and g > 8:
                    break
                if starter and rng.random() < 0.75 + regular * 0.2:
                    minutes = rng.choice([90, 90, 90, 85, 78, 70, 62])
                elif rng.random() < 0.35:
                    minutes = rng.choice([10, 18, 25, 33])
                else:
                    minutes = 0
                rows.append((fixture_of[(g, team["id"])], per_match(rng, etype, minutes)))
            history[pid] = rows
            pid += 1

    data = {"teams": teams,
            "element_types": [{"id": i + 1, "singular_name_short": s} for i, s in enumerate(["GKP", "DEF", "MID", "FWD"])],
            "events": events, "fixtures": fixtures, "players": players, "history": history, "history_past": {},
            "total_overrides": {}, "live_overrides": {}, "history_overrides": {}}
    out.mkdir(parents=True, exist_ok=True)
    db = out / "synthetic.sqlite"
    for p in out.glob("synthetic.sqlite*"):
        p.unlink()
    c = connect(db)
    migrate(c)
    c.close()
    write_run(out / "archive", RUN, data)
    result = ingest(out / "archive", db, RUN, log_path=out / "log")
    print("ingest:", result.outcome, "| players:", len(players), "| clubs:", len(teams))
    return db


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: build_db.py <output dir>")
    build(Path(sys.argv[1]))
