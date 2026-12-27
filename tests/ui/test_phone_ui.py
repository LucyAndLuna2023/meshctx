"""Browser and pinned TLS phone peer exercising the real desktop server."""
import hashlib
import json
import socket
import ssl

import httpx
import pytest
from playwright.sync_api import expect

from src.i18n import LANGUAGE_CODES, RTL_LANGUAGES, TRANSLATIONS

pytestmark = pytest.mark.ui


def open_page(page, server_url, lang):
    page.context.add_cookies([dict(name="meshctx_lang", value=lang, url=server_url)])
    assert page.goto(server_url + "/ui/mobile").status == 200
    expect(page.locator("#status")).to_have_text(TRANSLATIONS[lang]["phone_closed"])


@pytest.mark.parametrize("lang", LANGUAGE_CODES)
def test_locale(page, server_url, lang):
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    open_page(page, server_url, lang)
    strings = TRANSLATIONS[lang]
    expect(page.locator("h1")).to_have_text(strings["phone_title"])
    expect(page.locator("html")).to_have_attribute("lang", lang)
    expect(page.locator("html")).to_have_attribute("dir", "rtl" if lang in RTL_LANGUAGES else "ltr")
    assert page.locator("#locale option").count() == 12
    assert page.locator("#action option").count() == 7
    assert page.locator("#platform option").count() == 4
    assert "phone_" not in page.locator("body").inner_text()
    expect(page.locator("#send")).to_be_disabled()
    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors


def test_paired_conversation(page, server_url):
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]
    open_page(page, server_url, "zh")
    page.fill("#host", host)
    page.fill("#port", str(port))
    with page.expect_response("**/api/mobile/enable") as enabled:
        page.click("#enable")
    assert enabled.value.status == 200
    expect(page.locator("#off")).to_be_visible()
    try:
        page.click("#invite")
        expect(page.locator("#qr")).to_be_visible()
        expect(page.locator("#picture")).to_have_attribute("alt", "QR")
        page.wait_for_function("document.getElementById('picture').naturalWidth > 200")
        first = json.loads(page.input_value("#payload"))
        with page.expect_response("**/api/mobile/cancel") as response:
            page.click("#close")
        assert response.value.status == 200
        cert = ssl.get_server_certificate((host, port))
        assert hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert)).hexdigest() == first["pin"]
        with httpx.Client(base_url=f"https://{host}:{port}", trust_env=False,
                          verify=ssl.create_default_context(cadata=cert)) as peer:
            assert peer.post("/v1/pair", json={"code": first["code"], "name": "gone"}).status_code == 403
            page.click("#invite")
            expect(page.locator("#qr")).to_be_visible()
            ticket = json.loads(page.input_value("#payload"))
            resp = peer.post("/v1/pair", json={"code": ticket["code"], "name": "Phone <b>1</b>"})
            assert resp.status_code == 200
            peer.headers["Authorization"] = "Bearer " + resp.json()["token"]
            expect(page.locator("#qr")).not_to_be_visible(timeout=10000)
            expect(page.locator("#peer")).to_have_text("Phone <b>1</b>")
            page.fill("#draft", "电脑发到手机")
            page.click("#send")
            expect(page.locator("#history")).to_contain_text("电脑发到手机")
            msg = peer.post("/v1/sync", json={}).json()["messages"][0]
            assert msg["text"] == "电脑发到手机"
            body = {"after": msg["id"], "post": {"text": "<img src=x> مرحبا", "nonce": "a"*32}}
            assert peer.post("/v1/sync", json=body).status_code == 200
            expect(page.locator("#history")).to_contain_text("<img src=x> مرحبا", timeout=10000)
            assert page.locator("#history img,#peer b").count() == 0
            chat_requests = []
            page.context.on("request", lambda req: chat_requests.append(req.url)
                            if req.method == "POST" and "/api/chat" in req.url else None)
            with page.expect_popup() as popup:
                page.click(".handoff")
            chat = popup.value
            expect(chat.locator("#input")).to_have_value("<img src=x> مرحبا", timeout=13000)
            assert not chat_requests
            chat.close()
            page.select_option("#action", "share")
            page.select_option("#platform", "wecom")
            page.fill("#draft", "需本人确认")
            page.click("#send")
            expect(page.locator("#history")).to_contain_text("需本人确认")
            action = peer.post("/v1/sync", json={}).json()["messages"][-1]
            assert action["action"] == "share_wecom"
            page.once("dialog", lambda dialog: dialog.accept())
            page.click("#revoke")
            expect(page.locator("#send")).to_be_disabled()
            assert peer.post("/v1/sync", json={}).status_code == 401
    finally:
        page.click("#off")
        expect(page.locator("#enable")).to_be_visible()


