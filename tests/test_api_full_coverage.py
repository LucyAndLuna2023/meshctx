"""Check the real route table without invoking destructive handlers on a live instance."""
import re
from collections import Counter

import pytest
from starlette.routing import Match


def resolve(routes, scope):
    for route in routes:
        match, child = route.matches(scope)
        if match == Match.FULL:
            if hasattr(route, "original_router"):
                return resolve(route.original_router.routes, scope)
            return child.get("route", route), child.get("path_params", {})
    raise AssertionError(f"No handler for {scope}")


def test_every_http_operation_resolves_to_declared_handler():
    from src.main import app
    counts = Counter()
    for path, methods in app.openapi()["paths"].items():
        for verb, operation in methods.items():
            sample = re.sub(r"{[^}]+}", "42", path)
            route, args = resolve(app.routes, dict(type="http", path=sample,
                                                  root_path="", method=verb.upper()))
            assert path == route.path_format, (path, verb, route.path_format)
            assert operation["operationId"] == (route.operation_id or route.unique_id)
            assert set(args) == {p["name"] for p in operation.get("parameters", [])
                                 if p["in"] == "path"}
            assert all(str(value) == "42" for value in args.values())
            assert callable(route.endpoint) and operation["responses"]
            counts[verb] += 1
    assert all(counts[m] for m in ("get", "post", "delete", "put", "patch"))
    print("HTTP routing contracts", sum(counts.values()), dict(counts))


