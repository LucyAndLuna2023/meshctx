"""Atomic local JSON files. All writers of a shared file must use the same lock."""
from contextlib import contextmanager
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
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def timestamp(value) -> float:
    """Accept epoch seconds and legacy naive local / ISO-8601 timestamps."""
    from datetime import datetime
    import math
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
    return data


def local_records(include_personal):
    """Local search and counts. Keep explicit MCP namespaces separate."""
    import hashlib
    seen = set()
    folder = Path.home() / ".meshctx" / "data" / "memories"
    for path in sorted(folder.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(record, dict):
                continue
            content = str(record.get("value") or record.get("content") or "").strip()
            if content and content not in seen:
                seen.add(content)
                yield {"id": record.get("id") or path.stem, "content": content,
                       "type": str(record.get("type") or record.get("key") or "default"),
                       "timestamp": record.get("created_at") or ""}
        except (OSError, ValueError):
            continue
    if include_personal:
        for content in reversed(read_personal()["entries"]):
            content = content.strip()
            if content and content not in seen:
                seen.add(content)
                yield {"id": "personal-" + hashlib.sha256(content.encode()).hexdigest(),
                       "content": content, "type": "personal", "timestamp": ""}
