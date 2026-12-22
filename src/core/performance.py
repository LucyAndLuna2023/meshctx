"""meshctx Performance Monitor — real implementation (v3.115.16)"""
from collections import OrderedDict
from pathlib import Path
import hashlib
import json
import time
import threading
from collections import defaultdict
from typing import Dict, List

class PerformanceMonitor:
    """Track function call latency, throughput, and error rates."""
    
    def __init__(self):
        self._metrics: Dict[str, List[float]] = defaultdict(list)
        self._errors: Dict[str, int] = defaultdict(int)
        self._calls: Dict[str, int] = defaultdict(int)
        self._lock = threading.Lock()
        self._started = time.time()
    
    def record(self, name: str, duration_ms: float, error: bool = False):
        with self._lock:
            self._metrics[name].append(duration_ms)
            self._calls[name] += 1
            if error:
                self._errors[name] += 1
            if len(self._metrics[name]) > 1000:
                self._metrics[name] = self._metrics[name][-500:]
    
    def stats(self, name: str = None) -> dict:
        with self._lock:
            result = {"uptime_sec": time.time() - self._started}
            names = [name] if name else list(self._metrics.keys())
            for n in names:
                latencies = self._metrics.get(n, [])
                calls = self._calls.get(n, 0)
                errors = self._errors.get(n, 0)
                result[n] = {
                    "calls": calls,
                    "errors": errors,
                    "error_rate": errors / max(1, calls),
                    "avg_ms": sum(latencies) / max(1, len(latencies)),
                    "p50_ms": sorted(latencies)[len(latencies)//2] if latencies else 0,
                    "p99_ms": sorted(latencies)[int(len(latencies)*0.99)] if len(latencies) > 1 else 0,
                }
            return result

_perf: PerformanceMonitor = None
def get_perf_monitor() -> PerformanceMonitor:
    global _perf
    if _perf is None:
        _perf = PerformanceMonitor()
    return _perf


class L1MemoryCache:
    """Bounded LRU with per-entry expiration measured on a monotonic clock."""

    def __init__(self, max_size=256):
        if max_size < 1:
            raise ValueError("max_size must be positive")
        self.max_size = max_size
        self._items = OrderedDict()
        self._lock = threading.Lock()
        self._hits = self._misses = 0

    def set(self, key, value, ttl=None):
        expires = None if ttl is None else time.monotonic() + ttl
        with self._lock:
            self._items[key] = (value, expires)
            self._items.move_to_end(key)
            if len(self._items) > self.max_size:
                self._items.popitem(last=False)

    def get(self, key):
        with self._lock:
            if key in self._items:
                value, expires = self._items[key]
                if expires is None or time.monotonic() < expires:
                    self._items.move_to_end(key)
                    self._hits += 1
                    return value
                del self._items[key]
            self._misses += 1
            return None

    def stats(self):
        with self._lock:
            return {"size": len(self._items), "hits": self._hits, "misses": self._misses,
                    "hit_rate": self._hits / max(1, self._hits + self._misses)}


class L2FileCache:
    """Optional local JSON snapshots. No files are created until set()."""

    def __init__(self, directory):
        self.directory = Path(directory)

    def _path(self, key):
        return self.directory / (hashlib.sha256(key.encode("utf-8")).hexdigest() + ".json")

    def set(self, key, value):
        from ..local_store import write_json
        write_json(self._path(key), {"saved": time.time(), "value": value})

    def get(self, key, max_age=None):
        try:
            row = json.loads(self._path(key).read_text(encoding="utf-8"))
            if max_age is not None and (max_age <= 0 or time.time() - row["saved"] >= max_age):
                return None
            return row["value"]
        except (OSError, KeyError, ValueError, TypeError):
            return None

    def delete(self, key):
        self._path(key).unlink(missing_ok=True)

    def stats(self):
        return {"size": sum(1 for _ in self.directory.glob("*.json"))}


class PerformancePlugin(PerformanceMonitor):
    """Expose monitoring and opt-in caches via the existing plugin contract."""

    def __init__(self):
        super().__init__()
        self.l1_cache = L1MemoryCache()
        self.l2_cache = L2FileCache(Path.home() / ".meshctx" / "cache" / "performance")

    def generate_report(self):
        return {"metrics": self.stats(), "l1_cache": self.l1_cache.stats(),
                "l2_cache": self.l2_cache.stats()}


# ── Legacy alias layer (2026-08-25 004meshctx 审计补齐) ──
# 兼容 _known 映射中声明的旧符号名, 保持 from src.core import X 契约不变
def __getattr__(name):
    if name == "CacheStats":
        return PerformanceMonitor
    if name == "StreamStats":
        return PerformanceMonitor
    raise AttributeError(name)