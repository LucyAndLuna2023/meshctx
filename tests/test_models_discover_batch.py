# -*- coding: utf-8 -*-
"""v3.133.0 守门 — 手输 base_url+key 获取模型 + 批量加入 (用户需求)."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import os
os.environ.setdefault("MESHCTX_AUTH_DISABLED", "1")
os.environ["MESHCTX_ALLOW_PRIVATE"] = "1"
from src.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))  # get_data_dir 硬编码 Path.home() → HOME 是唯一隔离点
    monkeypatch.setenv("MESHCTX_HOME", str(tmp_path))
    # registry 热刷新隔离
    import src.model_registry as mr
    monkeypatch.setattr(mr, "_registry", None, raising=False)
    with TestClient(app) as c:
        yield c


def test_discover_requires_base_url(client):
    r = client.post("/api/models/discover", json={"api_key": "k"})
    assert r.status_code == 400


def test_discover_rejects_bad_scheme(client):
    r = client.post("/api/models/discover", json={"base_url": "ftp://x", "api_key": "k"})
    assert r.status_code == 400


def test_discover_private_guard_and_override(client, monkeypatch):
    monkeypatch.delenv("MESHCTX_ALLOW_PRIVATE", raising=False)
    r = client.post("/api/models/discover", json={"base_url": "http://10.0.0.5/v1"})
    assert r.status_code == 400  # 默认拦内网
    monkeypatch.setenv("MESHCTX_ALLOW_PRIVATE", "1")
    r2 = client.post("/api/models/discover", json={"base_url": "http://127.0.0.1:1/v1"})
    assert r2.status_code in (502, 200)  # 放开后可尝试 (连不上 502)


def test_batch_add_and_persist(client, tmp_path):
    body = {"provider": "oneapi", "base_url": "https://gw.example/v1",
            "api_key": "sk-test", "model_ids": ["qwen-max", "glm-4.6", "deepseek-v3"]}
    r = client.post("/api/models/batch", json=body)
    assert r.status_code == 200
    d = r.json()
    assert d["count"] == 3
    assert d["added"] == ["oneapi:qwen-max", "oneapi:glm-4.6", "oneapi:deepseek-v3"]
    # 落盘断言 (tmp MESHCTX_HOME config.yaml)
    import yaml
    cfg = yaml.safe_load(open(Path(tmp_path) / ".meshctx" / "config.yaml"))
    assert "oneapi:qwen-max" in cfg["models"]["entries"]
    assert cfg["models"]["entries"]["oneapi:qwen-max"]["base_url"] == "https://gw.example/v1"
    assert cfg["models"]["default"] == "oneapi:qwen-max"  # 首个自动默认


def test_batch_dedup_and_limit(client, tmp_path):
    body = {"provider": "oneapi", "base_url": "https://gw.example/v1",
            "model_ids": ["dup-model"]}
    assert client.post("/api/models/batch", json=body).json()["count"] == 1
    r = client.post("/api/models/batch", json=body)  # 重复 → skipped
    d = r.json()
    assert d["count"] == 0 and d["skipped"] == ["oneapi:dup-model"]
    r2 = client.post("/api/models/batch", json={"provider": "p", "model_ids": ["x"] * 201})
    assert r2.status_code == 400


# ── v3.133.1 守门 (002zcode 审计: SSRF 解析级判定 / 禁明文回退 / 模板转义) ──

def test_batch_encrypt_failure_never_plaintext(client, tmp_path, monkeypatch):
    """加密失败必须计入 failed, 严禁静默把明文 key 写进 config.yaml"""
    import yaml
    def _boom(k):
        raise RuntimeError("no master key")
    monkeypatch.setattr("src.core.crypto.encrypt_key", _boom)
    r = client.post("/api/models/batch", json={
        "provider": "oneapi", "base_url": "https://gw.example/v1",
        "api_key": "sk-PLAINTEXT-SECRET", "model_ids": ["m-enc-fail"]})
    assert r.status_code == 200
    d = r.json()
    assert d["count"] == 0 and d["added"] == []
    assert d["failed"] and d["failed"][0]["model"] == "oneapi:m-enc-fail"
    cfg_path = Path(tmp_path) / ".meshctx" / "config.yaml"
    if cfg_path.exists():
        cfg = yaml.safe_load(open(cfg_path)) or {}
        entries = (cfg.get("models") or {}).get("entries") or {}
        assert "oneapi:m-enc-fail" not in entries          # 条目未写入
        assert "sk-PLAINTEXT-SECRET" not in open(cfg_path).read()  # 明文未落盘


def test_discover_blocks_ipv6_private_and_v4mapped(client, monkeypatch):
    """字符串正则绕过面封堵: IPv6 ULA / v4-mapped 内网默认拦截"""
    monkeypatch.delenv("MESHCTX_ALLOW_PRIVATE", raising=False)
    for url in ("http://[fd00::1]/v1", "http://[::ffff:10.0.0.5]/v1",
                "http://169.254.169.254/v1", "http://192.168.1.10/v1"):
        r = client.post("/api/models/discover", json={"base_url": url})
        assert r.status_code == 400, f"{url} 未拦截"


def test_discover_loopback_carveout_preserved(client, monkeypatch):
    """行为保持: loopback (本机 Ollama) 默认放行 — 解析级判定不改变 carve-out"""
    monkeypatch.delenv("MESHCTX_ALLOW_PRIVATE", raising=False)
    r = client.post("/api/models/discover", json={"base_url": "http://127.0.0.1:1/v1"})
    assert r.status_code in (200, 502)  # 不被 400 拦截, 仅连接失败 502


def test_setup_discover_list_escapes_html():
    """模板静态门禁: 远端 model id 注入 innerHTML 前必须经 escDisc 转义 (防 XSS)"""
    html = Path(__file__).resolve().parent.parent / "templates" / "setup.html"
    src = html.read_text(encoding="utf-8")
    assert "function escDisc(" in src, "缺少 escDisc 转义助手"
    assert src.count("escDisc(mid)") >= 2, "renderDiscoverList 未对 mid 转义 (属性+文本两处)"
    assert "value=\"' + mid + '" not in src, "仍存在未转义的 mid 拼接"


def test_sma_endpoint_no_nameerror_both_paths(client, monkeypatch):
    """002codex 984b8b6e P1 守门: /api/chat/sma 带/不带 model 均不得 NameError 500.

    依赖注入: monkeypatch registry client.chat 返回固定内容 (零网络).
    """
    import src.model_registry as mr

    class FakeClient:
        def chat(self, msgs, max_tokens=1024, **kw):
            return {"content": '{"result": "ok"}', "tokens": 10}

    class FakeReg:
        _entries = {"ollama:qwen3": {"provider": "ollama"}}
        _default = "ollama:qwen3"
        def get(self, mid=None):
            return FakeClient()

    # 错靶修复 (004zcode v3.133.2 审计): 端点内是函数内局部导入
    # `from src.model_registry import get_registry` — patch 必须打到真实导入源,
    # 否则 Fake 不生效, 单测会打真注册表+真本机模型服务 (环境相关挂起/失败)。
    monkeypatch.setattr("src.model_registry.get_registry", lambda: FakeReg())
    r1 = client.post("/api/chat/sma",
                     json={"message": '输出 json: {"a":1}',
                           "model": "ollama:qwen3",
                           "checks": ["json"]})
    d1 = r1.json()
    assert "content" in d1
    # 不带 model (级联解析路径)
    r2 = client.post("/api/chat/sma", json={"message": "总结一下", "checks": []})
    assert r2.status_code != 500, f"500=NameError 未修: {r2.text[:200]}"


# ═══ v3.136.20 一键自动发现 (对标 harness) — 行为级守门 ═══
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class _FakeGateway(BaseHTTPRequestHandler):
    """最小 OpenAI 兼容 /models 服务 — 真实 socket, 不 mock httpx。"""
    def do_GET(self):  # noqa: N802
        body = json.dumps({"data": [{"id": "glm-5.3"}, {"id": "glm-5.3-flash"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # 静音
        pass


@pytest.fixture()
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _FakeGateway)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{srv.server_port}/v1"
    monkeypatch.setenv("MESHCTX_GATEWAY_URL", url)
    monkeypatch.setenv("MESHCTX_GATEWAY_KEY", "sk-fake-not-a-real-key")
    monkeypatch.setenv("MESHCTX_OLLAMA_HOST", "127.0.0.1")
    yield url
    srv.shutdown()


def test_autodiscover_returns_gateway_models(client, gateway):
    """真实请求打到真实 socket — 断言模型列表被枚举出来 (不是字符串断言)。"""
    r = client.post("/api/models/autodiscover")
    assert r.status_code == 200
    d = r.json()
    assert "providers" in d and "ollama_found" in d
    gw = [p for p in d["providers"] if p["provider"] == "gateway"]
    assert gw, f"gateway 源未出现: {json.dumps(d, ensure_ascii=False)[:300]}"
    assert gw[0]["models"] == ["glm-5.3", "glm-5.3-flash"]
    assert gw[0]["base_url"] == gateway
    assert gw[0]["key_required"] is True


def test_autodiscover_survives_dead_sources(client, monkeypatch):
    """网关/Ollama 都不可达时不得 500 — 三路 gather 单源失败必须静默降级。"""
    monkeypatch.setenv("MESHCTX_GATEWAY_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("MESHCTX_OLLAMA_HOST", "127.0.0.1")
    r = client.post("/api/models/autodiscover")
    assert r.status_code == 200
    d = r.json()
    assert isinstance(d.get("providers"), list)


def test_autodiscover_then_batch_end_to_end(client, gateway, tmp_path):
    """UI 一键流: 发现 → 勾选 → 批量写入 → 配置落盘可读。"""
    d = client.post("/api/models/autodiscover").json()
    gw = next(p for p in d["providers"] if p["provider"] == "gateway")
    ids = [f"zhipu:{m}" for m in gw["models"]]
    r = client.post("/api/models/batch",
                    json={"provider": "zhipu", "base_url": gw["base_url"], "model_ids": ids})
    assert r.status_code == 200, r.text[:200]
    assert r.json()["count"] == 2
    import yaml
    cfg = yaml.safe_load(open(Path(tmp_path) / ".meshctx" / "config.yaml"))
    assert set(ids) <= set(cfg["models"]["entries"])
    for mid in ids:
        assert cfg["models"]["entries"][mid]["base_url"] == gateway


def test_autodiscover_no_plaintext_key_leak(client, gateway, tmp_path):
    """网关 key 只能以 enc: 落盘, 绝不明文 (护城河 + 泄露事故防线)。"""
    d = client.post("/api/models/autodiscover").json()
    gw = next(p for p in d["providers"] if p["provider"] == "gateway")
    client.post("/api/models/batch",
                json={"provider": "zhipu", "base_url": gw["base_url"],
                      "api_key": "sk-fake-not-a-real-key", "model_ids": ["zhipu:glm-5.3"]})
    raw = (Path(tmp_path) / ".meshctx" / "config.yaml").read_text()
    assert "sk-fake-not-a-real-key" not in raw, "明文 key 落盘!"


# ═══ v3.137.0 setup 页 provider 分组渲染守门 (行为级: 真渲染输出) ═══
def test_setup_page_provider_grouping_rendered(client):
    """/ui/setup 必须含分组逻辑 (providerGroups/toggleGroup), 且旧平铺截断逻辑已移除。"""
    r = client.get("/ui/setup")
    assert r.status_code == 200
    html = r.text
    for probe in ("providerGroups", "toggleGroup", "COLLAPSE", "hub_grp_default", "hub_grp_ready"):
        assert probe in html, f"分组渲染缺 {probe}"
    # 旧平铺逻辑 (usable 平铺 + rest.slice(0,8) 截断) 不应再出现
    assert "rest.slice(0, 8)" not in html, "旧平铺截断逻辑仍在"
