"""Atomic local JSON files. All writers of a shared file must use the same lock."""
from contextlib import contextmanager
from datetime import datetime
import hashlib
import time
import math
import json
import os
from pathlib import Path
import tempfile


@contextmanager
def write_lock(path: Path):
    """Lock a stable sibling, never the inode replaced by the commit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(path.suffix + ".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if not lock.tell():
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        # Closing the descriptor releases the lock even on exceptions.
        yield


def write_json(path: Path, data) -> None:
    """Commit a full snapshot or raise. Never report a failed write as saved."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".memory-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        # Windows readers and indexing services can briefly deny delete sharing.
        # Retry only the atomic commit, never reapply the user's mutation.
        for delay in (.01, .02, .04, .08, .16, .32, None):
            try:
                os.replace(name, path)
                break
            except PermissionError as exc:
                if delay is None or getattr(exc, "winerror", None) not in (5, 32, 33):
                    raise
                time.sleep(delay)
    finally:
        Path(name).unlink(missing_ok=True)


def timestamp(value) -> float:
    """Accept epoch seconds and legacy naive local / ISO-8601 timestamps."""
    if not value:
        return 0.0
    try:
        number = float(value)
    except (ValueError, TypeError):
        try:
            number = datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
        except (OSError, ValueError, OverflowError):
            return 0.0
    return number if math.isfinite(number) else 0.0


def personal_file() -> Path:
    return Path.home() / ".meshctx" / "persistent_memory.json"


def read_personal():
    try:
        data = json.loads(personal_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"entries": []}
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ValueError("Invalid persistent memory")
    if not all(isinstance(item, str) for item in data["entries"]):
        raise ValueError("Invalid personal memory entry")
    for field in ("entry_info", "retired"):
        if not isinstance(data.get(field, {}), dict):
            raise ValueError("Invalid personal memory metadata")
    if any(not isinstance(row, dict) or not isinstance(row.get("revision", 1), int)
           for row in data.get("entry_info", {}).values()):
        raise ValueError("Invalid personal memory metadata")
    return data


def fact_key(content):
    """Fingerprint a local fact for exact-match retirement, never fuzzy deletion."""
    return hashlib.sha256(content.strip().encode("utf-8")).hexdigest()


def add_personal(data, content, *, previous=None):
    """Record metadata without changing the legacy list-of-strings format."""
    key = fact_key(content)
    now = time.time()
    metadata = {
        "id": previous["id"] if previous else "personal-" + key,
        "revision": previous["revision"] + 1 if previous else 1,
        "origin": previous["origin"] if previous else "chat",
        "type": previous["type"] if previous else "personal",
        "updated_at": now,
    }
    data.setdefault("entry_info", {})[key] = metadata
    data["entries"].append(content)
    return metadata


def _row(content, identifier, kind, source, when, revision=1, project_id=""):
    # Optimistic concurrency token changes on every revision, including A → B → A.
    version = fact_key(json.dumps([identifier, revision, content, when, source], ensure_ascii=False))
    return {"id": identifier, "content": content, "type": kind, "origin": source,
            "timestamp": when, "revision": revision, "version": version, "project_id": project_id}


def local_records(include_personal, *, snapshot=None):
    """Effective local view. Retirements never apply to project-owned records."""
    data = read_personal() if snapshot is None else snapshot
    retired = data.get("retired", {})
    seen = set()
    if include_personal:
        for value in reversed(data["entries"]):
            content = value.strip()
            if not content or ("", content) in seen:
                continue
            key = fact_key(content)
            info = data.get("entry_info", {}).get(key, {})
            if key in retired and info.get("revision", 0) <= 1:
                continue
            seen.add(("", content))
            yield _row(content, info.get("id") or "personal-" + key,
                       info.get("type", "personal"), info.get("origin", "chat"),
                       info.get("updated_at", ""), info.get("revision", 1))

    folder = Path.home() / ".meshctx" / "data" / "memories"
    for path in sorted(folder.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(record, dict) or is_archived(record):
                continue
            content = str(record.get("value") or record.get("content") or "").strip()
            project = str(record.get("project_id") or "")
            if not content or (project, content) in seen:
                continue
            if not project and retired and fact_key(content) in retired:
                continue
            seen.add((project, content))
            yield _row(content, str(record.get("id") or path.stem),
                       str(record.get("type") or record.get("key") or "default"),
                       "project" if project else "local",
                       record.get("updated_at") or record.get("created_at") or "",
                       project_id=project)
        except (OSError, ValueError):
            continue


def is_archived(record):
    return record.get("level") in (4, "4", "ARCHIVAL", "L4")


class RevisionConflict(Exception):
    """The client must refresh the current record before submitting an edit."""


def revise_local(identifier, version, replacement):
    """Atomically supersede or withdraw an exact personal fact.

    The personal snapshot is the commit point. Legacy source files remain
    available for recovery. Both search and prompt building consult retired
    fingerprints, so automatic extraction cannot reinstate a superseded copy.
    """
    path = personal_file()
    folder = path.parent / "data" / "memories"
    with write_lock(folder / ".records"), write_lock(path):
        data = read_personal()
        current = None
        for row in local_records(True, snapshot=data):
            if row["project_id"]:
                continue
            if row["id"] == identifier and row["version"] == version:
                current = row
            if row["content"] == replacement:
                raise RevisionConflict("This fact already exists")
        if current is None:
            raise RevisionConflict("Record changed or unavailable. Search again.")
        old = current["content"]
        key = fact_key(old)
        data["entries"] = [value for value in data["entries"] if value.strip() != old]
        data.get("entry_info", {}).pop(key, None)
        data.setdefault("retired", {})[key] = time.time()
        if replacement is not None:
            add_personal(data, replacement, previous=current)
        write_json(path, data)
        return {"id": identifier, "revision": current["revision"] + 1,
                "status": "revised" if replacement is not None else "withdrawn"}
