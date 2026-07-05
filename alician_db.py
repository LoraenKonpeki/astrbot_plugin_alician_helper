import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "translated.db"


class AlicianDatabase:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError("Alician database not found: %s" % self.db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def search_alician(self, query: str, exact: bool = False, limit: int = 10) -> List[Dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        limit = _clamp_limit(limit)
        if exact:
            sql = """
                SELECT words, explanation, class, count, variety
                FROM dictionary
                WHERE words = ?
                ORDER BY count DESC, words
                LIMIT ?
            """
            params = (query, limit)
        else:
            sql = """
                SELECT words, explanation, class, count, variety
                FROM dictionary
                WHERE LOWER(words) LIKE LOWER(?)
                ORDER BY count DESC, words
                LIMIT ?
            """
            params = ("%%%s%%" % query, limit)
        return self._dictionary_rows(sql, params)

    def search_chinese(self, query: str, exact: bool = False, limit: int = 10) -> List[Dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        limit = _clamp_limit(limit)
        if exact:
            sql = """
                SELECT words, explanation, class, count, variety
                FROM dictionary
                WHERE explanation = ?
                ORDER BY count DESC, words
                LIMIT ?
            """
            params = (query, limit)
        else:
            sql = """
                SELECT words, explanation, class, count, variety
                FROM dictionary
                WHERE explanation LIKE ?
                ORDER BY count DESC, words
                LIMIT ?
            """
            params = ("%%%s%%" % query, limit)
        return self._dictionary_rows(sql, params)

    def search_phrase(self, query: str, exact: bool = False, limit: int = 10) -> List[Dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        limit = _clamp_limit(limit)
        if exact:
            sql = """
                SELECT PHRASE AS word, explanation, count, variety
                FROM phrase
                WHERE PHRASE = ?
                ORDER BY count DESC, PHRASE
                LIMIT ?
            """
            params = (query, limit)
        else:
            sql = """
                SELECT PHRASE AS word, explanation, count, variety
                FROM phrase
                WHERE LOWER(PHRASE) LIKE LOWER(?) OR explanation LIKE ?
                ORDER BY count DESC, PHRASE
                LIMIT ?
            """
            params = ("%%%s%%" % query, "%%%s%%" % query, limit)
        with self._connect() as conn:
            return [_phrase_row(row) for row in conn.execute(sql, params).fetchall()]

    def examples(self, word: str, limit: int = 5) -> List[Dict[str, Any]]:
        word = (word or "").strip()
        if not word:
            return []
        limit = _clamp_limit(limit, default=5, maximum=20)
        like = "%%%s%%" % word
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT title, Album AS album, lyric
                FROM songs
                WHERE lyric LIKE ?
                ORDER BY title
                LIMIT 30
                """,
                (like,),
            ).fetchall()
        examples: List[Dict[str, Any]] = []
        seen = set()
        for row in rows:
            for paragraph in _extract_matching_paragraphs(row["lyric"] or "", word):
                key = (row["title"], row["album"], paragraph)
                if key in seen:
                    continue
                seen.add(key)
                examples.append(
                    {
                        "title": row["title"] or "",
                        "album": row["album"] or "",
                        "paragraph": paragraph,
                    }
                )
                if len(examples) >= limit:
                    return examples
        return examples

    def lookup(self, query: str, exact: bool = False, limit: int = 8) -> Dict[str, List[Dict[str, Any]]]:
        query = (query or "").strip()
        if not query:
            return {"alician": [], "chinese": [], "phrase": []}
        return {
            "phrase": self.search_phrase(query, exact=exact, limit=limit),
            "alician": self.search_alician(query, exact=exact, limit=limit),
            "chinese": self.search_chinese(query, exact=exact, limit=limit),
        }

    def _dictionary_rows(self, sql: str, params: Any) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            return [_dictionary_row(row) for row in conn.execute(sql, params).fetchall()]


def _clamp_limit(value: int, default: int = 10, maximum: int = 50) -> int:
    try:
        parsed = int(value)
    except Exception:
        return default
    return max(1, min(maximum, parsed))


def _dictionary_row(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "word": row["words"] or "",
        "explanation": row["explanation"] or "",
        "word_class": row["class"] or "",
        "count": int(row["count"] or 0),
        "variety": int(row["variety"] or 0),
    }


def _phrase_row(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "word": row["word"] or "",
        "explanation": row["explanation"] or "",
        "word_class": "phrase",
        "count": int(row["count"] or 0),
        "variety": int(row["variety"] or 0),
    }


def _extract_matching_paragraphs(lyric: str, word: str) -> List[str]:
    paragraphs = re.split(r"\n\s*\n", lyric.replace("\r\n", "\n").replace("\r", "\n"))
    matched = []
    pattern = re.compile(re.escape(word), re.IGNORECASE)
    for paragraph in paragraphs:
        text = paragraph.strip()
        if not text:
            continue
        if pattern.search(text):
            matched.append(_squash_long_text(text, 700))
    return matched


def _squash_long_text(text: str, max_len: int) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "..."


def format_entry_rows(title: str, rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    lines = [title]
    for index, row in enumerate(rows, 1):
        word_class = row.get("word_class") or "未标注"
        stats = "词频 %s / 泛度 %s" % (row.get("count", 0), row.get("variety", 0))
        lines.append(
            "%d. %s [%s]：%s（%s）"
            % (index, row.get("word", ""), word_class, row.get("explanation", ""), stats)
        )
    return "\n".join(lines)


def format_examples(word: str, rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return "未找到包含 `%s` 的例句。" % word
    lines = ["`%s` 的歌词例句：" % word]
    for index, row in enumerate(rows, 1):
        lines.append(
            "%d. %s / %s\n%s"
            % (index, row.get("album", ""), row.get("title", ""), row.get("paragraph", ""))
        )
    return "\n\n".join(lines)
