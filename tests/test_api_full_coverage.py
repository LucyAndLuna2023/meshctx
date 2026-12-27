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