def test_phone_picture_consent_and_manual_reply(page, server_url):
    """The model is simulated. No real account or network connection is needed."""
    from tests.test_mobile_channel import _photo
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]
    sent = []
    page.route("**/api/assist/capabilities", lambda route: route.fulfill(json={"models": ["test-model"]}))

    def model(route):
        sent.append(route.request.post_data_json)
        route.fulfill(json={"text": "Proposed reply"})

    page.route("**/api/assist/suggest", model)
    open_page(page, server_url, "en")
    page.fill("#host", host)
    page.fill("#port", str(port))
    with page.expect_response("**/api/mobile/enable") as enabled:
        page.click("#enable")
    assert enabled.value.status == 200
    expect(page.locator("#off")).to_be_visible()
    try:
        page.click("#invite")
        expect(page.locator("#qr")).to_be_visible()
        data = json.loads(page.input_value("#payload"))
        cert = ssl.get_server_certificate((host, port))
        assert hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert)).hexdigest() == data["pin"]
        with httpx.Client(base_url=f"https://{host}:{port}", trust_env=False,
                          verify=ssl.create_default_context(cadata=cert)) as peer:
            device = peer.post("/v1/pair", json={"code": data["code"], "name": "Device A"}).json()
            peer.headers["Authorization"] = "Bearer " + device["token"]
            question = dict(nonce="x"*32, text="Explain the screenshot", ask=True, jpeg=_photo())
            submitted = peer.post("/v1/sync", json={"post": question}).json()
            page.click("#history .handoff", timeout=15000)
            expect(page.locator("#photo")).to_be_visible()
            page.select_option("#model", "test-model")
            assert not sent
            page.once("dialog", lambda dlg: dlg.dismiss())
            page.click("#askModel")
            assert not sent
            page.once("dialog", lambda dlg: dlg.accept())
            page.click("#askModel")
            expect(page.locator("#answer")).to_have_value("Proposed reply")
            assert len(sent) == 1 and sent[0]["jpeg"] and sent[0]["prompt"] == question["text"]
            assert len(peer.post("/v1/sync", json={}).json()["messages"]) == 1
            page.fill("#answer", "Reviewed locally")
            page.once("dialog", lambda dlg: dlg.accept())
            page.click("#erase")
            expect(page.locator("#photo")).to_be_hidden()
            page.click("#reply")
            expect(page.locator("#response")).not_to_be_visible()
            messages = peer.post("/v1/sync", json={}).json()["messages"]
            assert len(messages) == 2 and messages[1]["reply_to"] == submitted["saved"]
            assert messages[1]["text"] == "Reviewed locally" and messages[1]["action"] == "message"
            page.click("#history .handoff")
            expect(page.locator("#feedback")).to_have_text(TRANSLATIONS["en"]["phone_gone"])
            expect(page.locator("#reply")).to_be_disabled()
            page.click("#dismiss")
            page.once("dialog", lambda dlg: dlg.accept())
            page.click("#revoke")
            expect(page.locator("#send")).to_be_disabled()
    finally:
        page.click("#off")
        expect(page.locator("#enable")).to_be_visible()


def test_app_choice_stays_on_the_phone(page, server_url):
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]
    open_page(page, server_url, "zh")
    expect(page.locator("#allowExtract")).not_to_be_checked()
    page.fill("#host", host)
    page.fill("#port", str(port))
    page.click("#enable")
    expect(page.locator("#off")).to_be_visible()
    try:
        expect(page.locator("#readerOn")).to_be_hidden()
        page.click("#invite")
        expect(page.locator("#qr")).to_be_visible()
        invite = json.loads(page.input_value("#payload"))
        cert = ssl.get_server_certificate((host, port))
        ctx = ssl.create_default_context(cadata=cert)
        with httpx.Client(base_url=f"https://{host}:{port}", verify=ctx, trust_env=False) as peer:
            info = peer.post("/v1/pair", json={"name": "Picker", "code": invite["code"]}).json()
            peer.headers.update({"Authorization": "Bearer " + info["token"], "X-MeshCtx-Chooser": "1"})
            assert peer.post("/v1/sync", json={}).is_success
            expect(page.locator("#qr")).not_to_be_visible(timeout=10000)
            expect(page.locator("#platform option")).to_have_count(5, timeout=10000)
            page.select_option("#action", "open")
            page.select_option("#platform", "other")
            expect(page.locator("#draft")).to_be_visible()
            page.fill("#draft", "请打开计算器")
            page.click("#send")
            expect(page.locator("#history")).to_contain_text("请打开计算器")
            first = peer.post("/v1/sync", json={}).json()["messages"][0]
            assert first["action"] == "open_other" and first["text"] == "请打开计算器"
            page.select_option("#action", "share")
            page.fill("#draft", "分享测试")
            page.click("#send")
            expect(page.locator("#history")).to_contain_text("分享测试")
            assert peer.post("/v1/sync", json={}).json()["messages"][-1]["action"] == "share_other"
            del peer.headers["X-MeshCtx-Chooser"]
            assert peer.post("/v1/sync", json={}).is_success
            expect(page.locator("#platform option")).to_have_count(4, timeout=10000)
            expect(page.locator("#action")).to_have_value("message")
            page.once("dialog", lambda dialog: dialog.accept())
            page.click("#revoke")
            expect(page.locator("#send")).to_be_disabled()
    finally:
        page.click("#off")
        expect(page.locator("#enable")).to_be_visible()
