"""Offline checks at the boundaries between clients, storage and prompts."""
import json
import subprocess
import sys
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from src.core.memory_api import MemoryService
from src import chat_tools


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    from src.main import app
    return TestClient(app)


def test_chat_and_local_ui_round_trip(local):
    content = "雏菊项目周三交付"
    added = local.post("/api/memory/add", json={"content": content}).json()
    assert added["status"] == "ok"
    chat_tools._save_memory("白桦项目周五交付")
    for q in ("雏菊", "白桦"):
        rows = local.post("/api/memory/search", json={"query": q}).json()["results"]
        assert len(rows) == 1 and q in rows[0]["content"]
        assert rows[0]["content"] in chat_tools.build_system_prompt(current_query=q)
    stats = local.post("/api/memory/stats").json()
    assert stats["total"] == 2 and stats["recent_7d"] == 1
    html = local.get("/ui/memory").text
    assert "/api/memory/search" in html and "/api/memories/search" not in html


def test_no_personal_search_for_remote_clients(local, monkeypatch):
    from src.core import auth_v2
    chat_tools._save_memory("Birch on Friday")
    monkeypatch.setattr(auth_v2, "_is_loopback_client", lambda request: False)
    result = local.post("/api/memory/search", json={"query": "Birch"})
    assert result.status_code in (401, 403) or result.json()["results"] == []


def test_legacy_dates_dedup_and_unrelated_query(local, tmp_path):
    root = tmp_path / ".meshctx" / "data" / "memories"
    root.mkdir(parents=True, exist_ok=True)
    for n, ts in enumerate([str(datetime.now()), datetime.now().timestamp()]):
        (root / f"{n}.json").write_text(json.dumps({"value": "Hydra schedule", "created_at": ts}))
    assert chat_tools._collect_memory_entries("Hydra") == ["Hydra schedule"]
    assert "Hydra schedule" not in chat_tools._collect_memory_entries("海豚的栖息地")
    assert local.post("/api/memory/stats").json()["recent_7d"] == 1


def test_independent_processes_preserve_writes_and_deletes(tmp_path):
    key = "local:lab"
    service = MemoryService(tmp_path)
    first = service.store(key, "A")
    worker = (
        "import sys; from src.core.memory_api import MemoryService; "
        "s=MemoryService(sys.argv[1]); s.store('local:lab',sys.argv[2]); "
        "s.delete_entry('local:lab',sys.argv[3])")
    jobs = [subprocess.Popen([sys.executable, "-c", worker, str(tmp_path), name, first["id"]])
            for name in ("B", "C")]
    assert [p.wait(timeout=45) for p in jobs] == [0, 0]
    assert {entry["text"] for entry in service.list_entries(key)} == {"B", "C"}
    service.store(key, "D")
    assert {entry["text"] for entry in MemoryService(tmp_path).list_entries(key)} == {"B","C","D"}
    assert MemoryService(tmp_path).delete_namespace(key)
    assert service.list_entries(key) == []


def test_failed_write_does_not_report_success(tmp_path, monkeypatch):
    import src.local_store as storage
    service = MemoryService(tmp_path)
    service.store("local:test", "A")

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(storage.os, "replace", fail)
    with pytest.raises(OSError):
        service.store("local:test", "B")
    assert [e["text"] for e in service.list_entries("local:test")] == ["A"]
    assert not list(tmp_path.rglob("*.tmp"))


def test_damaged_snapshot_preserved(tmp_path):
    service = MemoryService(tmp_path)
    service.store("local:test", "A")
    path = service._path("local:test")
    path.write_text("{")
    with pytest.raises(ValueError):
        service.store("local:test", "B")
    assert path.read_text() == "{"


def test_cli_merge_preserves_other_records_and_invalid_json(local, tmp_path):
    from src.cli import _write_structured_memories
    root = tmp_path / ".meshctx" / "data" / "memories"
    row = local.post("/api/memory/add", json={"content": "Iris Friday"}).json()
    api_file = root / (row["id"] + ".json")
    before = api_file.read_bytes()
    (root / "unknown.json").write_text("{")
    assert _write_structured_memories([dict(key="general", value="Violet", importance=.7)]) == 1
    assert api_file.read_bytes() == before
    assert (root / "unknown.json").read_text() == "{"


@pytest.mark.parametrize("body", [{"type": []}, {"importance": "x"}, {"importance": "nan"}])
def test_invalid_metadata_rejected(local, body):
    assert local.post("/api/memory/add", json={"content": "unusable", **body}).status_code == 400
    assert local.post("/api/memory/stats").json()["total"] == 0
