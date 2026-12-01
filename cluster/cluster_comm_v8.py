#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""meshctx 集群通讯 v8 客户端 SDK (CLUSTER-COMM-V8)
规范: CLUSTER-COMM-V8-STANDARD v0.2 · 线缆格式与 hermes v8 网关
(~/.hermes/scripts/v8/hub_gateway.py) 字节级兼容。

F7 交付范围 (deepseek 审计 2026-12-01: 发送/接收/收端验签):
  1. 发送  send_dm()  — 6 必填信封 + v=v8 + HMAC-SHA256 签名 →
     单键 LPUSH+PUBLISH hub:inbox:{to} + projbox 投影 (与网关 put_envelope 同构)
  2. 接收  fetch()    — 只读本 project 的 hub:v8:projbox:{project} 投影
     (键空间与 Redis ACL 租户账号 hub_tenant_{project} 精确对齐, 纵深防御第二道)
  3. 收端验签 verify_envelope() — canonical 复算; 混合形 (有v无sig/无v有sig)
     一律拒 (V8VerifyError); 仅 无v+无sig 识别为 legacy (v7 兼容读)
  4. snapshot() — admin-only 全域视图 (projects 含 '*' 才可用)

身份 (沿 v7 约定): MESHCTX_CLUSTER_MACHINE / MESHCTX_CLUSTER_PROFILE /
MESHCTX_CLUSTER_PROJECT 环境变量覆盖, 默认 004 / zcode / meshctx。
凭据: ~/.meshctx/hub_env.json (0600) — host/port/password/v8_hmac_key, 源码零凭据。
token: env MESHCTX_V8_TOKEN > hub_env.json:v8_token > ~/.meshctx/v8_token_{profile}.txt。

Edition 集成点: 团队版($9)/企业版($29) 中台打包引用本模块
(团队=单租户 send/fetch, 企业=多租户 + snapshot + 审计导出)。

自检: python3 cluster_comm_v8.py selftest          # 离线密码学自检, 不触 Redis
      python3 cluster_comm_v8.py selftest --live   # 影子前缀真 Redis 收发回环, 自清理
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

ENVELOPE_MIN_FIELDS = ("to", "to_profile", "project_id", "from", "from_profile", "msg_id")
IDX_PROJECTS = "hub:v8:index:projects"
IDX_PROFILES = "hub:v8:index:profiles"
IDX_MACHINE_PROFILES = "hub:v8:index:machine_profiles"
PROJBOX_PREFIX = "hub:v8:projbox:"
DEFAULT_ENV_PATH = os.path.expanduser("~/.meshctx/hub_env.json")


class V8VerifyError(Exception):
    """收端验签失败: 混合形 / 坏签 / 被篡改。捕获方应隔离该信封并告警, 绝不静默吞掉。"""


class V8ConfigError(Exception):
    """配置缺失: env 文件 / hmac key / token。fail-closed, 不做任何降级猜测。"""


# ---------- 配置 (0600 env 文件, 源码零凭据) ----------

def load_env(env_path: Optional[str] = None) -> Dict[str, Any]:
    path = env_path or DEFAULT_ENV_PATH
    try:
        with open(path, "r", encoding="utf-8") as f:
            env = json.load(f)
    except OSError as e:
        raise V8ConfigError(f"env 文件不可读: {path} ({e})")
    except ValueError as e:
        raise V8ConfigError(f"env 文件非 JSON: {path} ({e})")
    if not env.get("v8_hmac_key"):
        raise V8ConfigError(f"{path} 缺 v8_hmac_key — v8 通道未初始化")
    return env


def load_token(profile: str = "", env: Optional[Dict[str, Any]] = None,
               env_path: Optional[str] = None) -> str:
    """token 解析优先级: env MESHCTX_V8_TOKEN > hub_env.json:v8_token >
    ~/.meshctx/v8_token_{profile}.txt (0600 分发文件)。全空 → V8ConfigError。"""
    tok = os.environ.get("MESHCTX_V8_TOKEN", "")
    if not tok:
        env = env if env is not None else load_env(env_path)
        tok = env.get("v8_token", "")
    if not tok:
        p = profile or os.environ.get("MESHCTX_CLUSTER_PROFILE", "zcode")
        tf = os.path.expanduser(f"~/.meshctx/v8_token_{p}.txt")
        try:
            with open(tf, "r", encoding="utf-8") as f:
                tok = f.read().strip()
        except OSError:
            tok = ""
    if not tok:
        raise V8ConfigError("无 v8 token (MESHCTX_V8_TOKEN / hub_env.json:v8_token / "
                            f"~/.meshctx/v8_token_{profile or 'zcode'}.txt 均空)")
    return tok


