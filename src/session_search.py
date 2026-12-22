"""
meshctx Session 全文搜索引擎 — SQLite FTS5
对标 Hermes session_search: 持久化索引 + BM25排序 + 片段高亮 + 时间过滤
"""
import os, re, time, sqlite3
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

try:
    from .kernel import Event, EventPriority, Plugin, PluginInfo
except ImportError:
    from src.core.kernel import Event, EventPriority, Plugin, PluginInfo

@dataclass
class SearchResult:
    session_id: str; title: str; snippet: str
    score: float; timestamp: float; match_type: str

class FTS5SessionSearch:
    """SQLite FTS5 全文搜索引擎"""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.expanduser("~/.meshctx/sessions.db")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_db()
    
    def _init_db(self):
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                timestamp REAL NOT NULL,
                message_count INTEGER DEFAULT 0,
                project_id TEXT
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS sessions_fts USING fts5(
                title, content, tokenize='unicode61'
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_ts ON sessions(timestamp);
        """)
        # FTS5 rowid is an integer. Keep it independent of the application's
        # string ID, including UUIDs and IDs with leading zeros. Migrate the
        # old numeric rows once, while holding SQLite's writer lock.
        with self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            cols = {r[1] for r in self._conn.execute("PRAGMA table_info(sessions)")}
            if "fts_rowid" not in cols:
                self._conn.execute("ALTER TABLE sessions ADD COLUMN fts_rowid INTEGER")
                self._conn.execute("""
                    UPDATE sessions SET fts_rowid = CAST(id AS INTEGER)
                    WHERE id = CAST(CAST(id AS INTEGER) AS TEXT)
                      AND CAST(id AS INTEGER) IN (SELECT rowid FROM sessions_fts)
                """)
            self._conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_sessions_fts_rowid "
                               "ON sessions(fts_rowid)")

    def index(self, session_id: str, title: str, messages: List[Dict],
              timestamp: float = None, project_id: str = None, *, append: bool = False):
        """Replace a full session, or append a message from a live event."""
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be a nonempty string")
        ts = time.time() if timestamp is None else timestamp
        content = "\n".join(f"[{m.get('role','')}] {m.get('content','')}" for m in messages)
        count = len(messages)
        with self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            old = self._conn.execute(
                "SELECT fts_rowid, title, message_count, project_id FROM sessions WHERE id=?",
                (session_id,)).fetchone()
            rowid = old[0] if old else None
            if append and old:
                title = title or old[1]
                project_id = project_id or old[3]
                previous = self._conn.execute(
                    "SELECT content FROM sessions_fts WHERE rowid=?", (rowid,)).fetchone()
                if previous:
                    content = "\n".join(filter(None, (previous[0], content)))
                    count += old[2]
            cursor = self._conn.execute(
                "INSERT OR REPLACE INTO sessions_fts(rowid,title,content) VALUES(?,?,?)",
                (rowid, title, content))
            self._conn.execute(
                """INSERT INTO sessions(id, title, timestamp, message_count, project_id, fts_rowid)
                   VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,
                   timestamp=excluded.timestamp, message_count=excluded.message_count,
                   project_id=excluded.project_id, fts_rowid=excluded.fts_rowid""",
                (session_id, title, ts, count, project_id, cursor.lastrowid))

    def search(self, query: str, limit: int = 10,
               before: float = None, after: float = None) -> List[SearchResult]:
        """Rank FTS hits first. unicode61 does not split CJK words."""
        query = query.strip()
        if not query or limit <= 0:
            return []
        filters = ""
        bounds = []
        if before is not None:
            filters += " AND s.timestamp <= ?"
            bounds.append(before)
        if after is not None:
            filters += " AND s.timestamp >= ?"
            bounds.append(after)
        sql = """
            SELECT s.id, s.title, s.timestamp,
                   snippet(sessions_fts, 1, '<b>', '</b>', '...', 32),
                   bm25(sessions_fts) AS score
            FROM sessions_fts JOIN sessions s ON s.fts_rowid = sessions_fts.rowid
            WHERE sessions_fts MATCH ?
        """ + filters + " ORDER BY score, s.timestamp DESC LIMIT ?"
        phrase = '"' + query.replace('"', '""') + '"'
        rows = self._conn.execute(sql, (phrase, *bounds, limit))
        results = [SearchResult(sid, title, text or title, round(-rank / (1 + abs(rank)), 8), ts, "fts5")
                   for sid, title, ts, text, rank in rows]
        if len(results) < limit and re.search(r"[\u3400-\u9fff]", query):
            # Supplement literal Chinese substrings, e.g. 部署 inside 部署项目.
            seen = {r.session_id for r in results}
            sql = """
                SELECT s.id, s.title, s.timestamp,
                       substr(f.content, max(1, instr(f.content, ?) - 32), 128)
                FROM sessions s JOIN sessions_fts f ON f.rowid = s.fts_rowid
                WHERE (instr(f.content, ?) OR instr(s.title, ?))
            """ + filters + " ORDER BY s.timestamp DESC LIMIT ?"
            for sid, title, ts, text in self._conn.execute(sql, (query, query, query, *bounds, limit)):
                if sid not in seen:
                    results.append(SearchResult(sid, title, text or title, 0.0, ts, "literal"))
                    if len(results) == limit:
                        break
        return results

    def get_recent(self, limit: int = 10, project_id: str = None) -> List[Dict]:
        sql = "SELECT id,title,timestamp,message_count FROM sessions"
        params = []
        if project_id:
            sql += " WHERE project_id = ?"
            params.append(project_id)
        sql += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        
        return [
            {"session_id":r[0],"title":r[1],"timestamp":r[2],"message_count":r[3]}
            for r in self._conn.execute(sql, params).fetchall()
        ]
    
    def delete(self, session_id: str):
        with self._conn:
            self._conn.execute("DELETE FROM sessions_fts WHERE rowid="
                               "(SELECT fts_rowid FROM sessions WHERE id=?)", (session_id,))
            self._conn.execute("DELETE FROM sessions WHERE id=?", (session_id,))

    def stats(self) -> Dict:
        count = self._conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        path = self._conn.execute("PRAGMA database_list").fetchone()[2]
        return {"indexed_sessions": count, "db_size": os.path.getsize(path) if path else 0}

    def close(self):
        self._conn.close()


class SessionSearchPlugin(Plugin):
    info = PluginInfo(name="session_search", version="1.1.0",
        description="SQLite FTS5全文检索 — BM25排序+时间过滤+持久化", author="meshctx")
    
    def __init__(self):
        self.engine = FTS5SessionSearch()
    
    async def on_load(self):
        bus = self.kernel.bus
        bus.subscribe("search.session", self._on_search, plugin_name="session_search")
        bus.subscribe("search.recent", self._on_recent, plugin_name="session_search")
        bus.subscribe("search.index", self._on_index, plugin_name="session_search")
        bus.subscribe("message.added", self._on_message, plugin_name="session_search")
    
    async def on_unload(self): pass
    
    async def _on_search(self, event: Event):
        d = event.data
        results = self.engine.search(d.get("query",""), d.get("limit",10), d.get("before"), d.get("after"))
        await self.kernel.bus.publish(Event(type="search.session_result", source="session_search",
            correlation_id=event.id, data={"results":[{
                "session_id":r.session_id,"title":r.title,"snippet":r.snippet,
                "score":r.score,"timestamp":r.timestamp} for r in results]}))
    
    async def _on_recent(self, event: Event):
        results = self.engine.get_recent(event.data.get("limit",10), event.data.get("project_id"))
        await self.kernel.bus.publish(Event(type="search.recent_result", source="session_search",
            correlation_id=event.id, data={"sessions":results}))
    
    async def _on_index(self, event: Event):
        d = event.data
        self.engine.index(d["session_id"], d.get("title",""), d.get("messages",[]), d.get("timestamp"), d.get("project_id"))
    
    async def _on_message(self, event: Event):
        d = event.data
        sid = d.get("conversation_id") or d.get("session_id")
        if sid:
            self.engine.index(sid, d.get("title", ""),
                              [{"role": d.get("role", "user"), "content": d.get("content", "")}],
                              time.time(), d.get("project_id"), append=True)
