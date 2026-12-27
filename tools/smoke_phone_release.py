"""Exercise the installed phone reader on loopback in a disposable profile."""
import base64
import hashlib
from io import BytesIO
import json
import socket
import ssl
import urllib.request
import uuid

from PIL import Image, ImageDraw, ImageFont


def smoke_phone(port):
    base = f"http://127.0.0.1:{port}/api/mobile/"
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {"Content-Type": "application/json", "X-MeshCtx-Mobile": "1"}

    def desktop(path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        with local.open(urllib.request.Request(base + path, data, headers), timeout=20) as r:
            return json.load(r)

    state = desktop("state")
    if state["enabled"] or state["devices"] or not state["reader_available"]:
        raise RuntimeError("Expected a fresh install with an offline reader")
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        channel = sock.getsockname()[1]
    desktop("enable", {"host": host, "port": channel, "allow_extract": True})
    try:
        invitation = desktop("pairing", {})
        ticket = json.loads(invitation["payload"])
        cert = ssl.get_server_certificate((host, channel), timeout=10)
        pin = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert)).hexdigest()
        if pin != ticket["pin"] or not base64.b64decode(invitation["qr"]).startswith(b"\x89PNG"):
            raise RuntimeError("Invalid pairing certificate or QR image")
        ctx = ssl.create_default_context(cadata=cert)
        phone = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                            urllib.request.HTTPSHandler(context=ctx))
        options = {"Content-Type": "application/json", "X-MeshCtx-Chooser": "1"}

        def request(path, body):
            url = f"https://{host}:{channel}/v1/{path}"
            with phone.open(urllib.request.Request(url, json.dumps(body).encode(), options), timeout=100) as r:
                return json.load(r)

        device = request("pair", {"code": ticket["code"], "name": "Release check"})
        options["Authorization"] = "Bearer " + device["token"]
        image = Image.new("RGB", (440, 120), "white")
        ImageDraw.Draw(image).text((30, 22), "HELLO 123", font=ImageFont.load_default(size=60), fill="black")
        out = BytesIO()
        image.save(out, "JPEG", quality=95)
        body = {"post": {"nonce": uuid.uuid4().hex, "text": "Read", "extract": True,
                         "jpeg": base64.b64encode(out.getvalue()).decode("ascii")}}
        messages = request("sync", body)["messages"]
        if (len(messages) != 2 or messages[1]["reply_to"] != messages[0]["id"]
                or "123" not in messages[1]["text"] or request("sync", body)["messages"] != messages):
            raise RuntimeError("Offline OCR response or retry mismatch")
        desktop("revoke", {"device": device["device"]})
    finally:
        desktop("disable", {})
    if desktop("state")["allow_extract"]:
        raise RuntimeError("Reader permission persisted after disabling")
    print("PASS: installed phone TLS, QR, OCR, retry and revocation")
