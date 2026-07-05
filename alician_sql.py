import re
import sqlite3
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple


DEFAULT_LIMIT = 50
MAX_LIMIT = 200
MAX_SQL_LENGTH = 4000
QUERY_TIMEOUT_SECONDS = 10

ALLOWED_TABLES = {
    "dictionary",
    "phrase",
    "songs",
    "raw",
    "all_words",
}

SCHEMA_HINT = """
可查询的 Alician SQLite 表：
- dictionary(id, words, explanation, count, variety, class, time)
- phrase(id, PHRASE, explanation, count, variety)
- songs(id, title, lyric, Album)
- raw(songs_raw, lyric_raw, album_raw, id, time)
- All_words(words)

常用 SQL：
- 查爱丽丝词：SELECT words, explanation, class, count, variety FROM dictionary WHERE words='Mii' LIMIT 5
- 中文反查：SELECT words, explanation, class FROM dictionary WHERE explanation LIKE '%我%' LIMIT 20
- 查词组：SELECT PHRASE, explanation FROM phrase WHERE PHRASE LIKE '%Poul%' LIMIT 20
- 查歌词上下文：SELECT title, Album, lyric FROM songs WHERE lyric LIKE '%Mii%' LIMIT 5
- 高频词：SELECT words, explanation, count, variety FROM dictionary ORDER BY count DESC LIMIT 20
""".strip()


class AlicianSqlError(ValueError):
    pass


def validate_and_normalize_sql(sql: str) -> str:
    if not sql or not sql.strip():
        raise AlicianSqlError("SQL 不能为空。")
    if len(sql) > MAX_SQL_LENGTH:
        raise AlicianSqlError("SQL 过长，最多 %d 字符。" % MAX_SQL_LENGTH)

    cleaned = _strip_sql_comments(sql).rstrip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].rstrip()
    if _contains_semicolon_outside_string(cleaned):
        raise AlicianSqlError("不允许多语句 SQL。")

    lowered = cleaned.lower().lstrip()
    if not (lowered.startswith("select") or lowered.startswith("with")):
        raise AlicianSqlError("只允许 SELECT 或 WITH ... SELECT 查询。")

    forbidden = (
        "insert",
        "update",
        "delete",
        "drop",
        "alter",
        "create",
        "truncate",
        "replace",
        "attach",
        "detach",
        "vacuum",
        "pragma",
        "reindex",
        "analyze",
    )
    for word in forbidden:
        if re.search(r"\b%s\b" % re.escape(word), lowered):
            raise AlicianSqlError("不允许包含 `%s`。" % word)

    referenced_tables = _referenced_tables(cleaned)
    cte_names = _cte_names(cleaned)
    real_tables = [table for table in referenced_tables if table not in cte_names]
    if not real_tables:
        raise AlicianSqlError("SQL 必须查询 Alician 数据表。")
    invalid = sorted(table for table in real_tables if table not in ALLOWED_TABLES)
    if invalid:
        raise AlicianSqlError("不允许访问表：%s。" % ", ".join(invalid))

    limit = _find_limit(cleaned)
    if limit is None:
        cleaned = "%s LIMIT %d" % (cleaned, DEFAULT_LIMIT)
    elif limit > MAX_LIMIT:
        matches = list(re.finditer(r"\blimit\s+\d+\b", cleaned, flags=re.IGNORECASE))
        last = matches[-1]
        cleaned = cleaned[: last.start()] + "LIMIT %d" % MAX_LIMIT + cleaned[last.end() :]
    return cleaned


def execute_alician_sql(db_path: Path, sql: str) -> str:
    normalized = validate_and_normalize_sql(sql)
    conn = sqlite3.connect(str(db_path))
    try:
        cursor = conn.execute(normalized)
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
    finally:
        conn.close()
    return format_rows(rows, columns, normalized)


def format_rows(rows: Sequence[Tuple[Any, ...]], columns: Sequence[str], sql: str) -> str:
    if not rows:
        return "SQL 已执行，但没有查到结果。\n\n```sql\n%s\n```" % sql

    lines = ["SQL 已执行，返回 %d 行。" % len(rows), "", "```sql\n%s\n```" % sql, "", "结果："]
    for index, row in enumerate(rows, 1):
        parts = []
        for col, value in zip(columns, row):
            text = _shorten(value)
            if text:
                parts.append("%s: %s" % (col, text))
        lines.append("%d. %s" % (index, " | ".join(parts)))
    return "\n".join(lines)


def _strip_sql_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    sql = re.sub(r"--[^\n\r]*", " ", sql)
    sql = re.sub(r"#[^\n\r]*", " ", sql)
    return sql.strip()


def _contains_semicolon_outside_string(sql: str) -> bool:
    quote: Optional[str] = None
    escaped = False
    for ch in sql:
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            continue
        if ch == ";":
            return True
    return False


def _find_limit(sql: str) -> Optional[int]:
    matches = list(re.finditer(r"\blimit\s+(\d+)\b", sql, flags=re.IGNORECASE))
    if not matches:
        return None
    return int(matches[-1].group(1))


def _referenced_tables(sql: str) -> List[str]:
    tables = []
    for match in re.finditer(
        r"\b(?:from|join)\s+([`\"']?)([A-Za-z_][A-Za-z0-9_\.]*)\1",
        sql,
        flags=re.IGNORECASE,
    ):
        name = match.group(2).split(".")[-1].lower()
        tables.append(name)
    return tables


def _cte_names(sql: str) -> List[str]:
    if not sql.lstrip().lower().startswith("with"):
        return []
    return [match.group(1).lower() for match in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s+AS\s*\(", sql, flags=re.IGNORECASE)]


def _shorten(value: Any, max_len: int = 360) -> str:
    if value is None:
        return ""
    text = str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if len(text) > max_len:
        return text[: max_len - 1].rstrip() + "..."
    return text
