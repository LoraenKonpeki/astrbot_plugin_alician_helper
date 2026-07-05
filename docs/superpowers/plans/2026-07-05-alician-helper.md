# Alician Helper Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an AstrBot plugin for Alician dictionary commands and LLM database tools.

**Architecture:** Keep database logic independent from AstrBot so tests can run locally. The AstrBot `main.py` layer delegates to small query helpers and only handles command/tool formatting.

**Tech Stack:** Python 3.12, SQLite standard library, AstrBot plugin decorators, pytest for local tests.

---

### Task 1: Database Service

**Files:**
- Create: `alician_db.py`
- Create: `tests/test_alician_db.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run tests and verify missing module failure**

Run: `pytest tests/test_alician_db.py -q`

Expected: fails with `ModuleNotFoundError: No module named 'alician_db'`.

- [ ] **Step 3: Implement `AlicianDatabase`**

Create a small synchronous SQLite wrapper with `search_alician`, `search_chinese`, `search_phrase`, and `examples`.

- [ ] **Step 4: Run tests and verify pass**

Run: `pytest tests/test_alician_db.py -q`

Expected: all tests pass.

### Task 2: Safe SQL Tool

**Files:**
- Create: `alician_sql.py`
- Create: `tests/test_alician_sql.py`

- [ ] **Step 1: Write failing tests**

```python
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
    result = execute_alician_sql(DB_PATH, "SELECT words, explanation FROM dictionary WHERE words='Mii'")
    assert "返回 1 行" in result
    assert "Mii" in result
    assert "我" in result
```

- [ ] **Step 2: Run tests and verify missing module failure**

Run: `pytest tests/test_alician_sql.py -q`

Expected: fails with `ModuleNotFoundError: No module named 'alician_sql'`.

- [ ] **Step 3: Implement SQL validation/execution**

Port the safe read-only validation pattern from the existing Chinese dictionary plugin, adjusted for SQLite and Alician tables.

- [ ] **Step 4: Run tests and verify pass**

Run: `pytest tests/test_alician_sql.py -q`

Expected: all tests pass.

### Task 3: AstrBot Adapter and Docs

**Files:**
- Create: `main.py`
- Create: `metadata.yaml`
- Create: `README.md`
- Create: `requirements.txt`

- [ ] **Step 1: Implement AstrBot command group**

Add `/alic help`, `/alic search`, `/alic cn`, and `/alic examples` handlers.

- [ ] **Step 2: Implement LLM tools**

Add `alician_lookup`, `alician_examples`, and `alician_dictionary_sql_query`.

- [ ] **Step 3: Add metadata and README**

Document commands, LLM tools, database source, and CC-BY-NC-SA 4.0 attribution.

- [ ] **Step 4: Syntax check**

Run: `python -m py_compile main.py alician_db.py alician_sql.py`

Expected: exit code 0.

### Task 4: Deploy, Verify, Commit, Push

**Files:**
- All plugin files

- [ ] **Step 1: Sync to mini**

Run: `rsync -az --delete --exclude .git ./ mini:~/astrbot/data/plugins/astrbot_plugin_alician_helper/`

- [ ] **Step 2: Remote syntax/import-light verification**

Run: `ssh mini 'cd ~/astrbot/data/plugins/astrbot_plugin_alician_helper && python3 -m py_compile alician_db.py alician_sql.py main.py && python3 -m pytest tests -q'`

- [ ] **Step 3: Commit**

Run: `git add . && git commit -m "feat: add Alician helper plugin"`

- [ ] **Step 4: Push**

Run: `git remote add origin git@github.com:LoraenKonpeki/astrbot_plugin_alician_helper.git` if missing, then `git push -u origin main`.
