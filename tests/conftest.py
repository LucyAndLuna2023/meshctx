"""conftest: 全局conftest，统一跳过Playwright测试如果浏览器未安装。"""
import os

# 统一禁用 API 认证——测试面向功能验证，认证在 auth_v2 单测单独覆盖。
# 否则 /api/chat/stream、/projects 等未带 Bearer 的测试在裸跑环境 401。
os.environ.setdefault("MESHCTX_AUTH_DISABLED", "1")

import pytest

# 检查Chromium是否可用
_chromium_ok = True
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        _chromium_ok = os.path.isfile(p.chromium.executable_path)
except Exception:
    _chromium_ok = False

if not _chromium_ok and os.environ.get("MESHCTX_REQUIRE_BROWSER") == "1":
    raise pytest.UsageError("Chromium is required for this run")

# ── meshctx 开源/闭源拆分 (2026-08-08) ─────────────────────────────
# 公开仓库中 33 个核心模块是接口 stub (实现位于私有仓库 meshctx-core)。
# 依赖这些核心实现的测试在 stub 模式下自动 skip；安装 meshctx-core 后自动恢复。
_MESHCTX_CORE_STUB = False
try:
    from src.core import heartbeat
    # 直接检查函数源码: stub 函数的 body 是 raise NotImplementedError
    import inspect as _inspect
    _src = _inspect.getsource(heartbeat.heartbeat_start)
    _MESHCTX_CORE_STUB = "NotImplementedError" in _src
except Exception:
    _MESHCTX_CORE_STUB = True

_CORE_MODULE_HINTS = (
    "agent_swarm", "agent_loop", "kernel", "super_brain", "sandbox",
    "memory_v2", "metacognition", "autonomous_engine", "unified_loop",
    "multi_agent", "team", "watchdog", "heartbeat", "health_monitor",
    "self_modify", "summon_engine", "session_resume", "session_archiver",
    "backup_vault", "credential_pool", "crypto", "secret_scanner",
    "gateway_connectors", "learn_loop", "memory_hierarchy", "approval",
    "action_gate", "agent_governance", "auto_healer", "brain_validator",
    "cognitive_health", "healer", "sdb_framework",
    # ── 测试文件名级精确匹配 (v2026-08-15: 文件名与模块名不一致, 需精确短名) ──
    "v46_sdb", "v68_backup", "v32_secret", "v59_health",
    "v30_cognitive_learn", "smoke_v31153", "v39_gateway",
    "v1_integration", "TestAutonomousEngine",
)

# stub 模式下忽略依赖闭源核心实现的测试文件 (import 之前拦截, 防止 NotImplementedError)
import glob as _glob
if _MESHCTX_CORE_STUB:
    collect_ignore = [
        p for p in _glob.glob("tests/test_*.py")
        if any(h in p for h in _CORE_MODULE_HINTS)
    ]

def pytest_collection_modifyitems(items):
    """在收集阶段，所有带 ui 标记的测试如果浏览器不可用就跳过。"""
    for item in items:
        if item.get_closest_marker("ui"):
            if not _chromium_ok:
                item.add_marker(
                    pytest.mark.skip(reason="Playwright Chromium not installed")
                )
        # stub 模式下跳过依赖闭源核心实现的测试
        if _MESHCTX_CORE_STUB and any(h in item.nodeid for h in _CORE_MODULE_HINTS):
            item.add_marker(
                pytest.mark.skip(
                    reason="需要 meshctx-core (私有仓库) 完整实现 — 公开仓库为接口 stub"
                )
            )


def _clear_rate_limits():
    """清空全局限流器状态（防 DDoS 特性在批量测试中产生 429 噪音）。"""
    import sys
    if "src.main" in sys.modules:
        try:
            from src import main
            main._rate_limits.clear()
            main._suspicious_ips.clear()
        except Exception:
            pass


@pytest.fixture(autouse=True)
def _test_client_is_loopback(monkeypatch):
    """codex P2-3 适配: TestClient 主机 (testclient) 非回环, 而测试语义=本机用户 —
    默认按回环放行; 专测远程拒绝的用例自行 monkeypatch _is_loopback_client=False."""
    try:
        import src.core.auth_v2 as _av
        if not hasattr(_av, "__real_is_loopback_client"):
            _av.__real_is_loopback_client = _av._is_loopback_client  # 存真身供单测引用
        monkeypatch.setattr(_av, "_is_loopback_client", lambda request: True, raising=False)
    except Exception:
        pass


@pytest.fixture(autouse=True)
def _reset_global_state():
    """每个测试前后重置全局单例，防止测试间状态污染。

    Python 3.14兼容: 使用 sys.modules 检查模块是否已加载，
    避免强制导入 src.main 等重型模块导致 MemoryError（#13048）。
    """
    _clear_rate_limits()
    yield
    import sys
    # 重置 kernel 全局实例
    if "src.core.kernel" in sys.modules:
        try:
            from src.core.kernel import Kernel
            Kernel._instance = None
        except Exception:
            pass
    # 重置 notification_hub
    if "src.core" in sys.modules:
        try:
            from src.core import notification_hub
            notification_hub._global_notification_hub = None
        except Exception:
            pass
    # 重置 healer
    if "src.core.healer" in sys.modules:
        try:
            from src.core.healer import AUTO_HEALER
            AUTO_HEALER._instance = None
        except Exception:
            pass
    # 重置 self_evolution singleton (v3.131.1: 防测试间经验/洞见状态泄漏)
    if "src.core.self_evolution" in sys.modules:
        try:
            from src.core.self_evolution import get_self_evolution
            import src.core.self_evolution as _se_mod
            _se_mod._loop = None  # 002meshctx P3 (32fe444a): 单例整体置空, 防跨测试路径/句柄串接
        except Exception:
            pass
    _clear_rate_limits()


# 002meshctx P3-E: 集群守门对宿主 env 免疫 (同壳 export 即红的测试卫生问题)
import os as _os
for _v in ("MESHCTX_CLUSTER_MACHINE_ID", "MESHCTX_CLUSTER_AGENT",
           "MESHCTX_CLUSTER_PROJECT"):
    _os.environ.pop(_v, None)
