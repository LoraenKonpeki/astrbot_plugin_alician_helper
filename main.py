import asyncio
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

try:
    from .alician_db import AlicianDatabase, format_entry_rows, format_examples
    from .alician_sql import AlicianSqlError, SCHEMA_HINT, execute_alician_sql
except ImportError:
    from alician_db import AlicianDatabase, format_entry_rows, format_examples
    from alician_sql import AlicianSqlError, SCHEMA_HINT, execute_alician_sql


PLUGIN_DIR = Path(__file__).resolve().parent
DB_PATH = PLUGIN_DIR / "data" / "translated.db"


@register("AlicianHelper", "Loraen_Konpeki", "爱丽丝语词典助手", "0.1.0")
class AlicianHelperPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        self.db = AlicianDatabase(DB_PATH)

    @filter.command_group("alic", alias={"alician"})
    def alic(self, event: AstrMessageEvent):
        """爱丽丝语词典命令组。"""
        pass

    @alic.command("help", alias={"h"})
    async def help(self, event: AstrMessageEvent):
        yield event.plain_result(_help_text())

    @alic.command("search", alias={"s"})
    async def search(self, event: AstrMessageEvent, query: str = ""):
        """查询爱丽丝语词或词组。"""
        query = (query or "").strip()
        if not query:
            yield event.plain_result("请输入要查询的爱丽丝语词，例如：/alic s Mii")
            return
        result = await asyncio.to_thread(self._search_text, query)
        yield event.plain_result(result)

    @alic.command("cn", alias={"c"})
    async def chinese(self, event: AstrMessageEvent, query: str = ""):
        """通过中文释义反查爱丽丝语词。"""
        query = (query or "").strip()
        if not query:
            yield event.plain_result("请输入中文关键词，例如：/alic cn 我")
            return
        rows = await asyncio.to_thread(self.db.search_chinese, query, False, 12)
        text = format_entry_rows("中文 -> 爱丽丝语：", rows)
        yield event.plain_result(text or "未找到中文释义包含 `%s` 的词。" % query)

    @alic.command("examples", alias={"e"})
    async def examples(self, event: AstrMessageEvent, word: str = ""):
        """查询歌词例句。"""
        word = (word or "").strip()
        if not word:
            yield event.plain_result("请输入要查例句的词，例如：/alic e Mii")
            return
        rows = await asyncio.to_thread(self.db.examples, word, 5)
        yield event.plain_result(format_examples(word, rows))

    @filter.llm_tool(name="alician_lookup")
    async def alician_lookup_llm(self, event, query: str, exact: bool = False, limit: int = 8):
        """查询爱丽丝语词典。可用于爱丽丝语到中文、中文反查、词组查询。

        Args:
            query(string): 用户要查询的爱丽丝语词、爱丽丝语词组或中文释义关键词。
            exact(boolean): 是否精确匹配。默认 false。
            limit(number): 每类结果最多返回几条，默认 8，最大 20。
        """
        query = (query or "").strip()
        if not query:
            return "请输入要查询的内容。"
        return await asyncio.to_thread(self._lookup_text, query, bool(exact), limit)

    @filter.llm_tool(name="alician_examples")
    async def alician_examples_llm(self, event, word: str, limit: int = 5):
        """查询某个爱丽丝语词在歌词中的上下文例句。

        Args:
            word(string): 要查询上下文例句的爱丽丝语词，例如 Mii。
            limit(number): 返回例句数量，默认 5，最大 20。
        """
        word = (word or "").strip()
        if not word:
            return "请输入要查询例句的词。"
        rows = await asyncio.to_thread(self.db.examples, word, limit)
        return format_examples(word, rows)

    @filter.llm_tool(name="alician_dictionary_sql_query")
    async def alician_dictionary_sql_query_llm(self, event, sql: str, reason: str = ""):
        """查询 Alician 爱丽丝语 SQLite 数据库。LLM 需要根据用户问题自行编写只读 SQL，并结合结果回答用户。

        安全限制：只允许 SELECT 或 WITH ... SELECT；禁止多语句和任何写操作；只能访问 Alician 白名单表；返回行数会被限制。

        可用 schema:
        dictionary(id, words, explanation, count, variety, class, time)
        phrase(id, PHRASE, explanation, count, variety)
        songs(id, title, lyric, Album)
        raw(songs_raw, lyric_raw, album_raw, id, time)
        All_words(words)

        常用 SQL：
        1. 查爱丽丝词：SELECT words, explanation, class, count, variety FROM dictionary WHERE words='Mii' LIMIT 5
        2. 中文反查：SELECT words, explanation, class FROM dictionary WHERE explanation LIKE '%我%' LIMIT 20
        3. 查词组：SELECT PHRASE, explanation FROM phrase WHERE PHRASE LIKE '%Poul%' LIMIT 20
        4. 查歌词：SELECT title, Album, lyric FROM songs WHERE lyric LIKE '%Mii%' LIMIT 5
        5. 查高频词：SELECT words, explanation, count, variety FROM dictionary ORDER BY count DESC LIMIT 20

        Args:
            sql(string): 要执行的只读 SQL。尽量显式 LIMIT，并只选择回答问题必要的字段。
            reason(string): 可选，说明为什么这样查询；仅用于日志。
        """
        if reason:
            logger.info("alician_dictionary_sql_query reason: %s" % reason)
        try:
            return await asyncio.to_thread(execute_alician_sql, DB_PATH, sql)
        except AlicianSqlError as exc:
            return "SQL 被拒绝：%s\n\n可用 schema:\n%s" % (exc, SCHEMA_HINT)
        except Exception as exc:
            logger.exception("Alician SQL 查询失败")
            return "Alician 数据库查询失败：%s" % exc

    def _search_text(self, query: str) -> str:
        phrase_rows = self.db.search_phrase(query, exact=False, limit=8)
        word_rows = self.db.search_alician(query, exact=False, limit=12)
        sections = [
            format_entry_rows("爱丽丝语词组 -> 中文：", phrase_rows),
            format_entry_rows("爱丽丝语 -> 中文：", word_rows),
        ]
        text = "\n\n".join(section for section in sections if section)
        return text or "未找到爱丽丝语词或词组：`%s`。" % query

    def _lookup_text(self, query: str, exact: bool, limit: int) -> str:
        limit = max(1, min(20, int(limit or 8)))
        result = self.db.lookup(query, exact=exact, limit=limit)
        sections = [
            format_entry_rows("爱丽丝语词组 -> 中文：", result["phrase"]),
            format_entry_rows("爱丽丝语 -> 中文：", result["alician"]),
            format_entry_rows("中文 -> 爱丽丝语：", result["chinese"]),
        ]
        text = "\n\n".join(section for section in sections if section)
        return text or "未找到和 `%s` 相关的爱丽丝语词典结果。" % query


def _help_text() -> str:
    return """Alician Helper / 爱丽丝语词典助手

指令：
/alic s <爱丽丝语> - 查询爱丽丝语词或词组
/alic cn <中文> - 用中文释义反查爱丽丝语
/alic e <词> - 查询歌词例句
/alic h - 显示帮助

示例：
/alic s Mii
/alic cn 我
/alic e Mii
"""
