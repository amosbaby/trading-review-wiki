#!/usr/bin/env bash
# Trading Review Wiki — 一键启动 (macOS)
# 两大部分：1) 依赖安装引导  2) 启动桌面应用
# 直接在 Finder 双击运行，或终端执行 ./start-macos.command
set -uo pipefail
cd "$(dirname "$0")"

# Finder 双击时 PATH 较精简，补上常见 bin 目录
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.cargo/bin:$PATH"

echo "================================================================"
echo " Trading Review Wiki — 一键启动 (macOS)"
echo "================================================================"

fail() { echo; echo "[错误] $1"; echo "按回车键关闭…"; read -r _; exit 1; }

need_brew() {
  if ! command -v brew >/dev/null 2>&1; then
    fail "未检测到 Homebrew，无法自动安装依赖。请先安装 Homebrew：https://brew.sh
然后重新运行本脚本。"
  fi
}

echo
echo "—— 第 1 部分：检查并安装依赖 ——"

# Node.js
if command -v node >/dev/null 2>&1; then
  echo "[OK] Node $(node -v)"
else
  echo "[安装] Node.js（通过 Homebrew）…"; need_brew; brew install node || fail "Node.js 安装失败"
fi

# Rust（Tauri 后端）
if command -v cargo >/dev/null 2>&1; then
  echo "[OK] $(cargo --version)"
else
  echo "[安装] Rust（通过 rustup）…"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y || fail "Rust 安装失败"
  # shellcheck disable=SC1091
  [ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"
fi

# protoc（LanceDB 构建需要）
if command -v protoc >/dev/null 2>&1; then
  echo "[OK] $(protoc --version)"
else
  echo "[安装] protobuf（protoc，通过 Homebrew）…"; need_brew; brew install protobuf || fail "protoc 安装失败"
fi

# Python 3（StockMonitor 行情边车）
PYBIN=""
for c in python3 python; do command -v "$c" >/dev/null 2>&1 && { PYBIN="$c"; break; }; done
if [ -z "$PYBIN" ]; then
  echo "[安装] Python 3（通过 Homebrew）…"; need_brew; brew install python || fail "Python 安装失败"; PYBIN="python3"
else
  echo "[OK] $($PYBIN --version 2>&1)"
fi

# StockMonitor 依赖装进独立 venv，并通过 TRW_STOCKMONITOR_PYTHON 告知 App（隔离、不污染系统）
if [ -f stockmonitor_embedded/requirements.txt ]; then
  VENV="stockmonitor_embedded/.venv"
  [ -d "$VENV" ] || { echo "[配置] 为 StockMonitor 创建 Python venv…"; "$PYBIN" -m venv "$VENV" || fail "创建 venv 失败"; }
  echo "[安装] StockMonitor Python 依赖…"
  "$VENV/bin/python" -m pip install -q --upgrade pip >/dev/null 2>&1 || true
  if "$VENV/bin/python" -m pip install -q -r stockmonitor_embedded/requirements.txt; then
    export TRW_STOCKMONITOR_PYTHON="$PWD/$VENV/bin/python"
    echo "[OK] StockMonitor 依赖就绪"
  else
    echo "[警告] StockMonitor 依赖安装失败 —— Wiki 主功能不受影响，行情功能可能不可用"
  fi
fi

# 前端依赖
if [ -d node_modules ]; then
  echo "[OK] node_modules 已存在"
else
  echo "[安装] 前端依赖（npm install）…"; npm install || fail "npm install 失败"
fi

echo
echo "—— 第 2 部分：启动桌面应用 ——"
echo "运行 npm run tauri dev（首次编译 Rust 较慢，请耐心等待）。"
echo "StockMonitor 行情后端（端口 8186）会由 App 按需自动拉起。"
echo "关闭：在本窗口按 Ctrl+C。"
echo "================================================================"
npm run tauri dev
