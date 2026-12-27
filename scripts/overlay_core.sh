#!/usr/bin/env bash
# 闭源核心叠加器 — 三平台 CI 共用 (build-linux/macos 调用的 bash 版; windows 有同逻辑 pwsh 版)
#
# 修复(2026-08-24, 006 Mac): 私有 meshctx-core 是「真身模块 + 全量镜像」, 旧逻辑用 tar 整体覆盖
# src/core/, 导致私有仓里陈旧的 auth_v2.py 覆盖公开仓已修复版本 → 发布包认证默认开启且无密码,
# /api/* 全 401, UI 聊天/保存 token 不可用 (CLI 正常)。本脚本只叠加:
#   ① 公开仓缺失的闭源独有模块 (desktop_tool / lsp_tool / mcp_gateway / obs_integration /
#      patch_generator / ppt_generator / spreadsheet_tool 等护城河)
#   ② 公开仓为 stub 的文件 (crypto / sandbox / kernel / heartbeat 等, 需私有真身)
# 公开仓真实实现 (auth_v2 / cognitive_loop / brain_* 等) 一律保留开源版本, 不被私有镜像覆盖。
set -euo pipefail

CORE_SRC="${1:-/tmp/meshctx-core/src/core}"
exec python3 scripts/overlay_core.py "$CORE_SRC"
