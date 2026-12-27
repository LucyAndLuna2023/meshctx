"""Real ASGI requests. Vision fixtures don't require an API key or transmit user content."""
import base64
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import live_assist as assist

DRAFT = {"target": "note", "digest": "d"*64}
HEADERS = {"X-MeshCtx-Assist": "1", "Origin": "http://127.0.0.1"}
BASE = "/api/assist/"


@pytest.fixture
def local(monkeypatch):
    app = FastAPI()
    app.include_router(assist.router)
    monkeypatch.setattr(assist, "_sessions", {})
    return TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 40000),
                      headers=HEADERS)


def test_scope_and_allowlist(local):
    for headers in ({"Origin":"https://invalid.example"}, {"Host":"invalid.example"},
                    {"Sec-Fetch-Site":"cross-site"}, {"X-MeshCtx-Assist":""}):
        assert local.post(BASE+"plan", json=DRAFT, headers=headers).status_code == 403
    for target in ["send","click","shell","delete","transfer","password"]:
        assert local.post(BASE+"plan",json=dict(DRAFT,target=target)).status_code == 422
    assert local.post(BASE+"plan",json=dict(DRAFT,text="private")).status_code == 422
    assert local.get(BASE+"capabilities").headers["cache-control"] == "no-store"


def test_single_dispatch_and_observed_outcome(local):
    plan = local.post(BASE+"plan",json=DRAFT).json()
    token = plan["token"]
    brain = assist._sessions[token].brain
    with ThreadPoolExecutor(2) as pool:
        attempts = list(pool.map(lambda _:local.post(BASE+"confirm",
                                                     json=dict(DRAFT,token=token)),range(2)))
    assert sorted(r.status_code for r in attempts) == [200,409]
    receipt = next(r.json()["receipt"] for r in attempts if r.status_code==200)
    observed = dict(receipt=receipt, observed="matched")
    assert local.post(BASE+"result",json=observed).json()["verified"]
    assert local.post(BASE+"result",json=observed).status_code == 409
    assert brain.cerebellum.total_updates == 1 and brain.stats()["errors"] == 0
    assert not assist._sessions


@pytest.mark.parametrize("case",["stop","expired","changed","redirect"])
def test_stale_never_dispatches(local,case):
    token = local.post(BASE+"plan",json=DRAFT).json()["token"]
    request = dict(DRAFT,token=token)
    if case=="stop":
        assert local.post(BASE+"stop",json=dict(token=token)).json()["stopped"]
    if case=="expired":
        assist._sessions[token].expires = 0
    if case=="changed":
        request["digest"] = "b"*64
    if case=="redirect":
        request["target"] = "chat"
    assert local.post(BASE+"confirm",json=request).status_code == 409
    assert local.post(BASE+"confirm",json=dict(DRAFT,token=token)).status_code == 409


def test_explicit_multimodal_request_no_tools(local,monkeypatch):
    import src.model_registry as registry
    class Fake:
        reply = {"content":json.dumps(dict(text="<b>plain text</b>",point=[0.1,0.3]))}
        def get(self,name):
            assert name=="fixture"
            return self
        def list_all(self):
            return [dict(id="fixture",ready=True)]
        def chat(self,messages,**kw):
            assert "tools" not in kw and len(messages)==2
            assert messages[1]["content"][1]["type"]=="image_url"
            return self.reply
    fake = Fake()
    monkeypatch.setattr(registry, "get_registry", lambda:fake)
    body = dict(prompt="mark the heading",lang="en",model="fixture",
                jpeg=base64.b64encode(b"\xff\xd8\xff\x00\xff\xd9").decode())
    assert local.get(BASE+"capabilities").json()["models"] == ["fixture"]
    assert local.post(BASE+"suggest",json=body).json()["point"] == [.1,.3]
    for unsafe in (dict(tool_calls=[{"name":"click"}]),dict(content='{"text":"x","point":[2,1]}'),
                   dict(content='{"text":"x","command":"open"}')):
        fake.reply=unsafe
        assert local.post(BASE+"suggest",json=body).status_code == 502
    for field,value in (("jpeg","not a jpeg"),("model","unknown"),("lang","xx")):
        assert local.post(BASE+"suggest",json={**body,field:value}).status_code == 400


def test_speech_grant_requires_config_and_same_origin(local,monkeypatch):
    from starlette.websockets import WebSocketDisconnect
    local.app.include_router(assist.speech_router)
    monkeypatch.setattr(assist, "_offline_languages",lambda:[])
    assert local.post(BASE+"voice",json={"lang":"zh"}).status_code == 503
    monkeypatch.setattr(assist, "_offline_languages",lambda:["zh"])
    assert local.post(BASE+"voice",json={"lang":"zh"}).status_code == 200
    with pytest.raises(WebSocketDisconnect):
        with local.websocket_connect("ws://127.0.0.1/api/assist/voice/stream",
                                     headers={"origin":"https://example.invalid"}):
            pytest.fail("foreign origin accepted")
    with local.websocket_connect("ws://127.0.0.1/api/assist/voice/stream") as socket:
        socket.send_text("no grant")
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()
