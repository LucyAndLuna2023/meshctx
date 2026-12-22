"""Executable regression checks for session persistence and legacy test handling."""
import importlib.util
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from src.core.kernel import Event, Kernel
from src.core.metacognition import MetaCognitionPlugin
from src.core.memory_hierarchy import MemoryItem, HierarchicalMemoryStore
from src.session_search import FTS5SessionSearch


@pytest.mark.parametrize("name", [
    "test_full_suite", "test_v2_new_modules", "test_v3_healer_ws",
    "test_v16_self_heal_ext", "test_v16_playwright_browser",
])
async def test_wrapper_propagates_failures(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    wrapper = getattr(module, "_t", None) or module._test
    for error in (AssertionError, RuntimeError):
        @wrapper("negative control")
        async def broken():
            raise error("injected failure")
        with pytest.raises(error, match="injected failure"):
            await broken()


async def test_task_assessment_survives_restart_without_duplicate_subscriptions():
    kernel = Kernel()
    plugin = kernel.plugins.register(MetaCognitionPlugin())
    for i in range(2):
        await kernel.start()
        await kernel.plugins.load_all()
        await kernel.bus.publish(Event(type="task.completed", data={"task_id": str(i)}))
        assert plugin.generate_report()["evaluation_count"] == i + 1
        await kernel.stop()
        await kernel.bus.publish(Event(type="task.completed", data={"task_id": "ignored"}))
        assert plugin.generate_report()["evaluation_count"] == i + 1


def test_structured_merge_removes_stale_content():
    store = HierarchicalMemoryStore()
    store.store(MemoryItem(key="meeting", value="Lark on Monday"))
    store.store_with_merge(MemoryItem(key="meeting", value="Lark on Friday"))
    assert not store.retrieve("Monday")
    assert store.retrieve("Friday Lark")[0].content == "Lark on Friday"
    assert not store.retrieve("Friday absent")


def test_old_numeric_and_text_ids_do_not_collide(tmp_path):
    db = tmp_path / "sessions.db"
    with sqlite3.connect(db) as conn:
        conn.executescript("""
          CREATE TABLE sessions(id TEXT PRIMARY KEY, title TEXT NOT NULL, timestamp REAL NOT NULL,
              message_count INTEGER DEFAULT 0, project_id TEXT);
          CREATE VIRTUAL TABLE sessions_fts USING fts5(title,content,tokenize='unicode61');
          INSERT INTO sessions VALUES('17','origin',1,1,'old');
          INSERT INTO sessions_fts(rowid,title,content) VALUES(17,'origin','alpha');
        """)
    conn.close()
    lookup = FTS5SessionSearch(db)
    lookup.index("017", "迁移", [{"content": "准备部署新版"}], timestamp=2)
    lookup.index("s-uuid", "notes", [{"content": "other"}], timestamp=3, project_id="x")
    lookup.index("s-uuid", "", [{"content": "追加中文内容"}], append=True, timestamp=4)
    lookup.close()
    lookup = FTS5SessionSearch(db)
    assert lookup.search("alpha")[0].session_id == "17"
    assert lookup.search("部署")[0].session_id == "017"
    assert lookup.search("中文")[0].session_id == "s-uuid"
    assert lookup.search("other", after=4)[0].title == "notes"
    assert not lookup.search("other", before=3)
    assert lookup.get_recent(project_id="x")[0]["message_count"] == 2
    lookup.index("s-uuid", "revised", [{"content": "delta"}])
    assert not lookup.search("中文") and not lookup.search("other")
    lookup.delete("017")
    lookup.close()
    lookup = FTS5SessionSearch(db)
    assert not lookup.search("部署")
    assert lookup.search("alpha")[0].session_id == "17"
    assert lookup.stats()["indexed_sessions"] == 2
    lookup.close()


def test_session_reindex_failure_is_atomic(tmp_path):
    db = tmp_path / "sessions.db"
    engine = FTS5SessionSearch(db)
    engine.index("abc", "A", [{"content": "original"}])
    with sqlite3.connect(db) as conn:
        conn.execute("""CREATE TRIGGER reject_update BEFORE UPDATE ON sessions
                        BEGIN SELECT RAISE(ABORT, 'write rejected'); END""")
    conn.close()
    with pytest.raises(sqlite3.IntegrityError):
        engine.index("abc", "B", [{"content": "replacement"}])
    assert not engine.search("replacement")
    assert engine.search("original")[0].title == "A"
    engine.close()


def test_caches_eviction_and_cross_process_persistence(tmp_path):
    from src.core.performance import L1MemoryCache, L2FileCache
    l1 = L1MemoryCache(max_size=2)
    l1.set("a", 1)
    l1.set("b", 2)
    assert l1.get("a") == 1
    l1.set("c", 3)
    assert l1.get("b") is None
    l2 = L2FileCache(tmp_path)
    l2.set("nested/key", [7, 8])
    subprocess.run([sys.executable, "-c",
                    "import sys; from src.core.performance import L2FileCache; "
                    "assert L2FileCache(sys.argv[1]).get('nested/key') == [7, 8]",
                    str(tmp_path)], check=True, timeout=30)
