# -*- coding: utf-8 -*-
"""V20 legacy asset migration layer.

This module deliberately migrates only useful V19 assets: rules, templates,
private-knowledge structure and import examples.  It never imports old V19
server modules, never scans old release folders recursively, and never touches
broker/order interfaces.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from . import VERSION


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def read_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists() and path.is_file():
            return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        pass
    return {} if default is None else default


def read_text_preview(path: Path, max_chars: int = 600) -> str:
    try:
        txt = path.read_text(encoding="utf-8-sig", errors="replace")
        return txt[:max_chars]
    except Exception:
        return ""


def config_path(root: Path, name: str) -> Path:
    for rel in (Path("configs") / name, Path("configs") / "legacy_selected" / name):
        p = root / rel
        if p.exists():
            return p
    return root / "configs" / "legacy_selected" / name


def config_json(root: Path, name: str, default: Any = None) -> Any:
    return read_json(config_path(root, name), default if default is not None else {})


def list_files(base: Path, patterns: List[str], limit: int = 300) -> List[Path]:
    out: List[Path] = []
    if not base.exists():
        return out
    for pat in patterns:
        for p in sorted(base.glob(pat)):
            if p.is_file() and p not in out:
                out.append(p)
            if len(out) >= limit:
                return out
    return out


def asset_count_obj(obj: Any, preferred: str = "") -> int:
    if isinstance(obj, list):
        return len(obj)
    if isinstance(obj, dict):
        if preferred and isinstance(obj.get(preferred), list):
            return len(obj.get(preferred) or [])
        for k in ("watchlist", "positions", "plans", "RULES", "rules", "items", "rows"):
            if isinstance(obj.get(k), list):
                return len(obj.get(k) or [])
        return len(obj)
    return 0


def theme_dictionary_suite(root: Path) -> Dict[str, Any]:
    raw = config_json(root, "theme_dictionary.json", {})
    rows: List[Dict[str, Any]] = []
    if isinstance(raw, dict):
        for i, (name, aliases) in enumerate(raw.items(), 1):
            if not isinstance(aliases, list):
                aliases = [aliases]
            rows.append({"排名": i, "主线/题材": name, "别名数": len(aliases), "别名": "、".join(str(x) for x in aliases[:18])})
    return {"ok": True, "version": VERSION, "count": len(rows), "rows": rows, "source": str(config_path(root, "theme_dictionary.json")), "usage_cn": "用于题材归一化、主桶聚合和产业链别名映射。"}


def personal_workbench(root: Path) -> Dict[str, Any]:
    trade_style = config_json(root, "trade_style.json", {})
    watchlist = config_json(root, "watchlist.json", {})
    positions = config_json(root, "positions.json", {})
    plans = config_json(root, "trade_plans.json", {})
    morning = config_json(root, "review_watchlist_morning_validation.json", {})
    pk = private_knowledge_status(root)
    rules = trade_style.get("RULES") if isinstance(trade_style, dict) else []
    if not isinstance(rules, list):
        rules = []
    return {
        "ok": True,
        "version": VERSION,
        "style_cn": trade_style.get("STYLE") if isinstance(trade_style, dict) else "右侧交易/上升趋势",
        "right_side_only": bool(trade_style.get("RIGHT_SIDE_ONLY", True)) if isinstance(trade_style, dict) else True,
        "no_left_side": bool(trade_style.get("NO_LEFT_SIDE", True)) if isinstance(trade_style, dict) else True,
        "trade_rules": [{"序号": i, "纪律": str(x)} for i, x in enumerate(rules, 1)],
        "watchlist_count": len(watchlist.get("watchlist") or []) if isinstance(watchlist, dict) else 0,
        "positions_count": len(positions.get("positions") or []) if isinstance(positions, dict) else 0,
        "plans_count": len(plans.get("plans") or []) if isinstance(plans, dict) else 0,
        "watchlist": watchlist.get("watchlist") if isinstance(watchlist, dict) else [],
        "positions": positions.get("positions") if isinstance(positions, dict) else [],
        "plans": plans.get("plans") if isinstance(plans, dict) else [],
        "morning_validation": morning if isinstance(morning, dict) else {},
        "private_knowledge": pk,
        "policy_cn": "个人资产只用于观察池、计划、复盘和交易纪律，不输出荐股/买卖指令。",
    }


def rule_library_suite(root: Path) -> Dict[str, Any]:
    high = config_json(root, "high_level_exit_rules.json", {})
    top = config_json(root, "index_top_warning_rules.json", {})
    kline = config_json(root, "kline_event_chan_quant_timing_v19109.json", {})
    quant = config_json(root, "quant_style_exit_radar_v19120.json", {})
    review = config_json(root, "review_watchlist_morning_validation.json", {})
    bull = config_json(root, "bull_rhythm_rules.example.json", {})
    trade = config_json(root, "trade_style.json", {})
    rows = [
        {"规则库": "右侧交易纪律", "状态": "已迁移" if trade else "待配置", "核心用途": "过滤左侧抄底和弱后排", "来源": "trade_style.json"},
        {"规则库": "高位撤退", "状态": "已迁移" if high else "待配置", "核心用途": "识别高位泄量、过热和A杀风险", "来源": "high_level_exit_rules.json"},
        {"规则库": "指数见顶预警", "状态": "已迁移" if top else "待配置", "核心用途": "指数/主线过热与负反馈", "来源": "index_top_warning_rules.json"},
        {"规则库": "K线择时/事件缠论", "状态": "已迁移" if kline else "待配置", "核心用途": "六道闸门、指标参数、事件证伪", "来源": "kline_event_chan_quant_timing_v19109.json"},
        {"规则库": "量化风格撤退", "状态": "已迁移" if quant else "待配置", "核心用途": "科技/成长风格退潮和中军承接", "来源": "quant_style_exit_radar_v19120.json"},
        {"规则库": "盘前/早盘验证", "状态": "已迁移" if review else "待配置", "核心用途": "竞价、开盘、早盘三段验证", "来源": "review_watchlist_morning_validation.json"},
        {"规则库": "牛市节奏", "状态": "已迁移" if bull else "待配置", "核心用途": "强势行情节奏和回撤纪律", "来源": "bull_rhythm_rules.example.json"},
    ]
    high_rows: List[Dict[str, Any]] = []
    if isinstance(high, dict):
        for group, vals in high.items():
            if isinstance(vals, dict):
                for k, v in vals.items():
                    high_rows.append({"分组": group, "参数": k, "值": v})
    mainline_rows: List[Dict[str, Any]] = []
    if isinstance(top, dict):
        for i, x in enumerate(top.get("mainlines") or [], 1):
            mainline_rows.append({"排名": i, "主线": x.get("name"), "别名": "、".join(str(a) for a in (x.get("aliases") or []))})
    indicator_rows: List[Dict[str, Any]] = []
    if isinstance(kline, dict):
        params = kline.get("indicator_params") or {}
        if isinstance(params, dict):
            for name, vals in params.items():
                indicator_rows.append({"指标": name.upper(), "参数": json.dumps(vals, ensure_ascii=False), "用途": (vals or {}).get("usage_cn") if isinstance(vals, dict) else ""})
    quant_rows: List[Dict[str, Any]] = []
    if isinstance(quant, dict):
        th = quant.get("watch_thresholds") or {}
        if isinstance(th, dict):
            for k, v in th.items():
                quant_rows.append({"阈值": k, "值": v, "用途": "风格撤退观察"})
    return {
        "ok": True,
        "version": VERSION,
        "rows": rows,
        "high_level_params": high_rows[:120],
        "index_mainlines": mainline_rows,
        "kline_indicator_params": indicator_rows,
        "quant_thresholds": quant_rows,
        "theme_dictionary": theme_dictionary_suite(root),
        "safety_cn": "规则库只做风控、复盘和观察，不直接输出买卖指令。",
    }


def private_knowledge_status(root: Path) -> Dict[str, Any]:
    base = root / "private_knowledge"
    dirs: List[Dict[str, Any]] = []
    total_files = 0
    if base.exists():
        for p in sorted([x for x in base.iterdir() if x.is_dir()]):
            files = [f for f in p.rglob("*") if f.is_file() and f.name != ".keep"]
            total_files += len(files)
            dirs.append({"目录": p.name, "文件数": len(files), "用途": knowledge_dir_usage(p.name)})
    return {"ok": True, "version": VERSION, "base": str(base), "dir_count": len(dirs), "file_count": total_files, "dirs": dirs, "policy_cn": "私有知识只保存在本地目录，不自动上传。"}


def knowledge_dir_usage(name: str) -> str:
    mapping = {
        "company_notes": "公司跟踪笔记",
        "daily_review": "每日复盘",
        "disproved": "证伪记录",
        "fact_claims": "事实声明/证据链",
        "inbox": "待整理资料",
        "industry_notes": "产业链笔记",
        "market_views": "市场观点",
        "meeting_minutes": "会议纪要",
        "methodology": "交易方法论",
        "policy_notes": "政策笔记",
        "risk_events": "风险事件",
        "screenshots_text": "截图文字记录",
        "trading_rules": "个人交易纪律",
        "verified": "已验证证据",
    }
    return mapping.get(name, "私有知识分类")


def report_templates_suite(root: Path) -> Dict[str, Any]:
    base = root / "templates" / "reports"
    rows: List[Dict[str, Any]] = []
    for i, p in enumerate(list_files(base, ["*.md"], limit=80), 1):
        rows.append({"序号": i, "模板": p.name, "路径": str(p.relative_to(root)), "摘要": read_text_preview(p, 160).replace("\n", " / ")})
    flow = [
        {"阶段": "盘前", "模板": "pre_market_plan.md", "目标": "宏观/外盘/公告/主桶验证条件"},
        {"阶段": "竞价/早盘", "模板": "intraday_tracking.md", "目标": "主桶确认、弱后排规避、高标反馈"},
        {"阶段": "盘中", "模板": "intraday_tracking.md", "目标": "水位变化、资金切换、风险提示"},
        {"阶段": "尾盘", "模板": "risk_radar_report.md", "目标": "隔夜风险、尾盘回流/兑现"},
        {"阶段": "盘后", "模板": "post_market_review.md", "目标": "信号归因、失败原因、次日计划"},
        {"阶段": "策略研究", "模板": "strategy_backtest_review.md", "目标": "胜率、收益回撤、适用/失效环境"},
    ]
    return {"ok": True, "version": VERSION, "count": len(rows), "rows": rows, "battle_flow": flow, "policy_cn": "报告模板用于纪律化复盘和策略闭环。"}


def formulas_suite(root: Path) -> Dict[str, Any]:
    base = root / "formulas"
    rows: List[Dict[str, Any]] = []
    for i, p in enumerate(list_files(base, ["*.txt"], limit=80), 1):
        rows.append({"序号": i, "公式": p.name, "路径": str(p.relative_to(root)), "摘要": read_text_preview(p, 180).replace("\n", " / ")})
    return {"ok": True, "version": VERSION, "count": len(rows), "rows": rows, "note_cn": "公式文本为外部软件参考，不参与StockMonitor自动下单。"}


def legacy_assets_suite(root: Path) -> Dict[str, Any]:
    manifest = read_json(root / "configs" / "v20_legacy_asset_manifest.json", {})
    cfg_base = root / "configs" / "legacy_selected"
    cfg_files = list_files(cfg_base, ["*.json", "*.example.json", "*.jsonl"], limit=300)
    config_rows = []
    important = {
        "trade_style.json", "theme_dictionary.json", "watchlist.json", "positions.json", "trade_plans.json",
        "review_watchlist_morning_validation.json", "high_level_exit_rules.json", "index_top_warning_rules.json",
        "kline_event_chan_quant_timing_v19109.json", "quant_style_exit_radar_v19120.json", "macro_risk_inputs.example.json",
        "business_reality_evidence.example.json", "a_stock_data_adapter_v19121.json",
    }
    for i, p in enumerate(cfg_files, 1):
        obj = read_json(p, {}) if p.suffix == ".json" else None
        config_rows.append({
            "序号": i,
            "文件": p.name,
            "重要": "是" if p.name in important else "参考",
            "对象数": asset_count_obj(obj) if obj is not None else 0,
            "路径": str(p.relative_to(root)),
        })
    pk = private_knowledge_status(root)
    formulas = formulas_suite(root)
    reports = report_templates_suite(root)
    data_examples = list_files(root / "data_sources" / "legacy_examples", ["*.json", "*.jsonl", "*.md", "fin_flow/*.md"], limit=120)
    example_rows = [{"序号": i, "文件": str(p.relative_to(root)), "用途": "公开源导入格式/示例"} for i, p in enumerate(data_examples, 1)]
    categories = [
        {"资产类别": "个人交易档案", "状态": "已迁移", "数量": 5, "V20入口": "个人档案"},
        {"资产类别": "规则库", "状态": "已迁移", "数量": len(rule_library_suite(root).get("rows") or []), "V20入口": "规则库"},
        {"资产类别": "题材字典", "状态": "已迁移", "数量": theme_dictionary_suite(root).get("count"), "V20入口": "主桶水位/产业链"},
        {"资产类别": "私有知识结构", "状态": "已迁移", "数量": pk.get("dir_count"), "V20入口": "旧资产/个人档案"},
        {"资产类别": "复盘/报告模板", "状态": "已迁移", "数量": reports.get("count"), "V20入口": "复盘/计划"},
        {"资产类别": "同花顺公式参考", "状态": "已迁移", "数量": formulas.get("count"), "V20入口": "旧资产"},
        {"资产类别": "公开源导入格式", "状态": "已迁移", "数量": len(example_rows), "V20入口": "数据源/公开爬虫"},
        {"资产类别": "旧server/旧BAT/旧补丁链", "状态": "已丢弃", "数量": 0, "V20入口": "不迁移"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "generated_at": now_iso(),
        "manifest": manifest,
        "categories": categories,
        "config_files": config_rows,
        "private_knowledge": pk,
        "formulas": formulas,
        "report_templates": reports,
        "data_source_examples": example_rows,
        "migration_policy_cn": "保留方法论和配置资产，丢弃旧架构和旧补丁链。",
        "safety_cn": "所有迁移资产仅用于观察、复盘、风控和报告，不连接券商、不下单、不使用Level-2。",
    }
