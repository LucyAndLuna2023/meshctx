"""From outside a source tree, exercise the installed wheel without a server."""
import os
import tempfile
from pathlib import Path


def check():
    import src
    from fastapi.testclient import TestClient
    from src.i18n import TRANSLATIONS
    from src.main import app
    from src.memory_engine import MemoryEngine
    from src.chat_tools import build_system_prompt, _save_memory

    assert (Path(src.__file__).parent / "_assets").is_dir(), "not a wheel installation"
    assert TRANSLATIONS["zh"] and TRANSLATIONS["en"]
    app.state.memory_engine = MemoryEngine(use_llm=False, use_vector_store=False)
    client = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    for route in ("", "setup", "chat", "files", "desktop", "providers", "memory",
                  "memories", "projects", "team", "models"):
        response = client.get("/ui/" + route)
        assert response.status_code == 200, route
        if route == "memory":
            assert "/api/memory/search" in response.text
    for route in ("/static/lib/marked.min.js", "/static/logo.png", "/auth.js",
                  "/auth.css", "/getting-started", "/legal-i18n.js", "/profile.html"):
        assert client.get(route).status_code == 200, route
    assert client.post("/api/memory/add", json={"content": "Orchid Friday"}).json()["status"] == "ok"
    _save_memory("Birch Monday")
    for q in ("Orchid", "Birch"):
        rows = client.post("/api/memory/search", json={"query": q}).json()["results"]
        assert len(rows) == 1 and q in rows[0]["content"]
        assert q in build_system_prompt(current_query=q)
        original = rows[0]
        body = dict(id=original["id"], version=original["version"], action="replace", content=q+" Sunday")
        client.post("/api/memory/revise", json=body).raise_for_status()
        assert client.post("/api/memory/revise", json=body).status_code == 409
        updated, = client.post("/api/memory/search", json={"query": q}).json()["results"]
        assert updated["id"] == original["id"] and updated["revision"] == 2
        prompt = build_system_prompt(current_query=q)
        assert q+" Sunday" in prompt and original["content"] not in prompt
        client.post("/api/memory/revise", json=dict(
            id=updated["id"], version=updated["version"], action="withdraw")).raise_for_status()
        assert q+" Sunday" not in build_system_prompt(current_query=q)
    print(src.__version__, "wheel routes, resources, i18n, recall, revision and withdrawal OK")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home:
        os.environ.update(HOME=home, USERPROFILE=home, APPDATA=home, MESHCTX_AUTH_DISABLED="1")
        check()
