"""Device isolation, retry safety, network boundary and the MeshCtx gateway."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import socket
import ssl
import uuid

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src import mobile_channel as phone
from src.core.gateway_connectors import GatewayManager


def nonce():
    return uuid.uuid4().hex


@pytest.fixture
def box(tmp_path):
    return phone.Mailbox(tmp_path)


def pair(box, name="Phone"):
    res = box.pair(phone.Pair(code=box.issue(), name=name))
    return res["device"], res["token"]


def test_ticket_lifetime_replacement_and_race(box):
    first, second = box.issue(), box.issue()
    box.cancel(first)
    with pytest.raises(HTTPException):
        box.pair(phone.Pair(code=first, name="old"))
    box.cancel(second)
    with pytest.raises(HTTPException):
        box.pair(phone.Pair(code=second, name="closed"))
    expired = box.issue()
    box.invitation = (phone.digest(expired), 0)
    with pytest.raises(HTTPException):
        box.pair(phone.Pair(code=expired, name="late"))
    current = phone.Pair(code=box.issue(), name="current")

    def attempt(_):
        try:
            return bool(box.pair(current)["device"])
        except HTTPException as exc:
            assert exc.status_code == 403
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(attempt, range(8))) == 1
    assert len(box.state()["devices"]) == 1


def test_conversations_retries_and_revocation(box):
    device, token = pair(box)
    other, other_token = pair(box, "other")
    letter = phone.Send(device=device, text="测试 ✓", nonce=nonce())
    message = box.send(letter)
    assert box.send(letter) == message
    with pytest.raises(HTTPException):
        box.send(letter.model_copy(update={"text": "not the same"}))
    post = phone.Sync(after=message, post=phone.Letter(text="offline", nonce=nonce()))
    sent = box.sync(token, post)
    assert sent["saved"] == phone.Mailbox(box.root).sync(token, post)["saved"]
    assert len(sent["messages"]) == 1
    assert not box.sync(other_token, phone.Sync())["messages"]
    with pytest.raises(HTTPException):
        box.sync(other_token, phone.Sync(after=message))
    state = box.state(device)
    assert state["devices"][0]["ack"] == message
    assert len(state["messages"]) == 2
    assert token not in json.dumps(state) and token.encode() not in box.db.read_bytes()
    box.revoke(device)
    assert not box.state(device)["messages"]
    with pytest.raises(HTTPException) as exc:
        box.sync(token, phone.Sync())
    assert exc.value.status_code == 401
    assert box.sync(other_token, phone.Sync(forget=True)) == {"revoked": True}
    assert box.state()["devices"] == []
    with box.transaction() as db:
        assert db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0


def test_action_receipts_and_pagination(box):
    device, token = pair(box)
    _, other = pair(box)
    with pytest.raises(ValidationError):
        phone.Send(device=device, nonce=nonce(), text="bad", action="execute")
    action = box.send(phone.Send(device=device, nonce=nonce(), text="123", action="dial"))
    receipt = phone.Result(nonce=nonce(), reply_to=action, outcome="declined")
    with pytest.raises(HTTPException):
        box.sync(other, phone.Sync(post=receipt))
    sync = phone.Sync(post=receipt)
    assert box.sync(token, sync)["saved"] == box.sync(token, sync)["saved"]
    assert len(box.state()["messages"]) == 2
    with pytest.raises(HTTPException):
        box.sync(token, phone.Sync(post=receipt.model_copy(update={"nonce": nonce(), "outcome": "opened"})))
    with box.transaction() as db:
        for n in range(123):
            box._append(db, device, "pc", phone.Letter(nonce=nonce(), text=str(n)))
    first = box.sync(token, phone.Sync())["messages"]
    rest = box.sync(token, phone.Sync(after=first[-1]["id"]))["messages"]
    assert len(first) == 100 and len(rest) == 25 and rest[-1]["text"] == "122"
    assert len(box.state(device)["messages"]) == 120
    with pytest.raises(HTTPException):
        box.sync(token, phone.Sync(post=phone.Result(nonce=nonce(), reply_to=rest[-1]["id"], outcome="opened")))


@pytest.mark.parametrize("host", ["0.0.0.0", "1.1.1.1", "localhost", "169.254.1.1", "224.0.0.1", "::"])
def test_reject_public_or_wildcard(host):
    with pytest.raises(ValidationError):
        phone.Bind(host=host)


def test_no_admin_api_or_browser_on_phone_socket(box):
    with TestClient(phone.phone_app(box, phone.PhoneConnector(box))) as client:
        for path in ("/api/mobile/state", "/docs", "/openapi.json", "/ui/", "/v1/pair"):
            assert client.get(path).status_code == 404
        assert client.post("/v1/pair", json={}, headers={"Origin": "null"}).status_code == 400
        assert client.post("/v1/pair", content=b"{}").status_code == 415
        assert client.post("/v1/pair", json={"code": "a" * 25000}).status_code == 400
        incomplete = client.post("/v1/pair", json={"code": box.issue()})
        assert incomplete.status_code == 422 and not incomplete.content
        assert client.post("/v1/sync", json={}).status_code == 401
        assert client.post("/v1/sync", json={"post": {"action": "dial"}}).status_code == 422


@pytest.mark.parametrize("client,host,headers,status", [
    ("127.0.0.1", "localhost", {}, 200),
    ("127.0.0.1", "localhost", {"X-MeshCtx-Mobile": "0"}, 403),
    ("127.0.0.1", "localhost", {"Origin": "https://other.example"}, 403),
    ("127.0.0.1", "localhost", {"X-Forwarded-For": "127.0.0.1"}, 403),
    ("127.0.0.1", "localhost", {"Sec-Fetch-Site": "cross-site"}, 403),
    ("127.0.0.1", "other.example", {}, 403),
    ("192.168.0.1", "localhost", {}, 403),
])
async def test_admin_guard(client, host, headers, status, tmp_path):
    app = FastAPI()
    app.include_router(phone.router)
    app.state.mobile_hub = phone.Hub(tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(client, 80)),
                                 base_url="http://" + host) as http:
        r = await http.get("/api/mobile/state", headers={"X-MeshCtx-Mobile": "1", **headers})
        assert r.status_code == status
        if status == 200:
            assert not r.json()["enabled"] and r.headers["cache-control"] == "no-store"


def test_tls_connector_and_fast_restart(tmp_path, monkeypatch):
    gateway = GatewayManager()
    monkeypatch.setattr(phone, "get_gateway", lambda: gateway)
    hub = phone.Hub(tmp_path)
    host = "127.0.0.1"
    with socket.socket() as s:
        s.bind((host, 0))
        port = s.getsockname()[1]
    addr = phone.Bind(host=host, port=port)
    try:
        hub.start(addr)
        ticket = json.loads(hub.invitation()["payload"])
        cert = ssl.get_server_certificate((host, port))
        assert hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert)).hexdigest() == ticket["pin"]
        ctx = ssl.create_default_context(cadata=cert)
        with httpx.Client(base_url=f"https://{host}:{port}", verify=ctx, trust_env=False) as client:
            data = {"name": "Android", "code": ticket["code"]}
            result = client.post("/v1/pair", json=data).json()
            assert client.post("/v1/pair", json=data).status_code == 403
            assert asyncio.run(gateway.broadcast("private")) == {"meshctx": False}
            assert asyncio.run(gateway.send_to_platform("meshctx", result["device"], "你好"))
            client.headers["Authorization"] = "Bearer " + result["token"]
            rows = client.post("/v1/sync", json={}).json()["messages"]
            assert [m["text"] for m in rows] == ["你好"]
        for _ in range(2):
            hub.stop()
            assert not asyncio.run(gateway.send_to_platform("meshctx", result["device"], "no"))
            hub.start(addr)
            assert hub.pin == ticket["pin"]
            with httpx.Client(verify=ctx, trust_env=False) as client:
                r = client.post(f"https://{host}:{port}/v1/sync", json={"after": rows[0]["id"]},
                                headers={"Authorization": "Bearer " + result["token"]})
                assert r.json()["messages"] == []
    finally:
        hub.stop()


async def test_gateway_agent_reply_targets_only_explicit_device(box, monkeypatch):
    from types import SimpleNamespace
    from src.core import gateway_connectors
    from src.gateway import GatewayPlugin
    gw = GatewayManager()
    gw.add_connector(phone.PhoneConnector(box))
    monkeypatch.setattr(gateway_connectors, "get_gateway", lambda: gw)
    a, _ = pair(box, "A")
    b, _ = pair(box, "B")
    data = dict(platform="meshctx", chat_id=b, text="指定回复")
    plugin = GatewayPlugin()
    assert await plugin._on_agent_response(SimpleNamespace(data=data))
    assert not await plugin.send("meshctx", "", "broadcast")
    assert not box.state(a)["messages"]
    assert [m["text"] for m in box.state(b)["messages"]] == ["指定回复"]
    gw.remove_connector("meshctx")
    assert not await plugin.send("meshctx", b, "disabled")
