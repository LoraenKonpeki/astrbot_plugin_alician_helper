# Alician Helper Plugin Design

## Goal

Build an AstrBot plugin that lets users query the Alician dictionary by command and lets the LLM query the same bundled SQLite database through safe, read-only tools.

## Scope

The plugin ships with `data/translated.db` copied from `Meartraep/Alician_dictionary`. It exposes command handlers for Alician word lookup, Chinese reverse lookup, and lyric examples. It also exposes LLM tools for high-level lookup/example workflows and a guarded SQL query tool for flexible database questions.

## Architecture

- `alician_db.py` owns SQLite access and formatting-neutral query methods.
- `alician_sql.py` validates and executes read-only SQL against a whitelist of tables.
- `main.py` is the AstrBot adapter layer: command parsing, help text, and LLM tool registration.
- `tests/` covers database query behavior and SQL safety without requiring AstrBot to import.

## Safety

The SQL tool accepts only `SELECT` or `WITH ... SELECT`, rejects multi-statement SQL and write-oriented keywords, blocks SQLite metadata tables, restricts table references to the Alician data tables, and clamps output with `LIMIT`.

## User Experience

Commands live under `/alic`:

- `/alic search <爱丽丝语>` or `/alic s <爱丽丝语>`
- `/alic cn <中文>`
- `/alic examples <词>` or `/alic e <词>`
- `/alic help`

LLM tools return concise text designed for the model to synthesize into a natural answer.

## Attribution

The bundled database comes from `https://github.com/Meartraep/Alician_dictionary` and is used under `CC-BY-NC-SA 4.0`. The plugin README and metadata mention the non-commercial share-alike restriction.
