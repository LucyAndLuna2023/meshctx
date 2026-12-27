"""MeshCtx phone channel. Only the two sync paths are served on the LAN listener."""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import io
import ipaddress
import json
import os
import secrets
import socket
import sqlite3
import threading
import time
import uuid
from collections import deque
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .core.gateway_connectors import BaseConnector, get_gateway

PLATFORMS = ("wechat", "wecom", "feishu", "telegram", "other")
ACTIONS = ("message", "map", "calendar", "dial", "camera") + tuple(
    f"{verb}_{platform}" for platform in PLATFORMS for verb in ("open", "share")
)
PAIR_TTL = 180
ACTION_TTL = 600
MAX_DEVICES = 10
WAIT_LIMIT = 18
MAX_JPEG = 320_000
IMAGE_HISTORY = 12


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Ticket(Input):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class Pair(Ticket):
    name: str = Field(min_length=1, max_length=48)


class Letter(Input):
    nonce: str = Field(pattern=r"^[a-zA-Z0-9_-]{16,64}$")
    text: str = Field(min_length=1, max_length=2000)


class Question(Letter):
    ask: Literal[True]
    jpeg: str | None = Field(default=None, min_length=4, max_length=426668)


class Extract(Letter):
    """An explicit one-shot local read. Never store the image as a question."""
    extract: Literal[True]
    jpeg: str = Field(min_length=4, max_length=426668)


class Result(Input):
    nonce: str = Field(pattern=r"^[a-zA-Z0-9_-]{16,64}$")
    reply_to: int = Field(gt=0, le=2**63-1)
    outcome: Literal["opened", "declined", "unavailable", "expired"]


class Sync(Input):
    forget: bool = False
    after: int = Field(default=0, ge=0, le=2**63-1)
    post: Extract | Question | Letter | Result | None = None
    wait: int = Field(default=0, ge=0, le=WAIT_LIMIT)


class Device(Input):
    device: str = Field(pattern="^[a-f0-9]{32}$")


class Inspect(Device):
    message_id: int = Field(gt=0, le=2**63-1)
    operation: Literal["preview", "read", "remove"]


class Send(Letter, Device):
    reply_to: int | None = Field(default=None, gt=0, le=2**63-1)
    action: str = "message"

    @field_validator("action")
    @classmethod
    def check_action(cls, name):
        if name not in ACTIONS:
            raise ValueError("unknown action")
        return name


class Bind(Input):
    host: str = Field(max_length=15)
    port: int = Field(default=39443, ge=1024, le=65535)
    allow_extract: bool = False

    @field_validator("host")
    @classmethod
    def check_host(cls, value):
        addr = ipaddress.IPv4Address(value)
        if not any(addr in ipaddress.ip_network(net) for net in
                   ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "127.0.0.1/32")):
            raise ValueError("choose a LAN or private VPN interface")
        return str(addr)


def picture(raw):
    """Validate before storing. Re-encode to discard EXIF and trailing data."""
    from PIL import Image
    try:
        data = base64.b64decode(raw, validate=True)
        if len(data) > MAX_JPEG:
            raise ValueError()
        with Image.open(io.BytesIO(data), formats=["JPEG"]) as im:
            if max(im.size) > 1600 or min(im.size) < 8:
                raise ValueError()
            out = io.BytesIO()
            im.convert("RGB").save(out, format="JPEG", quality=88)
            if out.tell() > 900_000:
                raise ValueError()
            return out.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "invalid photo") from None


_ocr_lock = threading.Lock()
_ocr = None


def has_reader():
    return importlib.util.find_spec("rapidocr_onnxruntime") is not None


def read_picture(data):
    """Explicit local OCR only. The optional model is bundled with the OCR wheel."""
    global _ocr
    if not _ocr_lock.acquire(blocking=False):
        raise HTTPException(429, "image reader busy")
    try:
        if _ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            _ocr = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
        blocks, _ = _ocr(data)
        return "\n".join(row[1] for row in (blocks or []))[:2000]
    except Exception:
        raise HTTPException(503, "offline image reader unavailable") from None
    finally:
        _ocr_lock.release()


