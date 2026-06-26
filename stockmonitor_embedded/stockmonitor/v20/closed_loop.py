# -*- coding: utf-8 -*-
"""V20.2 closed-loop engine: personal watchlist/positions, signal labels, one-week live trial.

This module is intentionally local-first and safe:
- no broker connection;
- no account reading;
- no auto order;
- all watchlist/positions are user-maintained local JSON templates;
- signal labels are research records, not trade instructions.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .data_store import append_jsonl, clean_code, money, num, pct, read_json, write_json

VERSION = "V20.2.12"


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _read_jsonl(path: Path, limit: int = 2000) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        if not path.exists():
            return out
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    out.append(obj)
            except Exception:
                continue
            if len(out) >= limit:
                break
    except Exception:
        return out
    return out


def _items(obj: Any, keys: Tuple[str, ...]) -> List[Dict[str, Any]]:
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def _market_map(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    m: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        code = clean_code(r.get("code") or r.get("代码") or r.get("symbol"))
        if code:
            m[code] = r
    return m


def _quote_brief(code: str, market: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    r = market.get(clean_code(code)) or {}
    return {
        "现价": r.get("price") or r.get("现价") or "-",
        "涨跌幅": pct(r.get("change_pct") or r.get("涨跌幅")),
        "题材": r.get("theme_cn") or r.get("theme") or r.get("题材") or "-",
        "成交额": money(r.get("amount") or r.get("成交额")),
        "评分": r.get("right_side_score") or r.get("评分") or "-",
        "策略": r.get("strategy_level") or r.get("策略") or "-",
        "风险": r.get("risk_flag") or r.get("风险") or "-",
        "是否匹配行情": "是" if r else "否",
    }


def _normalize_code_name(item: Dict[str, Any]) -> Tuple[str, str]:
    code = clean_code(item.get("code") or item.get("代码") or item.get("symbol") or item.get("证券代码"))
    name = str(item.get("name") or item.get("名称") or item.get("stock_name") or item.get("证券简称") or item.get("股票") or code or "").strip()
    return code, name


def _top_auto_candidates(rows: List[Dict[str, Any]], limit: int = 24) -> List[Dict[str, Any]]:
    sorted_rows = sorted(rows, key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)
    out: List[Dict[str, Any]] = []
    for i, r in enumerate(sorted_rows[:limit], 1):
        out.append({
            "排名": i,
            "代码": r.get("code"),
            "名称": r.get("name"),
            "题材": r.get("theme_cn"),
            "现价": r.get("price"),
            "涨跌幅": pct(r.get("change_pct")),
            "成交额": money(r.get("amount")),
            "评分": r.get("right_side_score"),
            "策略": r.get("strategy_level"),
            "风险": r.get("risk_flag"),
            "来源": "系统候选，未加入个人自选",
        })
    return out


def personal_portfolio_suite(root: Path, rows: List[Dict[str, Any]], workbench: Dict[str, Any]) -> Dict[str, Any]:
    """Link user watchlist/positions/plans to the current market snapshot and risk engine."""
    cfg = root / "configs" / "legacy_selected"
    watch_obj = read_json(cfg / "watchlist.json", {}) or {}
    pos_obj = read_json(cfg / "positions.json", {}) or {}
    plan_obj = read_json(cfg / "trade_plans.json", {}) or {}
    watch_items = _items(watch_obj, ("watchlist", "items", "rows"))
    pos_items = _items(pos_obj, ("positions", "items", "rows"))
    plan_items = _items(plan_obj, ("plans", "items", "rows"))
    market = _market_map(rows)

    watch_rows: List[Dict[str, Any]] = []
    watch_codes = set()
    for i, item in enumerate(watch_items, 1):
        code, name = _normalize_code_name(item)
        if not code and not name:
            continue
        q = _quote_brief(code, market) if code else {"是否匹配行情": "否"}
        watch_codes.add(code)
        watch_rows.append({
            "序号": i,
            "代码": code,
            "名称": name or (market.get(code) or {}).get("name") or "-",
            "分组": item.get("group") or item.get("分组") or item.get("theme") or item.get("题材") or q.get("题材"),
            "计划": item.get("plan") or item.get("计划") or item.get("note") or item.get("备注") or "待验证",
            "现价": q.get("现价"),
            "涨跌幅": q.get("涨跌幅"),
            "题材": q.get("题材"),
            "评分": q.get("评分"),
            "风险": q.get("风险"),
            "行情联动": q.get("是否匹配行情"),
        })

    position_rows: List[Dict[str, Any]] = []
    position_codes = set()
    total_value = 0.0
    total_cost = 0.0
    high_risk = 0
    for i, item in enumerate(pos_items, 1):
        code, name = _normalize_code_name(item)
        if not code and not name:
            continue
        position_codes.add(code)
        qrow = market.get(code) or {}
        q = _quote_brief(code, market)
        shares = num(item.get("shares") or item.get("qty") or item.get("数量") or item.get("持仓") or item.get("volume"))
        cost = num(item.get("cost") or item.get("成本") or item.get("cost_price") or item.get("成本价"))
        price = num(qrow.get("price") or item.get("price") or item.get("现价"))
        value = price * shares if shares > 0 and price > 0 else 0.0
        cost_value = cost * shares if shares > 0 and cost > 0 else 0.0
        pnl = value - cost_value if value and cost_value else 0.0
        pnl_pct = (price / cost - 1) * 100 if price > 0 and cost > 0 else 0.0
        total_value += value
        total_cost += cost_value
        risk_flag = str(q.get("风险") or "")
        if any(x in risk_flag for x in ("高", "A杀", "过热", "破位")) or num(qrow.get("change_pct")) <= -5:
            high_risk += 1
        position_rows.append({
            "序号": i,
            "代码": code,
            "名称": name or qrow.get("name") or "-",
            "数量": int(shares) if shares else "-",
            "成本": cost if cost else "-",
            "现价": price if price else q.get("现价"),
            "市值": money(value) if value else "-",
            "盈亏": money(pnl) if value and cost_value else "-",
            "盈亏率": f"{pnl_pct:.2f}%" if price and cost else "-",
            "题材": q.get("题材"),
            "评分": q.get("评分"),
            "风险": q.get("风险"),
            "行情联动": q.get("是否匹配行情"),
        })

    plan_rows: List[Dict[str, Any]] = []
    for i, item in enumerate(plan_items, 1):
        code, name = _normalize_code_name(item)
        q = _quote_brief(code, market) if code else {}
        plan_rows.append({
            "序号": i,
            "代码": code,
            "名称": name or (market.get(code) or {}).get("name") or "-",
            "方向": item.get("direction") or item.get("方向") or item.get("type") or "观察",
            "条件": item.get("condition") or item.get("条件") or item.get("trigger") or "等待右侧确认",
            "失效": item.get("invalid") or item.get("失效") or item.get("stop") or "跌破结构/主桶证伪",
            "现价": q.get("现价"),
            "涨跌幅": q.get("涨跌幅"),
            "题材": q.get("题材"),
            "联动": q.get("是否匹配行情"),
        })

    linked_codes = sorted((watch_codes | position_codes | {clean_code(x.get("code") or x.get("代码")) for x in plan_items}) - {""})
    linked_rows = []
    for i, code in enumerate(linked_codes, 1):
        qrow = market.get(code) or {}
        q = _quote_brief(code, market)
        linked_rows.append({
            "序号": i,
            "代码": code,
            "名称": qrow.get("name") or "-",
            "在自选": "是" if code in watch_codes else "否",
            "在持仓": "是" if code in position_codes else "否",
            "题材": q.get("题材"),
            "现价": q.get("现价"),
            "涨跌幅": q.get("涨跌幅"),
            "评分": q.get("评分"),
            "风险": q.get("风险"),
        })

    auto_candidates = _top_auto_candidates(rows, 24)
    pnl_total = total_value - total_cost if total_value and total_cost else 0.0
    pnl_total_pct = (total_value / total_cost - 1) * 100 if total_value > 0 and total_cost > 0 else 0.0
    risk_suggestions = []
    if high_risk:
        risk_suggestions.append("持仓中存在高风险/大跌/过热样本，盘中先看风险闸门和主桶水位。")
    if not watch_rows:
        risk_suggestions.append("个人自选为空：可在顶部“手动记录”页面添加自选，系统会自动联动行情。")
    if not position_rows:
        risk_suggestions.append("个人持仓为空：可在顶部“手动记录”页面添加持仓，不需要进文件夹编辑。")
    if not plan_rows:
        risk_suggestions.append("交易计划为空：可在顶部“手动记录”页面添加交易计划，或用周测计划模板。")

    return {
        "ok": True,
        "version": VERSION,
        "linked": True,
        "summary": {
            "watchlist_count": len(watch_rows),
            "positions_count": len(position_rows),
            "plans_count": len(plan_rows),
            "linked_codes": len(linked_rows),
            "auto_candidate_count": len(auto_candidates),
            "total_value": money(total_value) if total_value else "-",
            "total_pnl": money(pnl_total) if total_value and total_cost else "-",
            "total_pnl_pct": f"{pnl_total_pct:.2f}%" if total_value and total_cost else "-",
            "high_risk_positions": high_risk,
        },
        "watchlist": watch_rows,
        "positions": position_rows,
        "plans": plan_rows,
        "linked_rows": linked_rows,
        "auto_candidates": auto_candidates,
        "risk_suggestions": risk_suggestions,
        "edit_paths": {
            "watchlist": "configs/legacy_selected/watchlist.json",
            "positions": "configs/legacy_selected/positions.json",
            "plans": "configs/legacy_selected/trade_plans.json",
        },
        "safety_cn": "自选/持仓只读取本地模板并联动行情，不连接券商、不读取账户、不自动下单。",
    }


def signal_paths(root: Path) -> Dict[str, Path]:
    base = root / "data" / "strategy"
    return {
        "signals": base / "signals_v20.jsonl",
        "label_snapshot": base / "signal_label_snapshot_v20_2_7.json",
        "label_history": base / "signal_label_history_v20_2_7.jsonl",
    }


def update_signal_labels(root: Path, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    paths = signal_paths(root)
    sigs = _read_jsonl(paths["signals"], 3000)
    market = _market_map(rows)
    labels: List[Dict[str, Any]] = []
    for sig in sigs[-1000:]:
        code = clean_code(sig.get("code") or sig.get("代码"))
        quote = market.get(code) or {}
        entry = num(sig.get("price") or sig.get("entry_price") or sig.get("触发价"))
        cur = num(quote.get("price") or quote.get("现价"))
        ret = (cur / entry - 1) * 100 if entry > 0 and cur > 0 else 0.0
        label_status = "labeled_current_quote" if cur > 0 and entry > 0 else "pending_no_quote_or_entry"
        if ret <= -7:
            failure = "A杀/大幅回撤风险"
        elif ret <= -3:
            failure = "短线回撤，需查证主桶/量能/公告"
        elif ret >= 8:
            failure = "强势成功样本，待观察回撤"
        elif ret > 0:
            failure = "小幅正收益，继续跟踪"
        else:
            failure = "待验证"
        labels.append({
            "ts": sig.get("ts"),
            "label_at": now_iso(),
            "signal_type": sig.get("signal_type"),
            "code": code,
            "name": sig.get("name") or quote.get("name"),
            "theme": sig.get("theme") or quote.get("theme_cn"),
            "entry_price": entry if entry else "-",
            "current_price": cur if cur else "-",
            "current_return_pct": round(ret, 3) if entry and cur else "-",
            "market_temperature": sig.get("market_temperature"),
            "resonance_score": sig.get("resonance_score"),
            "main_bucket": sig.get("main_bucket"),
            "main_bucket_water": sig.get("main_bucket_water"),
            "label_status": label_status,
            "failure_reason": failure,
        })
    paths["label_snapshot"].parent.mkdir(parents=True, exist_ok=True)
    write_json(paths["label_snapshot"], {"ok": True, "version": VERSION, "updated_at": now_iso(), "count": len(labels), "items": labels[-300:]})
    append_jsonl(paths["label_history"], {"ts": now_iso(), "version": VERSION, "label_count": len(labels), "sample": labels[-5:]})
    return {"ok": True, "version": VERSION, "updated_at": now_iso(), "signals": len(sigs), "labeled": len(labels), "path": str(paths["label_snapshot"]), "message_cn": "已用当前行情为信号生成阶段性标签；1/3/5日完整标签需要连续快照。"}


def signal_scorecard(root: Path) -> Dict[str, Any]:
    paths = signal_paths(root)
    snapshot = read_json(paths["label_snapshot"], {}) or {}
    labels = _items(snapshot, ("items", "rows", "data"))
    if not labels:
        sigs = _read_jsonl(paths["signals"], 1000)
        return {"ok": True, "version": VERSION, "rows": [], "total": len(sigs), "labeled": 0, "pending": len(sigs), "summary_cn": "已有信号但尚未生成标签；点击生成标签或运行一周后回填。" if sigs else "暂无信号；先在量化策略/闭环中心登记当前信号。"}
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for x in labels:
        groups[str(x.get("signal_type") or "unknown")].append(x)
    rows = []
    for sig_type, xs in groups.items():
        vals = [num(x.get("current_return_pct"), 999999) for x in xs]
        vals = [x for x in vals if x != 999999]
        win = sum(1 for x in vals if x > 0)
        avg = sum(vals) / len(vals) if vals else 0.0
        worst = min(vals) if vals else 0.0
        best = max(vals) if vals else 0.0
        rows.append({
            "信号类型": sig_type,
            "样本数": len(xs),
            "已标注": len(vals),
            "阶段胜率": f"{win / max(1, len(vals)) * 100:.1f}%" if vals else "-",
            "平均收益": f"{avg:.2f}%" if vals else "-",
            "最差回撤": f"{worst:.2f}%" if vals else "-",
            "最好收益": f"{best:.2f}%" if vals else "-",
            "动作": "样本不足，继续观察" if len(vals) < 30 else ("保留/提高权重" if avg > 0 else "降权/过滤"),
        })
    return {"ok": True, "version": VERSION, "rows": rows, "total": len(labels), "labeled": sum(int(r.get("已标注") or 0) for r in rows), "pending": 0, "summary_cn": "阶段性标签用于复盘，不等于完整回测；连续一周后再评估。", "snapshot_path": str(paths["label_snapshot"])}


def live_week_plan(root: Path, rows: List[Dict[str, Any]], workbench: Dict[str, Any]) -> Dict[str, Any]:
    journal_path = root / "data" / "journal" / "live_week_v20_2_7.jsonl"
    journal = _read_jsonl(journal_path, 200)
    metrics = workbench.get("market_metrics") or {}
    buckets = workbench.get("theme_buckets") or []
    steps = [
        {"天数": "Day1", "目标": "只观察，不扩大动作", "记录": "市场状态、主桶水位、风险闸门、个人冲动点", "验收": "是否按计划，没有追高"},
        {"天数": "Day2", "目标": "登记信号并生成标签", "记录": "右侧候选、KDJ/RSI/WR、缠论结构、资金源", "验收": "信号是否有证据链"},
        {"天数": "Day3", "目标": "看信号1日表现", "记录": "冲高回落/A杀/主桶延续", "验收": "淘汰低质量规则"},
        {"天数": "Day4", "目标": "加入自选/持仓联动复盘", "记录": "自选、持仓、交易计划是否联动市场", "验收": "风险提醒是否及时"},
        {"天数": "Day5", "目标": "周总结", "记录": "胜率、平均收益、最大回撤、失败原因", "验收": "下周保留/删除哪些规则"},
    ]
    today_tasks = [
        {"任务": "盘前9:10", "动作": "生成盘前报告，确认市场状态和仓位上限", "状态": "待执行"},
        {"任务": "竞价", "动作": "验证主桶/中军/后排风险，不接三板天量一字", "状态": "待执行"},
        {"任务": "盘中", "动作": "只观察右侧确认，记录触发信号", "状态": "待执行"},
        {"任务": "收盘", "动作": "生成收盘报告，更新标签和失败原因", "状态": "待执行"},
    ]
    summary = {
        "market_regime": metrics.get("regime_cn"),
        "position_cap": metrics.get("position_cap_cn"),
        "main_bucket": buckets[0].get("题材") if buckets else "待确认",
        "risk_score": metrics.get("risk_score"),
        "journal_count": len(journal),
    }
    return {"ok": True, "version": VERSION, "summary": summary, "steps": steps, "today_tasks": today_tasks, "journal": journal[-50:], "journal_path": str(journal_path), "safety_cn": "一周实盘测试只记录观察和人工确认，不自动下单。"}


def append_journal(root: Path, phase: str, note: str, tag: str = "manual") -> Dict[str, Any]:
    path = root / "data" / "journal" / "live_week_v20_2_7.jsonl"
    row = {"ts": now_iso(), "version": VERSION, "phase": phase or "manual", "tag": tag or "manual", "note": note or ""}
    append_jsonl(path, row)
    return {"ok": True, "version": VERSION, "path": str(path), "row": row, "message_cn": "已写入一周实盘测试日志。"}


def closed_loop_suite(root: Path, rows: List[Dict[str, Any]], workbench: Dict[str, Any]) -> Dict[str, Any]:
    portfolio = personal_portfolio_suite(root, rows, workbench)
    score = signal_scorecard(root)
    pilot = live_week_plan(root, rows, workbench)
    stages = [
        {"环节": "数据", "状态": "已接管" if rows else "待刷新", "输入": "沪深A快照/公开源", "输出": "可观察池", "验收": f"{len(rows)}只"},
        {"环节": "特征", "状态": "已生成", "输入": "量能/涨跌/题材/K线代理", "输出": "主桶水位/风险闸门/技术候选", "验收": "页面水合"},
        {"环节": "信号", "状态": "可登记", "输入": "右侧候选/Alpha窗口/钱袋/打板风控", "输出": "signals_v20.jsonl", "验收": "登记后可回看"},
        {"环节": "自选/持仓", "状态": "已联动" if portfolio.get("linked") else "待配置", "输入": "watchlist/positions/plans", "输出": "当前行情与风险", "验收": f"联动{portfolio.get('summary',{}).get('linked_codes',0)}只"},
        {"环节": "标签", "状态": "阶段性", "输入": "信号+后续行情", "输出": "阶段胜率/失败原因", "验收": f"已标注{score.get('labeled',0)}"},
        {"环节": "复盘", "状态": "待积累一周", "输入": "盘前/盘中/收盘日志", "输出": "规则保留/降权/删除", "验收": f"日志{pilot.get('summary',{}).get('journal_count',0)}条"},
    ]
    readiness = int(bool(rows)) * 25 + int(bool(workbench.get("theme_buckets"))) * 20 + int(bool(workbench.get("risk_gates"))) * 15 + int(portfolio.get("linked")) * 15 + min(25, score.get("labeled", 0))
    return {"ok": True, "version": VERSION, "readiness_score": min(100, readiness), "stages": stages, "portfolio": portfolio, "scorecard": score, "pilot": pilot, "next_actions": ["每天9:10生成盘前计划", "盘中只登记信号不冲动扩大仓位", "收盘更新标签和失败原因", "连续5个交易日后看策略分层胜率"], "safety_cn": "闭环目标是提高复盘质量和风险过滤，不是自动交易。"}
