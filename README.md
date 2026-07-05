# astrbot_plugin_alician_helper

AstrBot 爱丽丝语词典助手。数据库来自 [Meartraep/Alician_dictionary](https://github.com/Meartraep/Alician_dictionary)，随插件内置 `data/translated.db`。

## 功能

- `/alic s <爱丽丝语>`：查询爱丽丝语词或词组。
- `/alic cn <中文>`：通过中文释义反查爱丽丝语词。
- `/alic e <词>`：查询歌词上下文例句。
- LLM tool `alician_lookup`：让 LLM 查询词典与中文反查。
- LLM tool `alician_examples`：让 LLM 查询歌词例句。
- LLM tool `alician_dictionary_sql_query`：让 LLM 编写只读 SQL 查询数据库，并结合结果回答。

## 示例

```text
/alic s Mii
/alic cn 我
/alic e Mii
```

## SQL Tool 安全边界

`alician_dictionary_sql_query` 只允许 `SELECT` 或 `WITH ... SELECT`，禁止多语句和写操作，只允许访问以下表：

- `dictionary(id, words, explanation, count, variety, class, time)`
- `phrase(id, PHRASE, explanation, count, variety)`
- `songs(id, title, lyric, Album)`
- `raw(songs_raw, lyric_raw, album_raw, id, time)`
- `All_words(words)`

未显式 `LIMIT` 时会自动添加 `LIMIT 50`，最大返回限制为 `LIMIT 200`。

## 数据来源与协议

本插件内置数据库来自 `Meartraep/Alician_dictionary`，上游项目自 2025-05-10 起按 `CC-BY-NC-SA 4.0` 开源。请在非商业、署名、相同方式共享条件下使用与传播。

Alice Schach and the Magic Orchestra 相关内容归其原权利方所有。
