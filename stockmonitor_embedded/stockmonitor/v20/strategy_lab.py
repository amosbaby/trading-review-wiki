# -*- coding: utf-8 -*-
"""V20 strategy lab: signal registry, current-factor tests and safe backtest scaffold."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .data_store import append_jsonl, money, num, read_json
from .feature_engine import row_brief

VERSION = "V20.2.12"


def now() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _history_files(root: Path) -> List[Path]:
    paths: List[Path] = []
    for base in [root / "data" / "market_history", root / "stockmonitor_runtime" / "v20" / "history"]:
        if base.exists():
            paths.extend(base.glob("*.json"))
    return sorted(set(paths), key=lambda p: p.name)


def _extract_rows(obj: Any) -> List[Dict[str, Any]]:
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in ("rows", "items", "data", "full_market"):
            if isinstance(obj.get(k), list):
                return [x for x in obj.get(k) if isinstance(x, dict)]
    return []


def register_current_signals(root: Path, rows: List[Dict[str, Any]], suite: Dict[str, Any]) -> Dict[str, Any]:
    sig_path = root / "data" / "strategy" / "signals_v20.jsonl"
    top = sorted(rows, key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)[:80]
    metrics = suite.get("market_metrics") or {}
    buckets = suite.get("theme_buckets") or []
    resonance = suite.get("resonance") or {}
    written = 0
    for r in top[:50]:
        row = {
            "ts": now(),
            "version": VERSION,
            "signal_type": "right_side_candidate",
            "code": r.get("code"),
            "name": r.get("name"),
            "theme": r.get("theme_cn"),
            "price": r.get("price"),
            "change_pct": r.get("change_pct"),
            "amount": r.get("amount"),
            "right_side_score": r.get("right_side_score"),
            "market_temperature": metrics.get("temperature"),
            "market_risk_score": metrics.get("risk_score"),
            "resonance_score": resonance.get("score"),
            "main_bucket": buckets[0].get("题材") if buckets else "",
            "main_bucket_water": buckets[0].get("水位") if buckets else 0,
            "label_status": "pending_next_1_3_5_days",
            "safety_cn": "信号登记用于复盘和回测，不是买卖指令。",
        }
        append_jsonl(sig_path, row)
        written += 1
    return {"ok": True, "version": VERSION, "written": written, "path": str(sig_path), "message_cn": "已登记当前右侧候选信号，等待后续行情标签回填。"}


def run_backtest(root: Path) -> Dict[str, Any]:
    files = _history_files(root)
    if len(files) < 3:
        return {
            "ok": True,
            "version": VERSION,
            "sample_days": len(files),
            "status_cn": "历史切片不足，未生成胜率；不会伪造回测结果。",
            "required_cn": "至少准备3个以上交易日快照，建议60个以上交易日，用于1/3/5日收益和最大回撤标签。",
            "metrics": {},
        }
    # Conservative simple cross-sectional backtest using daily close-to-close if snapshots include price.
    day_rows: List[Dict[str, Dict[str, Any]]] = []
    for p in files:
        obj = read_json(p, {}) or {}
        rows = _extract_rows(obj)
        m = {str(r.get("code") or r.get("代码") or "")[-6:]: r for r in rows if isinstance(r, dict)}
        if m:
            day_rows.append(m)
    trades = []
    for i in range(len(day_rows) - 1):
        cur = list(day_rows[i].values())
        cur.sort(key=lambda r: (num(r.get("right_side_score") or r.get("score")), num(r.get("amount") or r.get("成交额"))), reverse=True)
        nxt = day_rows[i + 1]
        for r in cur[:20]:
            code = str(r.get("code") or r.get("代码") or "")[-6:]
            if code not in nxt:
                continue
            p0 = num(r.get("price") or r.get("现价"))
            p1 = num(nxt[code].get("price") or nxt[code].get("现价"))
            if p0 > 0 and p1 > 0:
                trades.append((p1 / p0 - 1) * 100)
    if not trades:
        return {"ok": True, "version": VERSION, "sample_days": len(files), "status_cn": "历史切片有文件但缺少价格字段，无法计算收益。", "metrics": {}}
    win = sum(1 for x in trades if x > 0)
    avg = sum(trades) / len(trades)
    worst = min(trades)
    best = max(trades)
    return {
        "ok": True,
        "version": VERSION,
        "sample_days": len(files),
        "trade_count": len(trades),
        "status_cn": "已完成简版样本外收益标签计算；后续可扩展walk-forward。",
        "metrics": {"win_rate": round(win / len(trades) * 100, 2), "avg_return_pct": round(avg, 3), "worst_pct": round(worst, 3), "best_pct": round(best, 3)},
        "warning_cn": "仅基于本地快照价格，未计手续费滑点，不能替代实盘验证。",
    }


def strategy_lab_suite(root: Path, rows: List[Dict[str, Any]], workbench: Dict[str, Any]) -> Dict[str, Any]:
    hist = _history_files(root)
    back = run_backtest(root)
    metrics = workbench.get("market_metrics") or {}
    buckets = workbench.get("theme_buckets") or []
    resonance = workbench.get("resonance") or {}
    candidates = sorted(rows, key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)[:30]
    experiments = [
        {"实验": "市场状态过滤器", "目标": "过滤坏环境", "当前条件": metrics.get("regime_cn"), "预期提升": "降低无效出手频率"},
        {"实验": "主桶水位策略", "目标": "只做主线扩散", "当前条件": buckets[0].get("题材") if buckets else "待确认", "预期提升": "提高题材持续性命中率"},
        {"实验": "公告证伪策略", "目标": "高位风险降权", "当前条件": "接入公告源后启用", "预期提升": "减少黑天鹅/蹭概念"},
        {"实验": "外盘/汇率过滤", "目标": "盘前风险偏好", "当前条件": "接入外部源后启用", "预期提升": "降低逆风追高"},
        {"实验": "产业链材料映射", "目标": "验证周期和上游涨价", "当前条件": "接入期货材料后启用", "预期提升": "提高逻辑兑现概率"},
        {"实验": "A杀撤退闸门", "目标": "控制回撤", "当前条件": metrics.get("risk_score"), "预期提升": "降低最大回撤"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "history_snapshot_count": len(hist),
        "backtest": back,
        "experiments": experiments,
        "candidate_samples": [row_brief(r, i) for i, r in enumerate(candidates, 1)],
        "label_schema": ["ts", "code", "theme", "market_temperature", "resonance_score", "main_bucket_water", "next_1d_return", "next_3d_return", "max_drawdown", "failure_reason"],
        "next_upgrade_cn": "收集60个以上交易日切片后，可启用walk-forward参数稳定性测试。",
    }
