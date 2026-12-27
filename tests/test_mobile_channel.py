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
            response = client.post("/v1/sync", json={})
            assert response.headers["connection"].lower() == "close"
            rows = response.json()["messages"]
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


def test_background_wakes_on_send_revoke_and_shutdown(box):
    import time
    device, token = pair(box)
    other, _ = pair(box, "Second")

    def wait_ready():
        for _ in range(200):
            with box.lock:
                if phone.digest(token) in box.waiters:
                    return
            time.sleep(.01)
        pytest.fail("no long poll")

    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(box.sync, token, phone.Sync(wait=10))
        wait_ready()
        box.send(phone.Send(device=other, text="separate", nonce=nonce()))
        assert not pending.done()
        item = box.send(phone.Send(device=device, text="wake", nonce=nonce()))
        assert [m["id"] for m in pending.result(3)["messages"]] == [item]
        poll = phone.Sync(after=item, wait=10)
        pending = pool.submit(box.sync, token, poll)
        wait_ready()
        box.revoke(device)
        with pytest.raises(HTTPException) as exc:
            pending.result(3)
        assert exc.value.status_code == 401
        device, token = pair(box)
        pending = pool.submit(box.sync, token, phone.Sync(wait=10))
        wait_ready()
        box.shutdown()
        assert not pending.result(3)["messages"]
        assert not box.waiters


def _photo(color="white"):
    import io
    import base64
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (160, 90), color).save(out, format="JPEG", exif=b"private-marker")
    return base64.b64encode(out.getvalue()).decode()


def test_question_and_photo_isolation_retention_and_retry(box, monkeypatch):
    import base64
    monkeypatch.setattr(phone, "IMAGE_HISTORY", 1)
    device, token = pair(box)
    other, token2 = pair(box, "Another")
    task = phone.Question(nonce=nonce(), text="Read", jpeg=_photo(), ask=True)
    data = phone.Sync(post=task)
    saved = box.sync(token, data)
    mid = saved["saved"]
    assert box.sync(token, data)["saved"] == mid
    assert saved["messages"][0]["action"] == "picture"
    assert task.jpeg not in json.dumps(saved) and task.jpeg not in json.dumps(box.state(device))
    look = phone.Inspect(device=device, message_id=mid, operation="preview")
    assert b"private-marker" not in base64.b64decode(box.inspect(look)["jpeg"])
    with pytest.raises(HTTPException):
        box.inspect(look.model_copy(update={"device": other}))
    assert box.sync(token2, phone.Sync())["messages"] == []
    with pytest.raises(HTTPException) as exc:
        box.sync(token, phone.Sync(post=task.model_copy(update={"jpeg": _photo("black")})))
    assert exc.value.status_code == 409
    monkeypatch.setattr(phone, "read_picture", lambda image: "read locally")
    assert box.inspect(look.model_copy(update={"operation": "read"})) == {"text": "read locally"}
    second = box.sync(token, phone.Sync(post=task.model_copy(update={"nonce": nonce()})))["saved"]
    with pytest.raises(HTTPException):
        box.inspect(look)
    assert box.sync(token, data)["saved"] == mid
    with pytest.raises(HTTPException):
        box.inspect(look)  # Retrying must not resurrect a removed attachment.
    look = look.model_copy(update={"message_id": second})
    assert box.inspect(look.model_copy(update={"operation": "remove"})) == {"removed": True}
    with pytest.raises(HTTPException):
        box.inspect(look)
    box.revoke(device)
    with box.transaction() as db:
        assert db.execute("SELECT COUNT(*) FROM pictures").fetchone()[0] == 0


def test_single_reviewed_text_reply_per_request(box):
    device, token = pair(box)
    other, _ = pair(box, "Other")
    msg = phone.Question(nonce=nonce(), text="How?", ask=True)
    posted = box.sync(token, phone.Sync(post=msg))
    assert posted["messages"][0]["action"] == "question"
    answer = phone.Send(nonce=nonce(), text="Review this", device=device, reply_to=posted["saved"])
    for changes in ({"device": other}, {"action": "dial"}):
        with pytest.raises(HTTPException):
            box.send(answer.model_copy(update=changes))
    assert box.send(answer) == box.send(answer)
    assert box.sync(token, phone.Sync())["messages"][-1]["reply_to"] == posted["saved"]
    with pytest.raises(HTTPException):
        box.send(answer.model_copy(update={"nonce": nonce()}))


