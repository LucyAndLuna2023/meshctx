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
    assert stats["total"] == 2 and stats["recent_7d"] == 2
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


def lookup(client, query):
    response = client.post("/api/memory/search", json={"query": query})
    assert response.status_code == 200
    return response.json()["results"]


def edit(client, row, **changes):
    return client.post("/api/memory/revise", json=dict(
        id=row["id"], version=row["version"], **changes))


@pytest.mark.parametrize("source", ["chat", "local", "legacy"])
def test_explicit_revision_and_withdrawal(local, source, tmp_path):
    from src.local_store import personal_file, read_personal
    from src.cli import _merge_persistent_entries, _write_structured_memories
    before = "Lark 例会在周一上午"
    after = "Lark 例会在周四下午"
    if source == "chat":
        chat_tools._save_memory(before)
    elif source == "local":
        local.post("/api/memory/add", json={"content": before}).raise_for_status()
    else:
        personal_file().parent.mkdir(exist_ok=True, parents=True)
        personal_file().write_text(json.dumps({"entries": [before], "other": 9}))
        assert local.post("/api/memory/stats").json()["recent_7d"] == 0
    original, = lookup(local, "Lark")
    assert original["editable"] and original["revision"] == 1
    assert edit(local, original, action="replace", content=after).status_code == 200
    revised, = lookup(local, "Lark")
    assert revised["id"] == original["id"] and revised["revision"] == 2
    assert revised["content"] == after and revised["origin"] == original["origin"]
    assert not lookup(local, "周一")
    assert edit(local, original, action="withdraw").status_code == 409
    assert edit(local, revised, action="replace", content="  ").status_code == 400
    assert edit(local, revised, action="withdraw", content=before).status_code == 400
    assert edit(local, revised).status_code == 400
    stale = [{"key": "meeting", "value": before, "importance": .7}]
    assert _merge_persistent_entries(stale) == 0
    assert _write_structured_memories(stale) == 0
    assert "撤回" in chat_tools._save_memory(before)
    assert local.post("/api/memory/add", json={"content": before}).status_code == 409
    assert chat_tools._collect_memory_entries("Lark") == [after]
    assert [node["label"] for node in local.get("/api/memory/graph").json()["nodes"]] == [after]
    assert edit(local, revised, action="withdraw").json()["status"] == "withdrawn"
    assert not lookup(local, "Lark")
    assert not local.get("/api/memory/graph").json()["nodes"]
    assert local.post("/api/memory/stats").json()["total"] == 0
    assert before not in chat_tools.build_system_prompt(current_query="Lark")
    assert after not in chat_tools.build_system_prompt(current_query="Lark")
    if source == "legacy":
        assert read_personal()["other"] == 9


def test_duplicate_copies_and_project_scope(local, tmp_path):
    from src.local_store import write_json
    folder = tmp_path / ".meshctx/data/memories"
    fact = "Lark at 9"
    chat_tools._save_memory(fact)
    for i, owner in enumerate(("", "lake", "forest")):
        write_json(folder / f"{i}.json", dict(value=fact, project_id=owner))
    write_json(folder / "dormant.json", dict(value="Lark archive", level=4))
    rows = lookup(local, "Lark")
    assert len(rows) == 3
    own, = [r for r in rows if r["editable"]]
    for item in rows:
        if item["project_id"]:
            assert edit(local, item, action="withdraw").status_code == 409
    assert edit(local, own, action="withdraw").status_code == 200
    assert {r["project_id"] for r in lookup(local, "Lark")} == {"lake", "forest"}
    assert not chat_tools._collect_memory_entries("Lark")
    assert not chat_tools._collect_memory_entries("Lark", project_id="third")
    assert chat_tools._collect_memory_entries("Lark", project_id="lake") == [fact]


def test_revision_denies_remote_and_cross_origin_requests(local, monkeypatch):
    from src.core import auth_v2
    from src.main import _chat_memory_options
    chat_tools._save_memory("Finch Monday")
    row, = lookup(local, "Finch")
    response = local.post("/api/memory/revise", headers={"Origin": "https://other.invalid"},
                          json=dict(id=row["id"], version=row["version"], action="withdraw"))
    assert response.status_code == 403
    assert _chat_memory_options(None, {"project_id": "one"}) == {"project_id": "one"}
    monkeypatch.setattr(auth_v2, "_is_loopback_client", lambda request: False)
    assert edit(local, row, action="withdraw").status_code in (401, 403)
    opts = _chat_memory_options(None, {"project_id": "one"})
    assert "Finch Monday" not in chat_tools.build_system_prompt(current_query="Finch", **opts)


def test_revision_failed_commit_and_aba(local, monkeypatch):
    from src import local_store
    old = "Finch Monday"
    chat_tools._save_memory(old)
    row, = lookup(local, "Finch")
    with monkeypatch.context() as m:
        def fail(*args):
            raise OSError("disk full")
        m.setattr(local_store, "write_json", fail)
        assert edit(local, row, action="replace", content="Finch Sunday").status_code == 503
    assert lookup(local, "Finch") == [row]
    assert edit(local, row, action="replace", content="Finch Wednesday").status_code == 200
    other, = lookup(local, "Finch")
    assert edit(local, other, action="replace", content=old).status_code == 200
    current, = lookup(local, "Finch")
    assert current["version"] != row["version"]
    assert edit(local, row, action="withdraw").status_code == 409
    assert chat_tools._collect_memory_entries("Finch") == [old]


def test_competing_revisions_only_one_succeeds(local):
    chat_tools._save_memory("Finch Tuesday")
    row, = lookup(local, "Finch")
    worker = """
import sys
from src.local_store import revise_local, RevisionConflict
try:
    revise_local(*sys.argv[1:])
except RevisionConflict:
    sys.exit(3)
"""
    jobs = [subprocess.Popen([sys.executable, "-c", worker, row["id"], row["version"], text])
            for text in ("Finch Wednesday", "Finch Thursday")]
    assert sorted(p.wait(timeout=30) for p in jobs) == [0, 3]
    result, = lookup(local, "Finch")
    assert result["revision"] == 2 and result["content"] != "Finch Tuesday"


def test_project_delete_survives_cold_start_and_respects_other_records(local, tmp_path):
    from src.memory_engine import MemoryEngine
    def fresh():
        return MemoryEngine(use_llm=False, use_vector_store=False)
    first = fresh()
    project = first.create_project("Falcon", "Project scope test")
    conv = first.start_conversation(project.id, "Falcon project")
    first.add_message(conv.id, "user", "记住 Falcon 交付日是周三")
    original, = first.get_memories(project.id)
    other = fresh()
    local_id = local.post("/api/memory/add", json={"content": "Falcon local"}).json()["id"]
    assert not other.delete_memory(local_id)
    assert not other.delete_memory("../preferences")
    assert other.delete_memory(original.id)
    assert not other.delete_memory(original.id)
    assert first.get_memories(project.id) == fresh().get_memories(project.id) == []
    assert [r["content"] for r in lookup(local, "Falcon")] == ["Falcon local"]
