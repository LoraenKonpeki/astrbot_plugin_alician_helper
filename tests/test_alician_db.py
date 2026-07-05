from pathlib import Path

from alician_db import AlicianDatabase


DB_PATH = Path(__file__).resolve().parents[1] / "data" / "translated.db"


def test_search_alician_word_returns_stats():
    db = AlicianDatabase(DB_PATH)
    rows = db.search_alician("Mii", exact=True)
    assert rows[0]["word"] == "Mii"
    assert "我" in rows[0]["explanation"]
    assert rows[0]["count"] > 0


def test_reverse_search_chinese_returns_words():
    db = AlicianDatabase(DB_PATH)
    rows = db.search_chinese("我")
    assert any(row["word"] == "Mii" for row in rows)


def test_examples_include_song_metadata():
    db = AlicianDatabase(DB_PATH)
    examples = db.examples("Mii", limit=3)
    assert examples
    assert {"title", "album", "paragraph"} <= set(examples[0])