class Mailbox:
    """One ordered log per device. Never persist raw credentials or pairing invitations."""
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = self.root / "messages.sqlite"
        self.lock = threading.Lock()
        self.waiters = {}
        self.stopping = False
        self.reader_session = None
        self.choosers = set()
        # SQLite has one writer. Queue peers here instead of racing BEGIN IMMEDIATE
        # busy timers. No notification lock or network wait occurs inside a write.
        self._writer = threading.Lock()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("PRAGMA journal_mode=WAL").fetchone()
        self.invitation = None
        with self.transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS devices(
                    id TEXT PRIMARY KEY,name TEXT NOT NULL,auth TEXT UNIQUE NOT NULL,
                    seen INTEGER NOT NULL,ack INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS messages(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device TEXT NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
                    sender TEXT NOT NULL,nonce TEXT NOT NULL,action TEXT NOT NULL,
                    text TEXT NOT NULL,stamp INTEGER NOT NULL,reply_to INTEGER,
                    UNIQUE(device,sender,nonce),UNIQUE(device,reply_to));
                CREATE TABLE IF NOT EXISTS pictures(
                    message_id INTEGER PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
                    fingerprint TEXT NOT NULL, jpeg BLOB);
                CREATE INDEX IF NOT EXISTS by_device ON messages(device,id);
            """)

    @contextmanager
    def transaction(self, *, write=True):
        guard = self._writer if write else nullcontext()
        try:
            with guard, closing(sqlite3.connect(self.db, timeout=5)) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                raise HTTPException(503, "message store busy, retry") from exc
            raise

    def issue(self):
        code = secrets.token_urlsafe(32)
        with self.lock:
            self.invitation = digest(code), time.monotonic() + PAIR_TTL
        return code

    def cancel(self, code):
        with self.lock:
            if self.invitation and secrets.compare_digest(self.invitation[0], digest(code)):
                self.invitation = None

    def pair(self, request):
        with self.lock:
            invite = self.invitation
            if (not invite or invite[1] <= time.monotonic()
                    or not secrets.compare_digest(invite[0], digest(request.code))):
                raise HTTPException(403, "invalid or expired invitation")
            device, token = uuid.uuid4().hex, secrets.token_urlsafe(32)
            with self.transaction() as db:
                if db.execute("SELECT COUNT(*) FROM devices").fetchone()[0] >= MAX_DEVICES:
                    raise HTTPException(409, "device limit reached")
                db.execute("INSERT INTO devices(id,name,auth,seen) VALUES(?,?,?,?)",
                           (device, request.name, digest(token), int(time.time())))
            self.invitation = None
        return dict(device=device, token=token)

    @staticmethod
    def _append(db, device, sender, item, action="message", photo=None):
        now = int(time.time())
        reply = getattr(item, "reply_to", None)
        text = item.outcome if isinstance(item, Result) else item.text
        if isinstance(item, Result):
            action = "result"
        if isinstance(item, Question):
            action = "picture" if photo else "question"
        if isinstance(item, Extract):
            action = "extract"
        previous = db.execute(
            "SELECT id,action,text,reply_to FROM messages WHERE device=? AND sender=? AND nonce=?",
            (device, sender, item.nonce)).fetchone()
        if previous:
            if tuple(previous)[1:] != (action, text, reply):
                raise HTTPException(409, "message key reused with different content")
            if photo or isinstance(item, Extract):
                saved = db.execute("SELECT fingerprint FROM pictures WHERE message_id=?", (previous[0],)).fetchone()
                if not saved or saved[0] != digest(item.jpeg):
                    raise HTTPException(409, "image key reused")
            return previous[0]
        if reply:
            original = db.execute(
                "SELECT action,sender FROM messages WHERE device=? AND id=?",
                (device, reply)).fetchone()
            if sender == "phone":
                if not original or original["sender"] != "pc" or original["action"] == "message":
                    raise HTTPException(409, "no such action")
            elif (action != "message" or not original or original["sender"] != "phone"
                    or original["action"] not in ("picture", "question", "extract")):
                raise HTTPException(409, "invalid reply target")
        try:
            cur = db.execute("""INSERT INTO messages(device,sender,nonce,action,text,stamp,reply_to)
                             VALUES(?,?,?,?,?,?,?)""",
                             (device, sender, item.nonce, action, text, now, reply))
        except sqlite3.IntegrityError as e:
            raise HTTPException(409, "already acknowledged") from e
        if isinstance(item, Extract):
            db.execute("INSERT INTO pictures VALUES(?,?,NULL)", (cur.lastrowid, digest(item.jpeg)))
        elif photo:
            db.execute("INSERT INTO pictures VALUES(?,?,?)", (cur.lastrowid, digest(item.jpeg), photo))
            db.execute("""UPDATE pictures SET jpeg=NULL WHERE message_id IN (
                SELECT m.id FROM messages m JOIN pictures p ON m.id=p.message_id
                WHERE m.device=? AND p.jpeg IS NOT NULL ORDER BY m.id DESC LIMIT -1 OFFSET ?)""",
                       (device, IMAGE_HISTORY))
        return cur.lastrowid

    def inspect(self, item):
        with self.transaction(write=item.operation == "remove") as db:
            row = db.execute("""SELECT p.jpeg FROM pictures p JOIN messages m ON m.id=p.message_id
                                WHERE m.device=? AND m.id=?""", (item.device, item.message_id)).fetchone()
            if not row or not row[0]:
                raise HTTPException(404, "photo unavailable")
            if item.operation == "remove":
                db.execute("UPDATE pictures SET jpeg=NULL WHERE message_id=?", (item.message_id,))
                return {"removed": True}
        if item.operation == "preview":
            return {"jpeg": base64.b64encode(row[0]).decode("ascii")}
        return {"text": read_picture(row[0])}

    def _notify(self, auth):
        with self.lock:
            if auth in self.waiters:
                self.waiters[auth].set()

    def shutdown(self):
        with self.lock:
            self.stopping = True
            self.reader_session = None
            for event in self.waiters.values():
                event.set()

    def send(self, item):
        with self.transaction() as db:
            row = db.execute("SELECT auth FROM devices WHERE id=?", (item.device,)).fetchone()
            if not row:
                raise HTTPException(404, "unknown device")
            if item.action in ("open_other", "share_other") and item.device not in self.choosers:
                raise HTTPException(409, "phone does not offer an app picker")
            saved = self._append(db, item.device, "pc", item, item.action)
        self._notify(row[0])
        return saved

    def valid(self, token):
        with self.transaction(write=False) as db:
            return bool(db.execute("SELECT 1 FROM devices WHERE auth=?", (digest(token),)).fetchone())

    def sync(self, token, request, *, chooser=False):
        auth = digest(token)
        if request.forget or request.post or not request.wait:
            result = self._sync_now(auth, request, chooser)
            if request.forget:
                self._notify(auth)
            return result
        # Register before the first read to avoid losing a send in the read/wait gap.
        # Only one sleeping worker per authenticated device, never hold SQLite while waiting.
        if not self.valid(token):
            raise HTTPException(401, "pairing required")
        gate = threading.Event()
        with self.lock:
            if self.stopping:
                raise HTTPException(503, "listener stopping")
            old = self.waiters.get(auth)
            self.waiters[auth] = gate
            if old:
                old.set()
        try:
            answer = self._sync_now(auth, request, chooser)
            if not answer["messages"]:
                gate.wait(request.wait)
                answer = self._sync_now(auth, request, chooser)
            return answer
        finally:
            with self.lock:
                if self.waiters.get(auth) is gate:
                    del self.waiters[auth]

    def _extract(self, auth, request):
        """Check consent, ownership and retries before doing any image work."""
        session = self.reader_session
        with self.transaction(write=False) as db:
            row = db.execute("SELECT id FROM devices WHERE auth=?", (auth,)).fetchone()
            if not row:
                raise HTTPException(401, "pairing required")
            if db.execute("SELECT 1 FROM messages WHERE device=? AND sender='phone' AND nonce=?",
                          (row[0], request.post.nonce)).fetchone():
                # The write transaction below still checks the text and image fingerprint.
                return None, None
            if session is None:
                raise HTTPException(409, "local reading disabled")
            if request.after and not db.execute("SELECT 1 FROM messages WHERE device=? AND id=?",
                                                (row[0], request.after)).fetchone():
                raise HTTPException(409, "invalid cursor")
        try:
            text = read_picture(picture(request.post.jpeg)).strip()
        except HTTPException as exc:
            if exc.status_code != 503:
                raise
            raise HTTPException(409, "local reader unavailable") from exc
        if not text:
            raise HTTPException(409, "no text detected")
        return session, text

    def _sync_now(self, auth, request, chooser=False):
        photo = None
        session = extracted = None
        if not request.forget and isinstance(request.post, Extract):
            session, extracted = self._extract(auth, request)
        elif not request.forget and isinstance(request.post, Question) and request.post.jpeg:
            with self.transaction(write=False) as check:
                if not check.execute("SELECT 1 FROM devices WHERE auth=?", (auth,)).fetchone():
                    raise HTTPException(401, "pairing required")
            photo = picture(request.post.jpeg)
        with self.transaction() as db:
            row = db.execute("SELECT id FROM devices WHERE auth=?", (auth,)).fetchone()
            if not row:
                raise HTTPException(401, "pairing required")
            device = row[0]
            if request.forget:
                db.execute("DELETE FROM devices WHERE id=?", (device,))
                self.choosers.discard(device)
                return {"revoked": True}
            if request.after and not db.execute(
                    "SELECT 1 FROM messages WHERE device=? AND id=?", (device, request.after)).fetchone():
                raise HTTPException(409, "invalid cursor")
            db.execute("UPDATE devices SET seen=?,ack=max(ack,?) WHERE id=?",
                       (int(time.time()), request.after, device))
            if extracted and self.reader_session is not session:
                raise HTTPException(409, "local reading stopped")
            saved = self._append(db, device, "phone", request.post, photo=photo) if request.post else None
            if extracted and not db.execute("SELECT 1 FROM messages WHERE device=? AND reply_to=?",
                                            (device, saved)).fetchone():
                answer = Send(device=device, reply_to=saved, text=extracted, nonce=uuid.uuid4().hex)
                self._append(db, device, "pc", answer)
            (self.choosers.add if chooser else self.choosers.discard)(device)
            messages = [dict(x) for x in db.execute(
                """SELECT id,sender,action,text,stamp,reply_to FROM messages
                   WHERE device=? AND id>? ORDER BY id LIMIT 100""", (device, request.after))]
        return dict(messages=messages, saved=saved, now=int(time.time()), action_ttl=ACTION_TTL,
                    wait_limit=WAIT_LIMIT, questions=True, extract=self.reader_session is not None)

    def state(self, selected=""):
        with self.transaction(write=False) as db:
            devices = [dict(x) for x in db.execute("SELECT id,name,seen,ack FROM devices ORDER BY rowid")]
            for device in devices:
                device["chooser"] = device["id"] in self.choosers
            current = next((x for x in devices if selected == x["id"]), None)
            if not selected and devices:
                current = devices[0]
            selected = current["id"] if current else ""
            messages = [dict(x) for x in db.execute(
                """SELECT id,sender,action,text,stamp,reply_to FROM messages
                   WHERE device=? ORDER BY id DESC LIMIT 120""", (selected,))]
        return dict(devices=devices, selected=selected, messages=messages[::-1])

    def revoke(self, device):
        with self.transaction() as db:
            row = db.execute("SELECT auth FROM devices WHERE id=?", (device,)).fetchone()
            db.execute("DELETE FROM devices WHERE id=?", (device,))
            self.choosers.discard(device)
        if row:
            self._notify(row[0])


class PhoneConnector(BaseConnector):
    """Use an explicit device ID, never fan out to paired phones implicitly."""
    platform = "meshctx"

    def __init__(self, box):
        super().__init__()
        self.box = box
        self.connected = self.status.connected = True

    async def send_message(self, channel_id, text):
        if not self.connected:
            return False
        await run_in_threadpool(self.box.send, Send(device=channel_id, text=text, nonce=uuid.uuid4().hex))
        return True


def phone_app(box, channel):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    history = deque()

    @app.exception_handler(RequestValidationError)
    async def invalid(request, error):
        # FastAPI's default validation error can echo user text or a pairing code.
        return Response(status_code=422)

    @app.middleware("http")
    async def boundary(request, call_next):
        # No browser access, chunked uploads or arbitrary body sizes on this listener.
        h = request.headers
        size = h.get("content-length", "")
        if request.method != "POST" or request.url.path not in ("/v1/pair", "/v1/sync"):
            return Response(status_code=404)
        if h.get("origin") or "transfer-encoding" in h or not size.isdigit() or len(size)>6 or int(size)>460800:
            return Response(status_code=400)
        if int(size) > 24576:
            if request.url.path != "/v1/sync":
                return Response(status_code=400)
            bearer = h.get("authorization", "")
            if not bearer.startswith("Bearer ") or len(bearer) != 50 or not await run_in_threadpool(box.valid, bearer[7:]):
                return Response(status_code=401)
        if h.get("content-type","").split(";")[0].lower() != "application/json":
            return Response(status_code=415)
        now = time.monotonic()
        while history and history[0] < now - 60:
            history.popleft()
        if len(history) >= 900:
            return Response(status_code=429)
        history.append(now)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        # The mobile listener has a short idle timeout. Tell pooled HTTP/1.1
        # clients to discard this socket after each complete poll or upload.
        if request.scope.get("http_version") == "1.1":
            response.headers["Connection"] = "close"
        return response

    @app.post("/v1/pair")
    def pair(body: Pair):
        return box.pair(body)

    @app.post("/v1/sync")
    def sync(body: Sync, request: Request):
        bearer = request.headers.get("authorization", "")
        if not bearer.startswith("Bearer ") or len(bearer) != 50:
            raise HTTPException(401)
        answer = box.sync(bearer[7:], body, chooser=request.headers.get("x-meshctx-chooser") == "1")
        if body.post:
            channel.status.messages_received += 1
        return answer

    return app


def certificate(root, host):
    """Single self-signed certificate per local address. QR binds the exact leaf."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    path = root / f"{host}.pem"
    if not path.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        now = datetime.now(timezone.utc)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "MeshCtx companion")])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]),
                               critical=False)
                .sign(key, hashes.SHA256()))
        data = cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
            f.write(data)
    cert = x509.load_pem_x509_certificate(path.read_bytes())
    return str(path), cert.fingerprint(hashes.SHA256()).hex()