def test_invalid_photo_not_processed_before_auth(box, monkeypatch):
    device, token = pair(box)
    task = phone.Question(nonce=nonce(), text="read", ask=True, jpeg="abcd")
    with pytest.raises(HTTPException) as exc:
        box.sync(token, phone.Sync(post=task))
    assert exc.value.status_code == 422
    monkeypatch.setattr(phone, "picture", lambda data: pytest.fail("unexpected decode"))
    with TestClient(phone.phone_app(box, phone.PhoneConnector(box))) as client:
        assert client.post("/v1/sync", json={"post": task.model_dump()}).status_code == 401
        assert client.post("/v1/sync", json={"post": {"jpeg": "Z"*31000}}).status_code == 401
        assert client.post("/v1/sync", json={"post": {"jpeg": "Z"*500000}}).status_code == 400
    assert not box.state(device)["messages"]


def test_concurrent_phone_writers_dont_hold_up_snapshot_or_duplicate(box):
    """Use one real SQLite database across all 10 authenticated sync workers."""
    import threading
    from src.mobile_channel import MAX_DEVICES
    devices = [pair(box, f"Phone {i}") for i in range(MAX_DEVICES)]
    start = threading.Barrier(len(devices))

    def transmit(i):
        device, token = devices[i]
        start.wait(timeout=10)
        after = 0
        for index in range(4):
            letter = phone.Letter(nonce=nonce(), text=f"p{i}-{index}")
            task = phone.Sync(after=after, post=letter)
            first = box.sync(token, task)
            retry = box.sync(token, task)
            assert first["saved"] == retry["saved"]
            assert [m["text"] for m in first["messages"]] == [letter.text]
            after = first["saved"]
            assert box.state(device)["messages"][-1]["text"] == letter.text

    with ThreadPoolExecutor(max_workers=len(devices)) as pool:
        list(pool.map(transmit, range(len(devices))))
        with box.transaction() as db:
            # WAL readers see the committed snapshot, never an uncommitted deletion.
            db.execute("DELETE FROM messages")
            assert len(pool.submit(box.state, devices[0][0]).result(timeout=3)["messages"]) == 4
    assert not box.state(devices[0][0])["messages"]


def test_address_picker_uses_local_interfaces_without_dns(monkeypatch):
    from types import SimpleNamespace
    import psutil

    def addr(ip):
        return SimpleNamespace(family=socket.AF_INET, address=ip)

    def no_lookup(*args, **kwargs):
        pytest.fail("phone state must not look up the machine hostname")

    monkeypatch.setattr(socket, "getaddrinfo", no_lookup)
    monkeypatch.setattr(psutil, "net_if_addrs", lambda: {
        "lo": [addr("127.0.0.1")],
        "en0": [addr("192.168.3.4"), addr("1.1.1.1")],
        "br-test": [addr("172.25.0.1")],
    })
    assert phone.addresses() == ["192.168.3.4"]


def test_interface_scan_does_not_block_listener_lock(tmp_path, monkeypatch):
    import threading

    hub = phone.Hub(tmp_path)
    started, resume = threading.Event(), threading.Event()

    def slow_scan():
        started.set()
        assert resume.wait(10)
        return []

    monkeypatch.setattr(phone, "addresses", slow_scan)
    with ThreadPoolExecutor(1) as pool:
        task = pool.submit(hub.state, "")
        try:
            assert started.wait(5)
            assert hub.lock.acquire(blocking=False)
            hub.lock.release()
        finally:
            resume.set()
        assert task.result()["enabled"] is False


