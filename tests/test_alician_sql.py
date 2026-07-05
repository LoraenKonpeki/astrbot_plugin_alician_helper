from pathlib import Path

import pytest

from alician_sql import AlicianSqlError, execute_alician_sql, validate_and_normalize_sql


DB_PATH = Path(__file__).resolve().parents[1] / "data" / "translated.db"


def test_sql_adds_default_limit():
    sql = validate_and_normalize_sql("SELECT words, explanation FROM dictionary")
    assert sql.endswith("LIMIT 50")


def test_sql_rejects_write_statement():
    with pytest.raises(AlicianSqlError):
        validate_and_normalize_sql("DELETE FROM dictionary")


def test_sql_rejects_non_whitelisted_table():
    with pytest.raises(AlicianSqlError):
        validate_and_normalize_sql("SELECT name FROM sqlite_master")


def test_execute_sql_formats_rows():
    result = execute_alician_sql(
        DB_PATH,
        "SELECT words, explanation FROM dictionary WHERE words='Mii'",
    )
    assert "返回 1 行" in result
    assert "Mii" in result
    assert "我" in result
