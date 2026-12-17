-- 0001_initial_schema
-- The V1 schema exactly as specified in docs/database/RELATIONAL_SCHEMA.md v0.2:
-- 21 STRICT tables, 2 views and 22 triggers. No secondary indexes (INDEXING_STRATEGY IX-2).
-- Run by backend/database/migrate.py inside one BEGIN IMMEDIATE transaction.

-- Tables, in dependency order

CREATE TABLE schema_migration (
    version        INTEGER PRIMARY KEY CHECK (version >= 1),
    name           TEXT    NOT NULL CHECK (length(name) > 0),
    applied_at_utc TEXT    NOT NULL CHECK (applied_at_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(applied_at_utc, 1, 19)) IS substr(applied_at_utc, 1, 19))
) STRICT;

CREATE TABLE provider (
    provider_code TEXT PRIMARY KEY CHECK (length(provider_code) > 0),
    name          TEXT NOT NULL
) STRICT;

CREATE TABLE competition (
    competition_code TEXT PRIMARY KEY CHECK (length(competition_code) > 0),
    name             TEXT NOT NULL
) STRICT;

CREATE TABLE season (
    season_id        TEXT    PRIMARY KEY CHECK (season_id GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]'),
    competition_code TEXT    NOT NULL REFERENCES competition (competition_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    start_year       INTEGER NOT NULL,
    granularity      TEXT    NOT NULL CHECK (granularity IN ('match', 'season')),
    UNIQUE (competition_code, start_year),
    CHECK (CAST(substr(season_id, 1, 4) AS INTEGER) = start_year),
    CHECK (CAST(substr(season_id, 6, 2) AS INTEGER) = (start_year + 1) % 100)
) STRICT;

CREATE TABLE position (
    position_code TEXT    PRIMARY KEY CHECK (position_code IN ('GKP', 'DEF', 'MID', 'FWD')),
    label         TEXT    NOT NULL,
    sort_order    INTEGER NOT NULL UNIQUE
) STRICT;

CREATE TABLE statistic (
    statistic_code  TEXT    PRIMARY KEY CHECK (length(statistic_code) > 0),
    label           TEXT    NOT NULL,
    unit            TEXT    NOT NULL,
    value_type      TEXT    NOT NULL CHECK (value_type IN ('integer', 'decimal')),
    allows_negative INTEGER NOT NULL CHECK (allows_negative IN (0, 1)),
    is_additive     INTEGER NOT NULL CHECK (is_additive IN (0, 1)),
    sort_order      INTEGER NOT NULL UNIQUE
) STRICT;

CREATE TABLE statistic_availability (
    provider_code  TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id      TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    statistic_code TEXT    NOT NULL REFERENCES statistic (statistic_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    is_recorded    INTEGER NOT NULL CHECK (is_recorded IN (0, 1)),
    evidence       TEXT    NOT NULL CHECK (length(evidence) > 0),
    PRIMARY KEY (provider_code, season_id, statistic_code)
) STRICT;

CREATE TABLE ingestion_run (
    run_id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_code                TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    source_run_id                TEXT    NOT NULL CHECK (length(source_run_id) > 0),
    source_run_time_utc          TEXT    NOT NULL CHECK (source_run_time_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(source_run_time_utc, 1, 19)) IS substr(source_run_time_utc, 1, 19)),
    started_at_utc               TEXT    NOT NULL CHECK (started_at_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(started_at_utc, 1, 19)) IS substr(started_at_utc, 1, 19)),
    finished_at_utc              TEXT             CHECK (finished_at_utc IS NULL OR (finished_at_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(finished_at_utc, 1, 19)) IS substr(finished_at_utc, 1, 19))),
    outcome                      TEXT    NOT NULL CHECK (outcome IN ('succeeded', 'failed')),
    failure_category             TEXT,
    latest_final_season_id       TEXT,
    latest_final_gameweek_number INTEGER,
    CHECK ((outcome = 'failed') = (failure_category IS NOT NULL)),
    CHECK ((latest_final_season_id IS NULL) = (latest_final_gameweek_number IS NULL)),
    FOREIGN KEY (latest_final_season_id, latest_final_gameweek_number)
        REFERENCES gameweek (season_id, gameweek_number) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE run_diagnostic (
    diagnostic_id      INTEGER PRIMARY KEY,
    run_id             INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    severity           TEXT    NOT NULL CHECK (severity IN ('warning', 'error', 'failure')),
    kind               TEXT    NOT NULL CHECK (kind IN ('integrity_failure', 'incomplete_run', 'provisional_data', 'finality_failure', 'run_order', 'unexpected_structure', 'identity_conflict', 'structural_failure', 'additive_mismatch', 'changed_final_match', 'missing_availability', 'commit_failure', 'store_unavailable', 'per_90_mismatch', 'event_live_difference', 'consistency_difference')),
    player_id          INTEGER REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    fixture_id         INTEGER REFERENCES fixture (fixture_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id          TEXT    REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    statistic_code     TEXT    REFERENCES statistic (statistic_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    provider_reference TEXT,
    expected_value     REAL,
    observed_value     REAL,
    difference         REAL,
    message            TEXT    NOT NULL CHECK (length(message) > 0)
) STRICT;

CREATE TABLE gameweek (
    season_id           TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    gameweek_number     INTEGER NOT NULL CHECK (gameweek_number BETWEEN 1 AND 38),
    deadline_utc        TEXT    NOT NULL CHECK (deadline_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(deadline_utc, 1, 19)) IS substr(deadline_utc, 1, 19)),
    is_finished         INTEGER NOT NULL CHECK (is_finished IN (0, 1)),
    is_data_checked     INTEGER NOT NULL CHECK (is_data_checked IN (0, 1)),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (season_id, gameweek_number)
) STRICT;

CREATE TABLE club (
    club_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT    NOT NULL CHECK (length(name) > 0),
    short_name          TEXT    NOT NULL CHECK (length(short_name) > 0),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE club_season (
    club_id        INTEGER NOT NULL REFERENCES club (club_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id      TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    created_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (club_id, season_id)
) STRICT;

CREATE TABLE club_provider_mapping (
    provider_code      TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id          TEXT    NOT NULL,
    provider_club_id   TEXT    NOT NULL CHECK (length(provider_club_id) > 0),
    club_id            INTEGER NOT NULL,
    provider_club_code TEXT,
    created_by_run     INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (provider_code, season_id, provider_club_id),
    UNIQUE (provider_code, season_id, club_id),
    UNIQUE (provider_code, season_id, provider_club_code),
    FOREIGN KEY (club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE player (
    player_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name          TEXT    NOT NULL,
    last_name           TEXT    NOT NULL,
    display_name        TEXT    NOT NULL CHECK (length(display_name) > 0),
    birth_date          TEXT    CHECK (birth_date IS NULL OR (birth_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' AND date(birth_date) IS birth_date)),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE player_provider_mapping (
    provider_code        TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id            TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    provider_player_id   TEXT    NOT NULL CHECK (length(provider_player_id) > 0),
    player_id            INTEGER NOT NULL REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    provider_player_code TEXT,
    created_by_run       INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (provider_code, season_id, provider_player_id),
    UNIQUE (provider_code, season_id, player_id),
    UNIQUE (provider_code, season_id, provider_player_code),
    CHECK (provider_code <> 'FPL' OR provider_player_code IS NOT NULL)
) STRICT;

CREATE TABLE player_season (
    player_id           INTEGER NOT NULL REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id           TEXT    NOT NULL,
    club_id             INTEGER NOT NULL,
    position_code       TEXT    NOT NULL REFERENCES position (position_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    lifecycle_status    TEXT    NOT NULL CHECK (lifecycle_status IN ('active', 'inactive')),
    availability        TEXT    CHECK (availability IS NULL OR availability IN ('unavailable_to_league')),
    provider_status     TEXT,
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (player_id, season_id),
    CHECK (availability IS NULL OR lifecycle_status = 'inactive'),
    FOREIGN KEY (club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE lifecycle_transition (
    transition_id   INTEGER PRIMARY KEY,
    player_id       INTEGER NOT NULL,
    season_id       TEXT    NOT NULL,
    from_status     TEXT    NOT NULL CHECK (from_status IN ('active', 'inactive')),
    to_status       TEXT    NOT NULL CHECK (to_status IN ('active', 'inactive')),
    cause           TEXT    NOT NULL CHECK (cause IN ('absent_from_complete_run', 'provider_unavailable', 'returned')),
    provider_status TEXT,
    run_id          INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (from_status <> to_status),
    CHECK ((cause = 'returned' AND to_status = 'active')
        OR (cause IN ('absent_from_complete_run', 'provider_unavailable') AND to_status = 'inactive')),
    FOREIGN KEY (player_id, season_id) REFERENCES player_season (player_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE fixture (
    fixture_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    season_id           TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    gameweek_number     INTEGER,
    kickoff_utc         TEXT    CHECK (kickoff_utc IS NULL OR (kickoff_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][0-9][0-9][0-9]Z' AND strftime('%Y-%m-%dT%H:%M:%S', substr(kickoff_utc, 1, 19)) IS substr(kickoff_utc, 1, 19))),
    home_club_id        INTEGER NOT NULL,
    away_club_id        INTEGER NOT NULL,
    home_score          INTEGER CHECK (home_score IS NULL OR home_score >= 0),
    away_score          INTEGER CHECK (away_score IS NULL OR away_score >= 0),
    created_by_run      INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    last_updated_by_run INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    UNIQUE (fixture_id, season_id),
    CHECK (home_club_id <> away_club_id),
    CHECK ((home_score IS NULL) = (away_score IS NULL)),
    FOREIGN KEY (season_id, gameweek_number) REFERENCES gameweek (season_id, gameweek_number) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (home_club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (away_club_id, season_id) REFERENCES club_season (club_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE fixture_provider_mapping (
    provider_code         TEXT    NOT NULL REFERENCES provider (provider_code) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id             TEXT    NOT NULL,
    provider_fixture_id   TEXT    NOT NULL CHECK (length(provider_fixture_id) > 0),
    fixture_id            INTEGER NOT NULL,
    provider_fixture_code TEXT,
    created_by_run        INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (provider_code, season_id, provider_fixture_id),
    UNIQUE (provider_code, season_id, fixture_id),
    FOREIGN KEY (fixture_id, season_id) REFERENCES fixture (fixture_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE player_match (
    player_id                        INTEGER NOT NULL,
    fixture_id                       INTEGER NOT NULL,
    season_id                        TEXT    NOT NULL,
    venue                            TEXT    NOT NULL CHECK (venue IN ('home', 'away')),
    minutes                          INTEGER CHECK (minutes IS NULL OR minutes >= 0),
    goals_scored                     INTEGER CHECK (goals_scored IS NULL OR goals_scored >= 0),
    assists                          INTEGER CHECK (assists IS NULL OR assists >= 0),
    clean_sheets                     INTEGER CHECK (clean_sheets IS NULL OR clean_sheets >= 0),
    goals_conceded                   INTEGER CHECK (goals_conceded IS NULL OR goals_conceded >= 0),
    own_goals                        INTEGER CHECK (own_goals IS NULL OR own_goals >= 0),
    penalties_saved                  INTEGER CHECK (penalties_saved IS NULL OR penalties_saved >= 0),
    penalties_missed                 INTEGER CHECK (penalties_missed IS NULL OR penalties_missed >= 0),
    yellow_cards                     INTEGER CHECK (yellow_cards IS NULL OR yellow_cards >= 0),
    red_cards                        INTEGER CHECK (red_cards IS NULL OR red_cards >= 0),
    saves                            INTEGER CHECK (saves IS NULL OR saves >= 0),
    bonus                            INTEGER CHECK (bonus IS NULL OR bonus >= 0),
    bps                              INTEGER,
    influence                        REAL CHECK (influence IS NULL OR influence >= 0),
    creativity                       REAL CHECK (creativity IS NULL OR creativity >= 0),
    threat                           REAL CHECK (threat IS NULL OR threat >= 0),
    ict_index                        REAL CHECK (ict_index IS NULL OR ict_index >= 0),
    clearances_blocks_interceptions  INTEGER CHECK (clearances_blocks_interceptions IS NULL OR clearances_blocks_interceptions >= 0),
    recoveries                       INTEGER CHECK (recoveries IS NULL OR recoveries >= 0),
    tackles                          INTEGER CHECK (tackles IS NULL OR tackles >= 0),
    defensive_contribution           INTEGER CHECK (defensive_contribution IS NULL OR defensive_contribution >= 0),
    starts                           INTEGER CHECK (starts IS NULL OR starts IN (0, 1)),
    expected_goals                   REAL CHECK (expected_goals IS NULL OR expected_goals >= 0),
    expected_assists                 REAL CHECK (expected_assists IS NULL OR expected_assists >= 0),
    expected_goal_involvements       REAL CHECK (expected_goal_involvements IS NULL OR expected_goal_involvements >= 0),
    expected_goals_conceded          REAL CHECK (expected_goals_conceded IS NULL OR expected_goals_conceded >= 0),
    created_by_run                   INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (player_id, fixture_id),
    FOREIGN KEY (fixture_id, season_id) REFERENCES fixture (fixture_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (player_id, season_id) REFERENCES player_season (player_id, season_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) STRICT;

CREATE TABLE player_past_season (
    player_id                        INTEGER NOT NULL REFERENCES player (player_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    season_id                        TEXT    NOT NULL REFERENCES season (season_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    minutes                          INTEGER CHECK (minutes IS NULL OR minutes >= 0),
    goals_scored                     INTEGER CHECK (goals_scored IS NULL OR goals_scored >= 0),
    assists                          INTEGER CHECK (assists IS NULL OR assists >= 0),
    clean_sheets                     INTEGER CHECK (clean_sheets IS NULL OR clean_sheets >= 0),
    goals_conceded                   INTEGER CHECK (goals_conceded IS NULL OR goals_conceded >= 0),
    own_goals                        INTEGER CHECK (own_goals IS NULL OR own_goals >= 0),
    penalties_saved                  INTEGER CHECK (penalties_saved IS NULL OR penalties_saved >= 0),
    penalties_missed                 INTEGER CHECK (penalties_missed IS NULL OR penalties_missed >= 0),
    yellow_cards                     INTEGER CHECK (yellow_cards IS NULL OR yellow_cards >= 0),
    red_cards                        INTEGER CHECK (red_cards IS NULL OR red_cards >= 0),
    saves                            INTEGER CHECK (saves IS NULL OR saves >= 0),
    bonus                            INTEGER CHECK (bonus IS NULL OR bonus >= 0),
    bps                              INTEGER,
    influence                        REAL CHECK (influence IS NULL OR influence >= 0),
    creativity                       REAL CHECK (creativity IS NULL OR creativity >= 0),
    threat                           REAL CHECK (threat IS NULL OR threat >= 0),
    ict_index                        REAL CHECK (ict_index IS NULL OR ict_index >= 0),
    clearances_blocks_interceptions  INTEGER CHECK (clearances_blocks_interceptions IS NULL OR clearances_blocks_interceptions >= 0),
    recoveries                       INTEGER CHECK (recoveries IS NULL OR recoveries >= 0),
    tackles                          INTEGER CHECK (tackles IS NULL OR tackles >= 0),
    defensive_contribution           INTEGER CHECK (defensive_contribution IS NULL OR defensive_contribution >= 0),
    starts                           INTEGER CHECK (starts IS NULL OR starts >= 0),
    expected_goals                   REAL CHECK (expected_goals IS NULL OR expected_goals >= 0),
    expected_assists                 REAL CHECK (expected_assists IS NULL OR expected_assists >= 0),
    expected_goal_involvements       REAL CHECK (expected_goal_involvements IS NULL OR expected_goal_involvements >= 0),
    expected_goals_conceded          REAL CHECK (expected_goals_conceded IS NULL OR expected_goals_conceded >= 0),
    created_by_run                   INTEGER NOT NULL REFERENCES ingestion_run (run_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    PRIMARY KEY (player_id, season_id)
) STRICT;

-- Views

CREATE VIEW player_match_club AS
SELECT pm.player_id,
       pm.fixture_id,
       pm.season_id,
       pm.venue,
       CASE pm.venue WHEN 'home' THEN f.home_club_id ELSE f.away_club_id END AS club_id,
       CASE pm.venue WHEN 'home' THEN f.away_club_id ELSE f.home_club_id END AS opponent_club_id
FROM player_match AS pm
JOIN fixture AS f ON f.fixture_id = pm.fixture_id;

CREATE VIEW current_dataset AS
SELECT run_id AS dataset_version, finished_at_utc, latest_final_season_id, latest_final_gameweek_number
FROM ingestion_run
WHERE outcome = 'succeeded'
ORDER BY run_id DESC
LIMIT 1;

-- Triggers

CREATE TRIGGER player_match_requires_result
BEFORE INSERT ON player_match
WHEN (SELECT home_score FROM fixture WHERE fixture_id = NEW.fixture_id) IS NULL
BEGIN
    SELECT RAISE(ABORT, 'player_match requires a fixture with an accepted result');
END;

CREATE TRIGGER fixture_result_kept_while_matches_exist
BEFORE UPDATE OF home_score, away_score ON fixture
WHEN NEW.home_score IS NULL
 AND EXISTS (SELECT 1 FROM player_match WHERE fixture_id = NEW.fixture_id)
BEGIN
    SELECT RAISE(ABORT, 'fixture result cannot be removed while player_match rows exist');
END;

CREATE TRIGGER player_match_no_update
BEFORE UPDATE ON player_match
BEGIN
    SELECT RAISE(ABORT, 'player_match is write-once');
END;

CREATE TRIGGER player_match_no_delete
BEFORE DELETE ON player_match
BEGIN
    SELECT RAISE(ABORT, 'player_match is write-once');
END;

CREATE TRIGGER gameweek_requires_match_season
BEFORE INSERT ON gameweek
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'gameweek requires a match-granularity season');
END;

CREATE TRIGGER fixture_requires_match_season
BEFORE INSERT ON fixture
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'fixture requires a match-granularity season');
END;

CREATE TRIGGER player_season_requires_match_season
BEFORE INSERT ON player_season
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'player_season requires a match-granularity season');
END;

CREATE TRIGGER player_match_requires_match_season
BEFORE INSERT ON player_match
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'match'
BEGIN
    SELECT RAISE(ABORT, 'player_match requires a match-granularity season');
END;

CREATE TRIGGER player_past_season_requires_season_season
BEFORE INSERT ON player_past_season
WHEN (SELECT granularity FROM season WHERE season_id = NEW.season_id) IS NOT 'season'
BEGIN
    SELECT RAISE(ABORT, 'player_past_season requires a season-granularity season');
END;

CREATE TRIGGER season_granularity_fixed
BEFORE UPDATE OF granularity ON season
WHEN NEW.granularity IS NOT OLD.granularity
BEGIN
    SELECT RAISE(ABORT, 'season granularity cannot change');
END;

CREATE TRIGGER player_past_season_no_update
BEFORE UPDATE ON player_past_season
BEGIN
    SELECT RAISE(ABORT, 'player_past_season is write-once');
END;

CREATE TRIGGER player_past_season_no_delete
BEFORE DELETE ON player_past_season
BEGIN
    SELECT RAISE(ABORT, 'player_past_season is write-once');
END;

CREATE TRIGGER club_provider_mapping_no_update
BEFORE UPDATE ON club_provider_mapping
BEGIN
    SELECT RAISE(ABORT, 'club_provider_mapping is write-once');
END;

CREATE TRIGGER club_provider_mapping_no_delete
BEFORE DELETE ON club_provider_mapping
BEGIN
    SELECT RAISE(ABORT, 'club_provider_mapping is write-once');
END;

CREATE TRIGGER player_provider_mapping_no_update
BEFORE UPDATE ON player_provider_mapping
BEGIN
    SELECT RAISE(ABORT, 'player_provider_mapping is write-once');
END;

CREATE TRIGGER player_provider_mapping_no_delete
BEFORE DELETE ON player_provider_mapping
BEGIN
    SELECT RAISE(ABORT, 'player_provider_mapping is write-once');
END;

CREATE TRIGGER fixture_provider_mapping_no_update
BEFORE UPDATE ON fixture_provider_mapping
BEGIN
    SELECT RAISE(ABORT, 'fixture_provider_mapping is write-once');
END;

CREATE TRIGGER fixture_provider_mapping_no_delete
BEFORE DELETE ON fixture_provider_mapping
BEGIN
    SELECT RAISE(ABORT, 'fixture_provider_mapping is write-once');
END;

CREATE TRIGGER club_season_no_update
BEFORE UPDATE ON club_season
BEGIN
    SELECT RAISE(ABORT, 'club_season is write-once');
END;

CREATE TRIGGER club_season_no_delete
BEFORE DELETE ON club_season
BEGIN
    SELECT RAISE(ABORT, 'club_season is write-once');
END;

CREATE TRIGGER lifecycle_transition_no_update
BEFORE UPDATE ON lifecycle_transition
BEGIN
    SELECT RAISE(ABORT, 'lifecycle_transition is write-once');
END;

CREATE TRIGGER lifecycle_transition_no_delete
BEFORE DELETE ON lifecycle_transition
BEGIN
    SELECT RAISE(ABORT, 'lifecycle_transition is write-once');
END;