def test_read_only_photo_is_ephemeral_device_bound_and_idempotent(box, monkeypatch):
    device, token = pair(box)
    _, other = pair(box, "Other")
    calls = []
    monkeypatch.setattr(phone, "read_picture", lambda data: calls.append(len(data)) or "收到的文字")
    req = phone.Sync(post={"nonce": nonce(), "text": "Text only", "extract": True, "jpeg": _photo()})
    assert isinstance(req.post, phone.Extract)
    assert not box.sync(token, phone.Sync())["extract"]
    with pytest.raises(HTTPException) as blocked:
        box.sync(token, req)
    assert blocked.value.status_code == 409 and not calls
    box.reader_session = object()
    with pytest.raises(HTTPException) as noauth:
        box.sync("bad", req)
    assert noauth.value.status_code == 401 and not calls
    assert box.sync(token, phone.Sync())["extract"]
    data = box.sync(token, req)
    original, answer = data["messages"]
    assert original["id"] == data["saved"] and original["action"] == "extract"
    assert answer["sender"] == "pc" and answer["text"] == "收到的文字"
    assert answer["action"] == "message" and answer["reply_to"] == original["id"]
    with box.transaction(write=False) as db:
        assert tuple(db.execute("SELECT length(fingerprint),jpeg FROM pictures").fetchone()) == (64, None)
    with pytest.raises(HTTPException) as gone:
        box.inspect(phone.Inspect(device=device, message_id=original["id"], operation="preview"))
    assert gone.value.status_code == 404 and box.sync(other, phone.Sync())["messages"] == []
    assert req.post.jpeg not in json.dumps(box.state(device))
    box.reader_session = None
    assert box.sync(token, req)["messages"] == data["messages"]
    with pytest.raises(HTTPException) as conflict:
        box.sync(token, phone.Sync(post=req.post.model_copy(update={"jpeg": _photo("red")})))
    assert conflict.value.status_code == 409 and len(calls) == 1


@pytest.mark.parametrize("reason,status", [("off",409), ("revoke",401), ("missing",409), ("empty",409), ("busy",429)])
def test_no_partial_read_on_cancellation_or_failure(box, monkeypatch, reason, status):
    device, token = pair(box)
    box.reader_session = object()

    def interrupted(data):
        # Running independent writes here also verifies that OCR holds no SQLite writer.
        if reason == "off":
            box.shutdown()
            box.reader_session = object()
        if reason == "revoke":
            box.revoke(device)
        if reason in ("missing", "busy"):
            raise HTTPException(503 if reason == "missing" else 429)
        return "" if reason == "empty" else "late reply"

    monkeypatch.setattr(phone, "read_picture", interrupted)
    req = phone.Sync(post=phone.Extract(nonce=nonce(), text="OCR", jpeg=_photo(), extract=True))
    with pytest.raises(HTTPException) as failure:
        box.sync(token, req)
    assert failure.value.status_code == status
    with box.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM messages").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM pictures").fetchone()[0] == 0


def test_reader_is_opt_in_and_resets_on_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(phone, "get_gateway", lambda: GatewayManager())
    hub = phone.Hub(tmp_path)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        address = phone.Bind(host="127.0.0.1", port=sock.getsockname()[1], allow_extract=True)
    monkeypatch.setattr(phone, "has_reader", lambda: False)
    with pytest.raises(HTTPException) as unavailable:
        hub.start(address)
    assert unavailable.value.status_code == 409 and not hub.state("")["enabled"]
    monkeypatch.setattr(phone, "has_reader", lambda: True)
    try:
        hub.start(address)
        _, token = pair(hub.box)
        assert hub.state("")["allow_extract"] and hub.box.sync(token, phone.Sync())["extract"]
        hub.stop()
        hub.start(phone.Bind(host=address.host, port=address.port))
        assert not hub.state("")["allow_extract"] and not hub.box.sync(token, phone.Sync())["extract"]
    finally:
        hub.stop()


def test_chooser_is_negotiated_without_a_remote_package_or_intent(box):
    device, token = pair(box)
    old, _ = pair(box)
    request = phone.Send(device=device, text="Notes", action="open_other", nonce=nonce())
    with pytest.raises(HTTPException) as missing:
        box.send(request)
    assert missing.value.status_code == 409
    with TestClient(phone.phone_app(box, phone.PhoneConnector(box))) as peer:
        headers = {"Authorization": "Bearer " + token, "X-MeshCtx-Chooser": "1"}
        assert peer.post("/v1/sync", headers=headers, json={}).is_success
        assert [d["chooser"] for d in box.state(device)["devices"]] == [True, False]
        mid = box.send(request)
        reply = peer.post("/v1/sync", headers=headers, json={}).json()["messages"][0]
        assert reply["id"] == mid and reply["action"] == "open_other"
        assert "package" not in reply
        with pytest.raises(HTTPException):
            box.send(request.model_copy(update={"device": old}))
        for action in ("open_android.settings", "android.intent.action.VIEW", "open_uri"):
            with pytest.raises(ValidationError):
                phone.Send(device=device, text="x", action=action, nonce=nonce())
        with pytest.raises(ValidationError):
            phone.Send(device=device, text="x", action="open_other", nonce=nonce(), package="anything")
        box.revoke(device)
        assert device not in box.choosers
