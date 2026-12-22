"""Sorting, filters, leaderboards, price and comparison leaders on synthetic data (no FPL data)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import comparison, metrics
from backend.api.app import create_app
from backend.api.data import Dataset, DataSource
from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from backend.insights import store
from backend.similarity import read_model
from tests.api.test_players import BASE, URL, names
from tests.ingestion.archive_builder import base_data, stats, write_run

LEADERS = "/api/v1/leaders"
# name: (type, birth date, price, owned, gameweek 1 stats, gameweek 2 stats)
SQUAD = {
    "Ash": (4, "2005-01-01", 105, "50.5", dict(minutes=90, goals_scored=2, expected_goals=0.5), dict(minutes=90)),
    "Bee": (4, "1995-01-01", 80, "10.0", dict(minutes=90, goals_scored=1, expected_goals=1.5), dict(minutes=90, goals_scored=1)),
    "Cat": (3, None, 55, "0.1", dict(minutes=0), dict(minutes=10, goals_scored=1, yellow_cards=1)),
    "Dee": (1, "2000-01-01", None, None, dict(minutes=90, saves=5), dict(minutes=90, saves=1)),
}


@pytest.fixture(scope="module")
def setup(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("discovery")
    data = base_data()
    data["players"], data["history"], data["history_past"] = {}, {}, {}
    for pid, (name, (etype, born, price, owned, one, two)) in enumerate(SQUAD.items(), 1):
        data["players"][pid] = {"code": 9000 + pid, "first_name": "Syn", "second_name": name, "web_name": name, "team": 1 + pid % 2,
                                "element_type": etype, "status": "a", "birth_date": born}
        if price is not None:
            data["players"][pid] |= {"now_cost": price, "selected_by_percent": owned}
        data["history"][pid] = [(1, stats(**one)), (2, stats(**two))]
    path = tmp / "store.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    run = "20261216T154842Z"
    write_run(tmp / "archive", run, data)
    assert ingest(tmp / "archive", path, run, log_path=tmp / "log").outcome == "succeeded"
    return tmp, path, data


@pytest.fixture(scope="module")
def client(setup):
    return TestClient(create_app(setup[1]), base_url=BASE)


def board(client, **params):
    r = client.get(LEADERS, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def places(body):
    return [(i["place"], i["player"]["display_name"], i["value"]["value"]) for i in body["items"]]


# --- price and ownership -------------------------------------------------------------------------

def test_price_and_ownership_reach_the_directory_and_profile(client):
    items = {i["display_name"]: i for i in client.get(URL).json()["items"]}
    assert items["Ash"]["market"] == {"price": {"value": 10.5, "state": "recorded"}, "selected_by": {"value": 50.5, "state": "recorded"}}
    assert items["Dee"]["market"]["price"] == {"value": None, "state": "missing"}
    assert client.get(f"{URL}/{items['Ash']['player_id']}").json()["market"] == items["Ash"]["market"]


def test_a_price_change_is_stored_and_an_unchanged_run_rewrites_nothing(setup, tmp_path):
    _, _, data = setup
    path = tmp_path / "s.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    prices = []
    for run, cost in (("20261216T154842Z", 105), ("20261217T154842Z", 105), ("20261218T154842Z", 107)):
        data["players"][1]["now_cost"] = cost
        write_run(tmp_path / "a", run, data)
        result = ingest(tmp_path / "a", path, run, log_path=tmp_path / "log")
        c = connect(path)
        prices.append((result.counts["player_seasons_written"], c.execute("SELECT max(price_tenths) FROM player_season").fetchone()[0]))
        c.close()
    data["players"][1]["now_cost"] = 105
    assert prices == [(4, 105), (0, 105), (1, 107)]


# --- directory -----------------------------------------------------------------------------------

def test_sorting_puts_missing_values_last_in_both_directions(client):
    assert names(client.get(URL, params={"sort": "price"})) == ["Ash", "Bee", "Cat", "Dee"]
    assert names(client.get(URL, params={"sort": "price", "order": "asc"})) == ["Cat", "Bee", "Ash", "Dee"]
    assert names(client.get(URL, params={"sort": "age", "order": "asc"})) == ["Ash", "Dee", "Bee", "Cat"]
    assert names(client.get(URL, params={"order": "desc"})) == ["Dee", "Cat", "Bee", "Ash"]


def test_sorting_by_a_statistic_ties_by_name_and_respects_the_basis(client):
    assert names(client.get(URL, params={"sort": "goals_scored"})) == ["Ash", "Bee", "Cat", "Dee"]
    assert names(client.get(URL, params={"sort": "goals_scored", "basis": "per_90"})) == ["Cat", "Ash", "Bee", "Dee"]


def test_filters_count_missing_values_apart(client):
    r = client.get(URL, params={"price_max": 8})
    assert names(r) == ["Bee", "Cat"] and r.json()["excluded_missing_count"] == 1        # Dee has no price
    r = client.get(URL, params={"age_max": 28, "min_minutes": 100})
    assert names(r) == ["Ash", "Dee"] and r.json()["excluded_missing_count"] == 0        # Cat fails on minutes anyway
    assert names(client.get(URL, params={"stat_min": ["goals_scored:1", "expected_goals:1"]})) == ["Bee"]


def test_columns_are_returned_in_order(client):
    ash = client.get(URL, params={"column": ["goals_minus_expected", "goals_scored"]}).json()["items"][0]
    assert [c["metric_id"] for c in ash["stats"]] == ["goals_minus_expected", "goals_scored"]
    assert ash["stats"][0]["total"]["value"] == 1.5 and ash["stats"][1]["per_90"]["value"] == 1


@pytest.mark.parametrize("params, field", [({"sort": "vibes"}, "sort"), ({"column": "vibes"}, "column"),
                                           ({"stat_min": "goals_scored"}, "stat_min"), ({"stat_min": "goals_scored:nan"}, "stat_min"),
                                           ({"stat_min": "vibes:1"}, "stat_min")])
def test_bad_parameters_are_named(client, params, field):
    r = client.get(URL, params=params)
    assert r.status_code == 422 and r.json()["errors"][0]["field"] == field


# --- leaderboards --------------------------------------------------------------------------------

def test_ties_share_a_place_and_players_on_zero_are_not_ranked(client):
    body = board(client, metric="goals_scored")
    assert places(body) == [(1, "Ash", 2), (1, "Bee", 2), (3, "Cat", 1)] and body["ranked"] == 3
    assert places(board(client, metric="saves")) == [(1, "Dee", 6)]


def test_per_90_boards_need_minutes(client):
    body = board(client, metric="goals_scored", basis="per_90")
    assert body["min_minutes"] == 900 and body["items"] == []
    assert [p[1] for p in places(board(client, metric="goals_scored", basis="per_90", min_minutes=0))] == ["Cat", "Ash", "Bee"]


def test_a_window_counts_only_the_latest_gameweeks(client):
    body = board(client, metric="goals_scored", window=1)
    assert places(body) == [(1, "Bee", 1), (1, "Cat", 1)]
    assert body["period"] == {"kind": "gameweek_range", "season": "2026/27", "from_gameweek": 2, "to_gameweek": 2}
    assert [i["minutes"] for i in body["items"]] == [90, 10]
    assert places(board(client, metric="goals_scored", window=30)) == places(board(client, metric="goals_scored"))
    assert [p[1] for p in places(board(client, metric="goals_scored", window=1, basis="per_90"))] == ["Bee"]


def test_goals_minus_xg_both_ways(client):
    assert places(board(client, metric="goals_minus_expected")) == [(1, "Ash", 1.5), (2, "Cat", 1), (3, "Bee", 0.5)]
    assert places(board(client, metric="goals_minus_expected", order="asc")) == []      # nobody is under
    assert [p[1] for p in places(board(client, metric="goals_minus_expected", window=2, position="MID"))] == ["Cat"]


def test_unknown_metric_and_minutes_per_90_are_refused(client):
    assert client.get(LEADERS, params={"metric": "vibes"}).status_code == 422
    assert client.get(LEADERS, params={"metric": "minutes", "basis": "per_90"}).status_code == 422


def test_missing_values_are_never_ranked_as_zero(monkeypatch, setup):
    m = read_model.load(setup[1])
    t = m.totals.copy()
    t.loc[t.index[0], "goals_scored"] = np.nan
    m = replace(m, totals=t)
    monkeypatch.setattr(DataSource, "current", lambda self: Dataset(m))
    c = TestClient(create_app(setup[1]), base_url=BASE)
    assert [p[1] for p in places(board(c, metric="goals_scored"))] == ["Bee", "Cat"]
    assert metrics.values(m, "goals_minus_expected", "total").isna().sum() == 1


# --- comparison leaders --------------------------------------------------------------------------

def _values(*figures, state="recorded"):
    return [{"player_id": str(i), "total": {"value": f, "state": state}, "per_90": {"value": f, "state": state}} for i, f in enumerate(figures)]


def test_leader_rules():
    lead = comparison.leader
    assert lead("tackles", _values(1, 3, 2), "total") == "1"
    assert lead("tackles", _values(3, 3, 2), "total") is None                                # a tie
    assert lead("yellow_cards", _values(1, 3), "per_90") == "0"                              # lower leads
    assert lead("yellow_cards", _values(1, 3), "total") is None                              # playing less is not a lead
    assert lead("influence", _values(1, 3), "per_90") is None and lead("minutes", _values(1, 3), "total") is None
    assert lead("tackles", [*_values(3), *_values(None, state="missing")], "total") is None


def test_comparison_names_leaders_and_fills_percentiles(setup, tmp_path):
    c = TestClient(create_app(setup[1], insights_dir=tmp_path), base_url=BASE)
    ids = {i["display_name"]: i["player_id"] for i in c.get(URL).json()["items"]}
    store.write(tmp_path, {"schema": store.SCHEMA, "created_utc": "2026-12-19T06:30:00.000000Z", "dataset_version": 1, "data_gameweek": 2,
                           "percentiles": {"players": {ids["Ash"]: [{"statistic": "goals_scored", "percentile": 75.0}]}}, "forecast": {}})
    body = c.post("/api/v1/comparison", json={"player_ids": [ids["Ash"], ids["Bee"]]}).json()
    by = {m["metric_id"]: m for m in body["metrics"]}
    assert by["goals_scored"]["leader_total"] is None and by["expected_goals"]["leader_total"] == ids["Bee"]
    assert [v["percentile"] for v in by["goals_scored"]["values"]] == [{"value": 75, "state": "recorded"}, {"value": None, "state": "undefined"}]
    assert by["yellow_cards"]["lower_leads"] and not by["goals_scored"]["lower_leads"]
    assert {n["code"] for n in body["notices"]} == {"descriptive_comparison", "percentiles_by_position"}
