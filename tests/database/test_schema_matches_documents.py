"""The migration is the schema in RELATIONAL_SCHEMA.md, and adds no indexes (INDEXING_STRATEGY IX-2)."""

import re

from backend.database.migrate import MIGRATIONS_DIR

from .conftest import DOCS

WRITE_ONCE = [
    "player_match", "player_past_season", "player_provider_mapping", "club_provider_mapping",
    "fixture_provider_mapping", "club_season", "lifecycle_transition",
]


def statements(text):
    return [s.strip().rstrip(";") for s in re.split(r";\s*\n(?=CREATE|\Z)", text) if s.strip().startswith("CREATE")]


def migration_statements():
    sql = re.sub(r"^--[^\n]*\n", "", (MIGRATIONS_DIR / "0001_initial_schema.sql").read_text(), flags=re.M)
    return statements(sql)


def test_every_documented_statement_is_in_the_migration_verbatim():
    doc = (DOCS / "RELATIONAL_SCHEMA.md").read_text()
    documented = statements("\n".join(re.findall(r"```sql\n(.*?)```", doc, re.S)))
    assert len(documented) == 33
    migration = migration_statements()
    missing = [s.splitlines()[0] for s in documented if s not in migration]
    assert missing == []


def test_only_write_once_triggers_are_added():
    doc = (DOCS / "RELATIONAL_SCHEMA.md").read_text()
    documented = statements("\n".join(re.findall(r"```sql\n(.*?)```", doc, re.S)))
    extra = [s for s in migration_statements() if s not in documented]
    names = sorted(re.match(r"CREATE TRIGGER (\w+)", s).group(1) for s in extra)
    expected = sorted(n for t in WRITE_ONCE for n in (f"{t}_no_update", f"{t}_no_delete"))
    shown = ["player_match_no_update", "player_match_no_delete"]  # printed as the example in section 7.2
    assert names == sorted(set(expected) - set(shown))


def test_no_explicit_indexes(conn):
    explicit = conn.execute("SELECT name FROM sqlite_schema WHERE type = 'index' AND sql IS NOT NULL").fetchall()
    assert explicit == []
    assert conn.execute("SELECT count(*) FROM sqlite_schema WHERE type = 'index'").fetchone()[0] == 23


def test_object_counts(conn):
    counts = dict(conn.execute("SELECT type, count(*) FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' GROUP BY type"))
    assert counts == {"table": 21, "view": 2, "trigger": 22}


def test_every_table_is_strict(conn):
    rows = conn.execute("SELECT name, strict FROM pragma_table_list WHERE schema = 'main' AND type = 'table' AND name NOT LIKE 'sqlite_%'")
    assert all(strict == 1 for _, strict in rows)
