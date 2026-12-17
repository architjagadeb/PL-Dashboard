-- 0002_reference_data
-- Reference rows from docs/database/RELATIONAL_SCHEMA.md section 10.
-- Statistic labels and units are those in docs/data/DATA_DICTIONARY.md (match history table).
-- statistic_availability is NOT seeded here: its content is provisional (Inferred boundaries)
-- and needs approval with its own migration (RELATIONAL_SCHEMA section 10).

INSERT INTO provider (provider_code, name) VALUES ('FPL', 'Fantasy Premier League');

INSERT INTO competition (competition_code, name) VALUES ('EPL', 'Premier League');

-- 2006/07 is the earliest season in the archived history_past [Observed];
-- 2026/27 is the first match-granularity season.
INSERT INTO season (season_id, competition_code, start_year, granularity) VALUES
    ('2006/07', 'EPL', 2006, 'season'),
    ('2007/08', 'EPL', 2007, 'season'),
    ('2008/09', 'EPL', 2008, 'season'),
    ('2009/10', 'EPL', 2009, 'season'),
    ('2010/11', 'EPL', 2010, 'season'),
    ('2011/12', 'EPL', 2011, 'season'),
    ('2012/13', 'EPL', 2012, 'season'),
    ('2013/14', 'EPL', 2013, 'season'),
    ('2014/15', 'EPL', 2014, 'season'),
    ('2015/16', 'EPL', 2015, 'season'),
    ('2016/17', 'EPL', 2016, 'season'),
    ('2017/18', 'EPL', 2017, 'season'),
    ('2018/19', 'EPL', 2018, 'season'),
    ('2019/20', 'EPL', 2019, 'season'),
    ('2020/21', 'EPL', 2020, 'season'),
    ('2021/22', 'EPL', 2021, 'season'),
    ('2022/23', 'EPL', 2022, 'season'),
    ('2023/24', 'EPL', 2023, 'season'),
    ('2024/25', 'EPL', 2024, 'season'),
    ('2025/26', 'EPL', 2025, 'season'),
    ('2026/27', 'EPL', 2026, 'match');

INSERT INTO position (position_code, label, sort_order) VALUES
    ('GKP', 'Goalkeeper', 1),
    ('DEF', 'Defender', 2),
    ('MID', 'Midfielder', 3),
    ('FWD', 'Forward', 4);

-- value_type from the column types; allows_negative only for bps;
-- is_additive for all 26 (DATA_SOURCE_ANALYSIS 14).
INSERT INTO statistic (statistic_code, label, unit, value_type, allows_negative, is_additive, sort_order) VALUES
    ('minutes', 'Minutes played', 'minutes', 'integer', 0, 1, 1),
    ('goals_scored', 'Goals scored', 'count', 'integer', 0, 1, 2),
    ('assists', 'Assists', 'count', 'integer', 0, 1, 3),
    ('clean_sheets', 'Clean sheets', 'count', 'integer', 0, 1, 4),
    ('goals_conceded', 'Goals conceded', 'count', 'integer', 0, 1, 5),
    ('own_goals', 'Own goals', 'count', 'integer', 0, 1, 6),
    ('penalties_saved', 'Penalties saved', 'count', 'integer', 0, 1, 7),
    ('penalties_missed', 'Penalties missed', 'count', 'integer', 0, 1, 8),
    ('yellow_cards', 'Yellow cards', 'count', 'integer', 0, 1, 9),
    ('red_cards', 'Red cards', 'count', 'integer', 0, 1, 10),
    ('saves', 'Saves', 'count', 'integer', 0, 1, 11),
    ('bonus', 'Bonus', 'FPL points', 'integer', 0, 1, 12),
    ('bps', 'Bonus Points System', 'FPL index', 'integer', 1, 1, 13),
    ('influence', 'Influence', 'FPL index', 'decimal', 0, 1, 14),
    ('creativity', 'Creativity', 'FPL index', 'decimal', 0, 1, 15),
    ('threat', 'Threat', 'FPL index', 'decimal', 0, 1, 16),
    ('ict_index', 'ICT Index', 'FPL index', 'decimal', 0, 1, 17),
    ('clearances_blocks_interceptions', 'Clearances, blocks and interceptions', 'count', 'integer', 0, 1, 18),
    ('recoveries', 'Recoveries', 'count', 'integer', 0, 1, 19),
    ('tackles', 'Tackles', 'count', 'integer', 0, 1, 20),
    ('defensive_contribution', 'Defensive Contribution', 'count', 'integer', 0, 1, 21),
    ('starts', 'Game(s) Started', 'count', 'integer', 0, 1, 22),
    ('expected_goals', 'Expected Goals', 'xG', 'decimal', 0, 1, 23),
    ('expected_assists', 'Expected Assists', 'xG', 'decimal', 0, 1, 24),
    ('expected_goal_involvements', 'Expected Goal Involvements', 'xG', 'decimal', 0, 1, 25),
    ('expected_goals_conceded', 'Expected Goals Conceded', 'xG', 'decimal', 0, 1, 26);