def addresses():
    # Hostnames can require a multi-second network lookup on macOS, and may
    # resolve to another machine. Only suggest addresses on local interfaces.
    choices = set()
    try:
        import psutil
        for name, entries in psutil.net_if_addrs().items():
            if name.lower().startswith(("docker", "br-", "veth", "virbr", "lxc", "vethernet")):
                continue
            for addr in entries:
                if addr.family == socket.AF_INET:
                    try:
                        choices.add(Bind(host=addr.address).host)
                    except ValueError:
                        pass
    except (ImportError, OSError):
        pass
    choices.discard("127.0.0.1")
    return sorted(choices)


class Hub:
    def __init__(self, root):
        self.lock = threading.RLock()
        self.box = Mailbox(root)
        self.server = self.worker = self.channel = self.address = self.pin = None

    def start(self, addr):
        import uvicorn
        if addr.allow_extract and not has_reader():
            raise HTTPException(409, "install phone-ocr to enable local reading")
        with self.lock:
            if self.server:
                if self.address == addr and self.worker.is_alive():
                    return
                raise HTTPException(409, "stop before changing address")
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                if os.name == "posix":
                    # Allow immediate reconnect after closing accepted TLS sockets.
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                elif hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                sock.bind((addr.host, addr.port))
                pem, pin = certificate(self.box.root, addr.host)
                with self.box.lock:
                    self.box.stopping = False
                    self.box.reader_session = object() if addr.allow_extract else None
                channel = PhoneConnector(self.box)
                config = uvicorn.Config(phone_app(self.box, channel), ssl_certfile=pem,
                                        ssl_keyfile=pem, lifespan="off", access_log=False,
                                        proxy_headers=False, ws="none", log_level="error",
                                        timeout_keep_alive=1, timeout_graceful_shutdown=3, limit_concurrency=32)
                config.load()
                server = uvicorn.Server(config)
                worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]},
                                          name="meshctx-phone", daemon=True)
                worker.start()
                for _ in range(200):
                    if server.started or not worker.is_alive():
                        break
                    time.sleep(.01)
                if not server.started:
                    server.should_exit = True
                    raise HTTPException(503, "listener unavailable")
            except BaseException:
                self.box.shutdown()
                sock.close()
                raise
            self.worker, self.server, self.channel = worker, server, channel
            self.address, self.pin = addr, pin
            get_gateway().add_connector(channel)

    def stop(self):
        with self.lock:
            if self.server:
                self.channel.connected = self.channel.status.connected = False
                get_gateway().remove_connector("meshctx")
                self.box.shutdown()
                self.server.should_exit = True
                self.worker.join(timeout=5)
                if self.worker.is_alive():
                    raise HTTPException(503, "listener still stopping")
                self.server = self.worker = self.channel = self.address = self.pin = None
            with self.box.lock:
                self.box.invitation = None

    def invitation(self):
        import segno
        with self.lock:
            if not self.worker or not self.worker.is_alive():
                raise HTTPException(409, "listener disabled")
            data = dict(v=1, host=self.address.host, port=self.address.port,
                        pin=self.pin, code=self.box.issue())
            payload = json.dumps(data, separators=(",", ":"))
            output = io.BytesIO()
            segno.make(payload, error="m").save(output, kind="png", scale=6, border=4)
            return dict(payload=payload, expires=PAIR_TTL,
                        qr=base64.b64encode(output.getvalue()).decode("ascii"))

    def state(self, device):
        with self.lock:
            enabled = bool(self.worker and self.worker.is_alive())
            address = self.address if enabled else None
        # Interface discovery and read-only snapshots must never delay start/stop.
        return dict(enabled=enabled, host=address.host if address else "",
                    port=address.port if address else 39443,
                    reader_available=has_reader(), allow_extract=bool(address and address.allow_extract),
                    choices=[] if enabled else addresses(), now=int(time.time()),
                    **self.box.state(device))