@pytest.mark.parametrize("path", [
    "/health", "/api/health", "/api/version", "/api/models", "/api/providers",
    "/api/memory/stats", "/api/memory/graph", "/api/evolution/summary",
    "/api/conversations", "/api/tasks/cards", "/api/tasks/quota",
    "/api/chat/status", "/api/routines", "/ui/manifest.json",
])
def test_read_handlers(path, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src.main import app
    monkeypatch.setenv("MESHCTX_HOME",str(tmp_path))
    method = "POST" if path == "/api/memory/stats" else "GET"
    response = TestClient(app).request(method, path)
    assert response.status_code == 200, path
    assert isinstance(response.json(), (list,dict))


@pytest.mark.parametrize("name", ["install.sh", "install.bat"])
def test_installer_in_wheel_layout(name, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src import main
    docs = tmp_path / "_assets" / "docs"
    docs.mkdir(parents=True)
    (docs / name).write_bytes(b"fixture bytes")
    monkeypatch.setattr(main, "ASSET_ROOT", docs.parent)
    monkeypatch.setattr(main, "_docs_dir", docs)
    response = TestClient(main.app).get("/" + name)
    assert response.status_code == 200
    assert response.content == b"fixture bytes"


def test_nonempty_backup_roundtrip_and_atomic_failure(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    from src import main
    from src.core.hotreload import MemoryBackup
    from src.models import Project

    when = datetime.now(timezone.utc)
    project = Project(id="a", name="中文", created_at=when, updated_at=when, status="active")
    engine = SimpleNamespace(projects={"a": project}, memories={}, conversations={})
    store = MemoryBackup(str(tmp_path))
    monkeypatch.setattr(main, "get_memory_engine", lambda: engine)
    monkeypatch.setattr(main, "_memory_backup", store)
    client = TestClient(main.app)
    result = client.post("/v1/backup?label=trial")
    assert result.status_code == 200 and result.json()["path"]
    assert Project(**store.restore("trial")["projects"]["a"]) == project
    assert store.backup({"bad": object()}, "trial") is None
    assert Project(**store.restore("trial")["projects"]["a"]) == project
    assert store.restore("missing") is None
    assert store.backup({}, "not/a/name") is None
    result = client.post("/v1/restore?name=trial")
    assert set(result.json()["keys"]) == {"projects", "conversations", "memories"}
    monkeypatch.setattr(store, "backup", lambda *args: None)
    assert client.post("/v1/backup").status_code == 500
    (tmp_path / "bad.json").write_bytes(b"{")
    assert client.post("/v1/restore?name=bad").status_code == 422


@pytest.mark.parametrize("method,path", [
    ("post", "/api/browser/action"), ("post", "/api/browser/confirm"),
    ("put", "/api/permissions"), ("post", "/api/model/switch"),
])
def test_missing_json_is_client_error(method, path):
    from fastapi.testclient import TestClient
    from src.main import app
    client = TestClient(app)
    assert client.request(method, path).status_code == 422
    assert client.request(method, path, json=[]).status_code == 422
    if path.endswith("/confirm"):
        assert client.post(path, json={"action_id": "abc", "approved": "false"}).status_code == 400


def test_windows_queries_report_unavailable(monkeypatch):
    import shutil
    from fastapi.testclient import TestClient
    from src.main import app
    monkeypatch.setattr(shutil, "which", lambda *a: None)
    client = TestClient(app)
    assert client.get("/api/win/status").json()["available"] is False
    for name in ("services", "processes", "system", "browsers", "network", "software"):
        assert client.get("/api/win/" + name).status_code == 503


def test_windows_sync_reader_contract(monkeypatch):
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    from src import main
    reader = SimpleNamespace(get_services=lambda: [{"Name": "abc"}, {"Name": "xyz"}],
                             get_processes=lambda n: {"Id": n},
                             get_system_info=lambda: {"OsName": "test"})
    monkeypatch.setattr(main, "_windows_backend", lambda method: reader)
    client = TestClient(main.app)
    assert client.get("/api/win/services?filter=BC").json()["services"] == [{"Name": "abc"}]
    assert client.get("/api/win/processes").json()["processes"] == [{"Id": 30}]
    assert client.get("/api/win/system").json()["OsName"] == "test"


@pytest.mark.parametrize("name,label", [
    ("projects", "项目不存在"), ("conversations", "会话不存在")
])
def test_missing_item_pages_are_translated(name, label, monkeypatch):
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    from src import main, web_ui
    from src.i18n import LANGUAGE_CODES, t
    store = SimpleNamespace(get_project=lambda _: None, get_conversation=lambda _: None)
    monkeypatch.setattr(web_ui, "_engine", lambda _: store)
    # Use a fresh TestClient IP so these intentional 404s don't affect other tests.
    client = TestClient(main.app, client=("missing-" + name, 10000))
    for lang in LANGUAGE_CODES:
        client.cookies.set("meshctx_lang", lang)
        response = client.get("/ui/" + name + "/missing")
        assert response.status_code == 404
        assert t(label, lang) in response.text and "{{" not in response.text


def test_agent_lifecycle_matches_installed_plugin(monkeypatch):
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    from src import main
    from src.core.agent_loop import AgentLoopPlugin

    plugin = AgentLoopPlugin()
    kernel = SimpleNamespace(_started=False, plugins={"agent_loop": plugin})
    monkeypatch.setattr(main, "get_kernel", lambda: kernel)
    client = TestClient(main.app)
    assert client.post("/agent/start").status_code == 503
    kernel._started = True
    for operation in ("start", "start", "stop", "stop"):
        response = client.post("/agent/" + operation)
        assert response.status_code == 200
        assert plugin.stats()["running"] == (operation == "start")
        assert client.get("/agent/status").json()["stats"]["running"] == (operation == "start")
    assert plugin.step()["phase"] == "stopped"


def test_websocket_stats_matches_installed_plugin(monkeypatch):
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    from src import main
    from src.core.websocket_plugin import WebSocketPlugin
    plugin = WebSocketPlugin()
    kernel = SimpleNamespace(_started=True, plugins={"websocket": plugin})
    monkeypatch.setattr(main, "get_kernel", lambda: kernel)
    client = TestClient(main.app)
    assert client.get("/ws/stats").json() == plugin.stats()
    plugin.clients.add(object())
    assert client.get("/ws/stats").json()["clients"] == 1