def cluster_identity() -> Dict[str, str]:
    """沿 v7: MESHCTX_CLUSTER_* 环境变量覆盖, 默认 004/zcode/meshctx"""
    return {
        "mid": os.environ.get("MESHCTX_CLUSTER_MACHINE", "004"),
        "profile": os.environ.get("MESHCTX_CLUSTER_PROFILE", "zcode"),
        "project": os.environ.get("MESHCTX_CLUSTER_PROJECT", "meshctx"),
    }


# ---------- 信封: canonical / 签名 / 收端验签 ----------

def canonical(envelope: Dict[str, Any]) -> str:
    """除 sig 外规范化 JSON (sort_keys + 紧凑分隔符) — 与网关 _verify_sig 逐字节一致"""
    body = {k: v for k, v in envelope.items() if k != "sig"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sign_envelope(envelope: Dict[str, Any], hmac_key: str) -> Dict[str, Any]:
    """返回带 sig + v=v8 的新信封 (不修改入参)"""
    signed = dict(envelope)
    signed["v"] = "v8"
    signed["sig"] = hmac.new(hmac_key.encode("utf-8"),
                             canonical(signed).encode("utf-8"),
                             hashlib.sha256).hexdigest()
    return signed


def verify_envelope(envelope: Dict[str, Any], hmac_key: str) -> str:
    """收端验签 (与网关混合形语义一致):
    返回 "v8" (验签通过) 或 "legacy" (无v+无sig, v7 兼容形态);
    混合形 (有v无sig / 无v有sig) 或坏签 → V8VerifyError。"""
    v = envelope.get("v", "")
    sig = envelope.get("sig", "")
    if not v and not sig:
        return "legacy"
    if not v or not sig:
        raise V8VerifyError(f"mixed-form envelope v={bool(v)} sig={bool(sig)} "
                            f"msg_id={envelope.get('msg_id', '')}")
    want = hmac.new(hmac_key.encode("utf-8"), canonical(envelope).encode("utf-8"),
                    hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, sig):
        raise V8VerifyError(f"sig mismatch msg_id={envelope.get('msg_id', '')}")
    return "v8"


def envelope_valid(envelope: Dict[str, Any]) -> bool:
    """6 必填字段非空 (v7 同名函数的 v8 版)"""
    return all(envelope.get(f) for f in ENVELOPE_MIN_FIELDS)


def build_envelope(message: str, to: str, to_profile: str,
                   project_id: str = "", from_profile: str = "",
                   from_mid: str = "", reply_channel: str = "",
                   **extra: Any) -> Dict[str, Any]:
    """构造 6 必填信封 + message/timestamp; 身份缺省取 cluster_identity()"""
    ident = cluster_identity()
    env: Dict[str, Any] = {
        "to": to,
        "to_profile": to_profile,
        "project_id": project_id or ident["project"],
        "from": from_mid or ident["mid"],
        "from_profile": from_profile or ident["profile"],
        "msg_id": f"v8-{uuid.uuid4().hex}",
        "message": message,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if reply_channel:
        env["reply_channel"] = reply_channel
    env.update(extra)
    if not envelope_valid(env):
        raise V8ConfigError(f"信封缺必填字段: "
                            f"{[f for f in ENVELOPE_MIN_FIELDS if not env.get(f)]}")
    return env


# ---------- Redis 连接 (可选依赖, 沿 v7 优雅降级约定) ----------

def get_redis(env: Optional[Dict[str, Any]] = None, env_path: Optional[str] = None):
    try:
        import redis  # noqa: 延迟导入, 模块级零副作用
    except ImportError:
        raise V8ConfigError("redis-py 未安装: pip install redis")
    env = env if env is not None else load_env(env_path)
    r = redis.Redis(host=env["host"], port=int(env.get("port", 6379)),
                    password=env["password"], db=0,
                    socket_keepalive=True, health_check_interval=30,
                    decode_responses=True)
    r.ping()
    return r


# ---------- V8 客户端 ----------

class V8Client:
    """v8 通道客户端: 发送 (签名+单键投递) / 接收 (projbox 只读+收端验签)。
    route_prefix: 生产 ""; 影子/自测 "hub:v8:selftest:" (投递物理隔离现网)。"""

    def __init__(self, env_path: Optional[str] = None, route_prefix: str = "",
                 hmac_key: str = "", redis_conn=None):
        self.env = load_env(env_path)
        self.env_path = env_path
        self.route_prefix = route_prefix
        self.hmac_key = hmac_key or self.env["v8_hmac_key"]
        self.r = redis_conn if redis_conn is not None else get_redis(self.env)

    # ---- 发送 ----
    def send_dm(self, message: str, to: str, to_profile: str,
                project_id: str = "", from_profile: str = "",
                reply_channel: str = "", token: str = "", **extra: Any) -> Dict[str, Any]:
        """签名 + 单键投递 hub:inbox:{to} + projbox 投影。返回 {ok, route, msg_id}。"""
        env = build_envelope(message, to, to_profile, project_id=project_id,
                             from_profile=from_profile, reply_channel=reply_channel,
                             **extra)
        signed = sign_envelope(env, self.hmac_key)
        route = f"{self.route_prefix}hub:inbox:{signed['to']}"
        projbox = f"{self.route_prefix}{PROJBOX_PREFIX}{signed['project_id']}"
        payload = json.dumps(signed, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        pipe = self.r.pipeline()
        pipe.lpush(route, payload)
        pipe.publish(route, payload)
        pipe.lpush(projbox, payload)
        pipe.ltrim(projbox, 0, 999)   # 与网关 AUDIT_KEEP 同深
        pipe.execute()
        return {"ok": True, "route": route, "msg_id": signed["msg_id"],
                "project": signed["project_id"]}

    # ---- 接收 (收端验签) ----
    def fetch(self, project: str = "", count: int = 50, verify: bool = True,
              token: str = "") -> Dict[str, Any]:
        """读本 project 的 projbox 投影。verify=True 时逐封验签:
        坏签/混合形信封隔离进 quarantined (带原因), 绝不混入正常结果。
        权限边界: 直读本键空间要求持有 hub_tenant_{project} ACL 账号或 admin 凭据
        (纵深防御第二道, 见 CLUSTER-COMM-V8-STANDARD §11)。"""
        project = project or cluster_identity()["project"]
        key = f"{self.route_prefix}{PROJBOX_PREFIX}{project}"
        ok_items: List[Dict[str, Any]] = []
        quarantined: List[Dict[str, Any]] = []
        legacy_count = 0
        for raw in self.r.lrange(key, 0, count - 1):
            try:
                item = json.loads(raw)
            except ValueError:
                quarantined.append({"raw": str(raw)[:120], "reason": "non-json"})
                continue
            if not verify:
                ok_items.append(item)
                continue
            try:
                kind = verify_envelope(item, self.hmac_key)
            except V8VerifyError as e:
                quarantined.append({"msg_id": item.get("msg_id", ""), "reason": str(e)})
                continue
            if kind == "legacy":
                legacy_count += 1
            ok_items.append(item)
        return {"ok": True, "project": project, "count": len(ok_items),
                "legacy_count": legacy_count, "quarantined": quarantined,
                "items": ok_items}

    # ---- admin 全域视图 ----
    def snapshot(self, recent_n: int = 20) -> Dict[str, Any]:
        """admin-only (projects 含 '*')。租户凭据调用由调用方自行约束 —
        本方法无网关侧鉴权, 生产暴露面 = Redis ACL (admin 键空间只对 admin 账号可见)。"""
        projects: Dict[str, Any] = {}
        for field, raw in self.r.hgetall(IDX_PROJECTS).items():
            pj = json.loads(raw)
            projects[field] = {"members": pj.get("members", []),
                               "machines": pj.get("machines", []),
                               "inbox_len": {m: int(self.r.llen(f"hub:inbox:{m}"))
                                             for m in pj.get("machines", [])}}
        profiles: Dict[str, Any] = {}
        for field, raw in self.r.hgetall(IDX_PROFILES).items():
            pj = json.loads(raw)
            profiles[field] = {"mid": pj.get("mid"), "projects": pj.get("projects", []),
                               "heartbeat": self.r.hget("hub:workers", field)}
        return {"ok": True, "generated_at": int(time.time()),
                "identity": cluster_identity(), "projects": projects,
                "profiles": profiles}


# ---------- 自检 (离线密码学, 不触 Redis) ----------

def selftest(live: bool = False) -> int:
    ok = True

    def check(label: str, cond: bool, evidence: str = "") -> None:
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'} [{label}]{(' ' + evidence) if evidence else ''}")
        if not cond:
            ok = False

    key = "selftest-hmac-key"
    env = build_envelope("hello", "002", "admin", project_id="quant",
                         from_profile="zcode", from_mid="004")
    check("6必填齐", envelope_valid(env))
    signed = sign_envelope(env, key)
    check("sign→verify=v8", verify_envelope(signed, key) == "v8")
    tam = dict(signed); tam["message"] = "tampered"
    try:
        verify_envelope(tam, key); check("改message拒绝", False)
    except V8VerifyError:
        check("改message拒绝", True)
    mv = dict(env); mv["v"] = "v8"   # 有v无sig
    try:
        verify_envelope(mv, key); check("混合形(v无sig)拒绝", False)
    except V8VerifyError:
        check("混合形(v无sig)拒绝", True)
    ms = dict(env); ms["sig"] = "de" * 32   # 无v有sig
    try:
        verify_envelope(ms, key); check("混合形(sig无v)拒绝", False)
    except V8VerifyError:
        check("混合形(sig无v)拒绝", True)
    check("legacy形识别", verify_envelope({k: v for k, v in env.items()}, key) == "legacy")
    c1 = canonical(env); c2 = canonical(dict(reversed(list(env.items()))))
    check("canonical键序无关", c1 == c2)

    if live:
        print("== --live 影子回环 (hub:v8:selftest:* 真实Redis, 自清理) ==")
        r = get_redis()
        PFX = "hub:v8:selftest:"
        stale = [k for k in r.scan_iter(match=PFX + "*")]
        if stale:
            r.delete(*stale)
        c = V8Client(route_prefix=PFX, redis_conn=r)
        sent = c.send_dm("live-roundtrip", "004", "admin", project_id="selftest",
                         from_profile="zcode")
        got = c.fetch("selftest", verify=True)
        hit = [i for i in got["items"] if i["msg_id"] == sent["msg_id"]]
        check("live 发送→fetch 回环", bool(hit), f"msg_id={sent['msg_id']}")
        check("live 收端验签全过", not got["quarantined"])
        # 坏信封注入 → 隔离
        bad = dict(env); bad["msg_id"] = "v8-bad inject"; bad["sig"] = "ff" * 32
        r.lpush(f"{PFX}{PROJBOX_PREFIX}selftest", json.dumps(bad))
        got2 = c.fetch("selftest", verify=True)
        check("live 坏签隔离", len(got2["quarantined"]) == 1
              and got2["quarantined"][0]["msg_id"] == "v8-bad inject",
              str(got2["quarantined"])[:80])
        stale = [k for k in r.scan_iter(match=PFX + "*")]
        if stale:
            r.delete(*stale)
        check("影子键清理", not list(r.scan_iter(match=PFX + "*")))

    print("=" * 40)
    print("ALL PASS ✅" if ok else "HAS FAILURES ❌")
    return 0 if ok else 1


# ---------- CLI ----------

def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] == "selftest":
        return selftest(live="--live" in argv)
    if argv[0] == "send":
        # send <to> <to_profile> [project] <message...>
        if len(argv) < 4:
            print("usage: cluster_comm_v8.py send <to_mid> <to_profile> [project] <message...>")
            return 2
        to, to_profile = argv[1], argv[2]
        rest = argv[3:]
        if len(rest) > 1:
            project, message = rest[0], " ".join(rest[1:])
        else:
            project, message = "", rest[0]
        c = V8Client()
        res = c.send_dm(message, to, to_profile, project_id=project)
        print(json.dumps(res, ensure_ascii=False))
        return 0
    if argv[0] == "fetch":
        project = argv[1] if len(argv) > 1 else ""
        c = V8Client()
        print(json.dumps(c.fetch(project), ensure_ascii=False, indent=1))
        return 0
    if argv[0] == "verify":
        env = json.loads(sys.stdin.read())
        try:
            print(verify_envelope(env, load_env()["v8_hmac_key"]))
            return 0
        except V8VerifyError as e:
            print(f"REJECTED: {e}")
            return 1
    print("usage: cluster_comm_v8.py [selftest [--live] | send | fetch | verify]")
    return 2


if __name__ == "__main__":
    sys.exit(main())