_init = threading.Lock()


def get_hub(app):
    from .config import get_data_dir
    with _init:
        if not hasattr(app.state, "mobile_hub"):
            app.state.mobile_hub = Hub(get_data_dir() / "mobile")
        return app.state.mobile_hub


def require_local(request: Request):
    allowed = {"localhost", "127.0.0.1", "::1"}
    origin = request.headers.get("origin")
    if (not request.client or request.client.host not in allowed
            or request.url.hostname not in allowed or "x-forwarded-for" in request.headers
            or "forwarded" in request.headers or request.headers.get("x-meshctx-mobile") != "1"
            or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
            or (origin and origin != f"{request.url.scheme}://{request.url.netloc}")):
        raise HTTPException(403, "only available on this computer")


async def local(request: Request, response: Response):
    require_local(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"


router = APIRouter(prefix="/api/mobile", dependencies=[Depends(local)], tags=["Phone"])


@router.get("/state")
def state(request: Request, device: str = ""):
    return get_hub(request.app).state(device)


@router.post("/enable")
def enable(request: Request, body: Bind):
    hub = get_hub(request.app)
    try:
        hub.start(body)
    except ImportError as e:
        raise HTTPException(503, "mobile dependencies missing") from e
    except OSError as e:
        raise HTTPException(409, "address or port not available") from e
    return hub.state("")


@router.post("/pairing")
def pairing(request: Request):
    try:
        return get_hub(request.app).invitation()
    except ImportError as e:
        raise HTTPException(503, "install segno to create QR codes") from e


@router.post("/cancel")
def cancel(request: Request, body: Ticket):
    get_hub(request.app).box.cancel(body.code)
    return {"closed": True}


@router.post("/disable")
def disable(request: Request):
    get_hub(request.app).stop()
    return {"enabled": False}


@router.post("/send")
def send(request: Request, body: Send):
    hub = get_hub(request.app)
    with hub.lock:
        if not hub.worker or not hub.worker.is_alive():
            raise HTTPException(409, "listener disabled")
        return {"queued": hub.box.send(body)}


@router.post("/revoke")
def revoke(request: Request, body: Device):
    get_hub(request.app).box.revoke(body.device)
    return {"revoked": True}


@router.post("/inspect")
def inspect_picture(request: Request, body: Inspect):
    return get_hub(request.app).box.inspect(body)
