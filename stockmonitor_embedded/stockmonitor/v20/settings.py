# -*- coding: utf-8 -*-
"""V20.2.12 local UX, automation, AI and FinFlow settings.

All secrets stay on the local machine.  API keys are never returned in full and
are never embedded into the front-end bundle.  Environment variables override
local secret files when present.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

VERSION = "V20.2.12"

DEFAULT_UI = {
    "mode": "simple",
    "core_pages": [
        ["morning", "盘前"],
        ["dashboard", "盘中"],
        ["portfolio", "自选持仓"],
        ["kline", "专业图表"],
        ["concept_replay", "资金回放"],
        ["ai_review", "AI复盘"],
        ["knowledge", "知识库"],
        ["viewpoints", "观点验证"],
        ["auto_snapshot", "自动快照"],
        ["event_backtest", "\u4e8b\u4ef6\u56de\u6d4b"],
        ["close_review", "收盘复盘"],
        ["closed_loop", "闭环"],
        ["settings", "设置"],
    ],
    "advanced_pages": [
        ["resonance", "多维共振"], ["bucket", "主桶水位"], ["alpha", "Alpha窗口"],
        ["playbook", "操盘手模型"], ["auction", "打板风控"], ["moneybag", "钱袋/形态"],
        ["daily", "日报中心"], ["research", "深研模板"], ["news", "新闻源"],
        ["timing", "K线择时"], ["event_chan", "事件缠论"],
        ["quant_exit", "量化撤退"], ["indicators", "技术指标"], ["flow", "资金/题材"],
        ["risk", "风险闸门"], ["strategy", "量化策略"], ["week_pilot", "一周实盘"],
        ["personal", "个人档案"], ["rules", "规则库"], ["review", "复盘/计划"],
        ["legacy", "旧资产"], ["industry", "产业链"], ["quality", "质量/口径"],
        ["sources", "数据源"], ["crawler", "公开爬虫"], ["signals", "信号记录"],
        ["stock", "搜索结果"], ["diagnostics", "诊断"],
    ],
}

DEFAULT_AUTOMATION = {
    "auto_start_concept_scheduler": True,
    "concept_interval_sec": 300,
    "auto_start_public_crawler": False,
    "morning_time": "09:10",
    "close_time": "15:10",
    "event_backtest_time": "15:25",
    "snapshot_times": ["09:25", "09:35", "10:00", "10:30", "11:30", "14:00", "14:30", "15:00", "15:10", "15:25"],
    "snapshot_task_prefix": "StockMonitor_V20_2_12",
    "task_prefix": "StockMonitorV20_2_12",
}

DEFAULT_AI = {
    "enabled": False,
    "provider": "openai_responses",
    "base_url": "https://api.openai.com/v1",
    "model": "gpt-4.1-mini",
    "temperature": 0.2,
    "timeout_sec": 120,
    "save_external_markdown": True,
    "key_env": "OPENAI_API_KEY",
}

AI_PROVIDER_OPTIONS = [
    {"value": "openai_responses", "label": "OpenAI Responses API", "endpoint": "/responses", "example_base_url": "https://api.openai.com/v1", "example_model": "gpt-4.1-mini"},
    {"value": "openai_compatible_chat", "label": "OpenAI兼容 Chat Completions（DeepSeek/通义/硅基等）", "endpoint": "/chat/completions", "example_base_url": "https://api.deepseek.com", "example_model": "deepseek-v4-pro"},
]

def normalize_ai_provider(provider: str | None, base_url: str | None, model: str | None) -> str:
    p = str(provider or "openai_responses").strip()
    b = str(base_url or "").lower()
    m = str(model or "").lower()
    # DeepSeek and most OpenAI-compatible gateways expose /chat/completions,
    # not the OpenAI /responses endpoint. Auto-correct old V20.2.2 configs
    # where the UI saved only base_url/model but left provider=openai_responses.
    if p == "openai_responses" and ("deepseek" in b or m.startswith("deepseek-") or (b and "api.openai.com" not in b and "openai.azure" not in b)):
        return "openai_compatible_chat"
    if p not in {"openai_responses", "openai_compatible_chat"}:
        return "openai_compatible_chat" if ("deepseek" in b or m.startswith("deepseek-")) else "openai_responses"
    return p

DEFAULT_FIN = {
    "mode": "finflow_first_then_self",
    "enabled": True,
    "finflow_url_template": "https://fin-flow.lingsbot.online/?date={date}",
    "allow_html_probe": True,
    "fallback_to_snapshot_proxy": True,
    "notes_cn": "FinFlow优先；若页面不给可解析JSON/API，则记录诊断并回落到自采公开源/快照代理。",
}


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def config_dir(root: Path) -> Path:
    d = root / "configs" / "local"
    d.mkdir(parents=True, exist_ok=True)
    return d


def secrets_dir(root: Path) -> Path:
    d = root / "configs" / "secrets"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _read(path: Path, default: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if path.exists():
            obj = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
            if isinstance(obj, dict):
                x = dict(default)
                x.update(obj)
                return x
    except Exception:
        pass
    return dict(default)


def _write(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def ux_config(root: Path) -> Dict[str, Any]:
    cfg = _read(config_dir(root) / "ux.local.json", DEFAULT_UI)
    cfg.setdefault("simple_mode_default", True)
    return cfg


def automation_config(root: Path) -> Dict[str, Any]:
    return _read(config_dir(root) / "automation.local.json", DEFAULT_AUTOMATION)


def finflow_config(root: Path) -> Dict[str, Any]:
    return _read(config_dir(root) / "finflow.local.json", DEFAULT_FIN)


def mask_key(key: str | None) -> str:
    if not key:
        return ""
    key = str(key)
    if len(key) <= 10:
        return "***"
    return key[:6] + "..." + key[-4:]


def ai_secret_path(root: Path) -> Path:
    return secrets_dir(root) / "ai_provider.local.json"


def ai_config(root: Path, include_secret: bool = False) -> Dict[str, Any]:
    cfg = _read(config_dir(root) / "ai_provider.local.json", DEFAULT_AI)
    secret = _read(ai_secret_path(root), {})
    env_key = os.environ.get(str(cfg.get("key_env") or "OPENAI_API_KEY")) or os.environ.get("OPENAI_API_KEY")
    api_key = env_key or secret.get("api_key") or ""
    cfg["provider_effective"] = normalize_ai_provider(cfg.get("provider"), cfg.get("base_url"), cfg.get("model"))
    cfg["endpoint_effective"] = "/chat/completions" if cfg["provider_effective"] == "openai_compatible_chat" else "/responses"
    cfg["provider_options"] = AI_PROVIDER_OPTIONS
    cfg["configured"] = bool(api_key)
    cfg["api_key_masked"] = mask_key(api_key)
    cfg["key_source"] = "environment" if env_key else ("local_secret" if secret.get("api_key") else "missing")
    cfg["security_cn"] = "API Key只存本机后端secrets目录或环境变量；前端和接口只显示掩码。DeepSeek/通义/硅基等请选择 OpenAI兼容Chat，不要用OpenAI Responses。"
    if include_secret:
        cfg["api_key"] = api_key
    return cfg


def save_ai_config(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    cfg = ai_config(root, include_secret=False)
    for k in ("enabled", "provider", "base_url", "model", "temperature", "timeout_sec", "save_external_markdown", "key_env"):
        if k in payload:
            cfg[k] = payload[k]
    cfg["provider"] = normalize_ai_provider(cfg.get("provider"), cfg.get("base_url"), cfg.get("model"))
    for k in ("configured", "api_key_masked", "key_source", "security_cn", "api_key", "provider_effective", "endpoint_effective", "provider_options"):
        cfg.pop(k, None)
    _write(config_dir(root) / "ai_provider.local.json", cfg)
    if payload.get("api_key"):
        _write(ai_secret_path(root), {"api_key": str(payload.get("api_key")), "updated_at": now_iso(), "note_cn": "本文件仅保存在本机，不要上传到仓库或发给任何人。"})
    return {"ok": True, "version": VERSION, "ai": ai_config(root, include_secret=False), "message_cn": "AI配置已保存到本机。"}


def save_automation_config(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    cfg = automation_config(root)
    cfg.update({k: v for k, v in payload.items() if k in DEFAULT_AUTOMATION})
    _write(config_dir(root) / "automation.local.json", cfg)
    return {"ok": True, "version": VERSION, "automation": cfg}


def save_finflow_config(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    cfg = finflow_config(root)
    cfg.update({k: v for k, v in payload.items() if k in DEFAULT_FIN})
    _write(config_dir(root) / "finflow.local.json", cfg)
    return {"ok": True, "version": VERSION, "finflow": cfg}


def settings_suite(root: Path) -> Dict[str, Any]:
    return {
        "ok": True,
        "version": VERSION,
        "ux": ux_config(root),
        "automation": automation_config(root),
        "ai": ai_config(root, include_secret=False),
        "finflow": finflow_config(root),
        "recommendation_cn": [
            "默认只显示盘前、盘中、自选持仓、专业图表、资金回放、AI复盘、知识库、观点验证、事件回测、收盘复盘、闭环、设置。",
            "高级研究入口保留但默认隐藏，避免盘中注意力分散。",
            "FinFlow优先尝试；无法解析时自动降级到公开源/快照代理，并写明边界。",
            "AI Token只存本地后端，不在页面回显明文。DeepSeek需使用OpenAI兼容Chat(/chat/completions)，不是OpenAI Responses(/responses)。",
        ],
    }


def _root_cmd(root: Path, args: str) -> str:
    py = sys.executable or "python"
    return f'cmd /c "cd /d {root} && set SM_ROOT={root} && {py} -B -u -m stockmonitor.v20.ai_review_cli {args} --root {root}"'

def _event_cmd(root: Path, args: str) -> str:
    py = sys.executable or "python"
    return f'cmd /c "cd /d {root} && set SM_ROOT={root} && {py} -B -u -m stockmonitor.v20.event_backtest_cli {args} --root {root}"'


def install_windows_tasks(root: Path) -> Dict[str, Any]:
    cfg = automation_config(root)
    if os.name != "nt":
        return {"ok": False, "version": VERSION, "message_cn": "当前不是Windows环境；已保留BAT脚本，实机Windows可一键安装。", "tasks": []}
    prefix = str(cfg.get("task_prefix") or "StockMonitorV20_2_12")
    tasks = [
        (prefix + "_Morning_AI", str(cfg.get("morning_time") or "09:10"), _root_cmd(root, "--kind morning --capture-slice")),
        (prefix + "_Close_AI", str(cfg.get("close_time") or "15:10"), _root_cmd(root, "--kind close --capture-slice --final --commit-signals")),
        (prefix + "_Event_Backtest", str(cfg.get("event_backtest_time") or "15:25"), _event_cmd(root, "--crawl --archive")),
    ]
    results = []
    for name, time_s, cmd in tasks:
        args = ["schtasks", "/Create", "/F", "/SC", "DAILY", "/TN", name, "/TR", cmd, "/ST", time_s]
        try:
            cp = subprocess.run(args, capture_output=True, text=True, timeout=20)
            results.append({"task": name, "ok": cp.returncode == 0, "returncode": cp.returncode, "stdout": cp.stdout[-1000:], "stderr": cp.stderr[-1000:]})
        except Exception as exc:
            results.append({"task": name, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    return {"ok": all(x.get("ok") for x in results), "version": VERSION, "tasks": results, "message_cn": "已尝试安装Windows计划任务：9:10盘前AI、15:10收盘AI、15:25事件回测。"}


def uninstall_windows_tasks(root: Path) -> Dict[str, Any]:
    cfg = automation_config(root)
    prefix = str(cfg.get("task_prefix") or "StockMonitorV20_2_12")
    names = [prefix + "_Morning_AI", prefix + "_Close_AI", prefix + "_Event_Backtest"]
    results = []
    if os.name != "nt":
        return {"ok": False, "version": VERSION, "message_cn": "当前不是Windows环境；实机Windows可一键卸载计划任务。", "tasks": names}
    for name in names:
        try:
            cp = subprocess.run(["schtasks", "/Delete", "/F", "/TN", name], capture_output=True, text=True, timeout=20)
            results.append({"task": name, "ok": cp.returncode == 0, "returncode": cp.returncode, "stdout": cp.stdout[-1000:], "stderr": cp.stderr[-1000:]})
        except Exception as exc:
            results.append({"task": name, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    return {"ok": all(x.get("ok") for x in results), "version": VERSION, "tasks": results, "message_cn": "已尝试卸载StockMonitor计划任务。"}
