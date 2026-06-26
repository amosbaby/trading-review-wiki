# -*- coding: utf-8 -*-
"""Market calendar and derivatives wind vane for StockMonitor.

This module deliberately treats calendar/derivatives information as a market
risk and environment layer, not as a stock-picking or buy/sell signal.
It reads local public-source files when present and falls back to rule-based
calendar estimates that are clearly marked as estimates.
"""
from __future__ import annotations

import calendar
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

from . import VERSION
from . import data_store


def _today() -> date:
    override = None
    # tests/users can drop configs/market_today.txt to replay a date
    try:
        p = Path.cwd() / "configs" / "market_today.txt"
        if p.exists():
            override = p.read_text(encoding="utf-8").strip()[:10]
    except Exception:
        override = None
    if override:
        try:
            return datetime.strptime(override, "%Y-%m-%d").date()
        except Exception:
            pass
    return datetime.now().date()


def _iso(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default
    return default


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _items(obj: Any) -> List[Dict[str, Any]]:
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in ("items", "rows", "data", "events"):
            v = obj.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> date:
    """weekday: Monday=0, Sunday=6"""
    d = date(year, month, 1)
    offset = (weekday - d.weekday()) % 7
    return d + timedelta(days=offset + 7 * (nth - 1))


def _last_day(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def _month_iter(start: date, months: int = 8):
    y, m = start.year, start.month
    for _ in range(months):
        yield y, m
        m += 1
        if m > 12:
            m = 1
            y += 1


def _rule_based_calendar(start: date, horizon_days: int = 120) -> List[Dict[str, Any]]:
    end = start + timedelta(days=horizon_days)
    rows: List[Dict[str, Any]] = []
    for y, m in _month_iter(start, 8):
        # 股指期货当月合约通常为第三个周五；节假日需交易所日历修正。
        try:
            d = _nth_weekday(y, m, 4, 3)
            if start <= d <= end:
                rows.append({"日期": _iso(d), "事件": "股指期货交割日", "类型": "股指交割", "星级": "★★★", "影响": "指数波动可能放大，留意移仓换月、基差和尾盘波动", "处理": "不追后排；打板/追高降权；只看核心右侧确认", "来源": "规则估算，需以中金所/交易所日历确认为准"})
        except Exception:
            pass
        # ETF期权常见到期日为第四个周三；不同品种/假期需官方日历修正。
        try:
            d = _nth_weekday(y, m, 2, 4)
            if start <= d <= end:
                rows.append({"日期": _iso(d), "事件": "ETF/股指期权到期窗口", "类型": "期权到期", "星级": "★★", "影响": "宽基ETF和指数短线波动、Gamma/波动率扰动可能加大", "处理": "期权异动只作情绪辅助，不作为个股买点", "来源": "规则估算，需以上交所/深交所/中金所日历确认为准"})
        except Exception:
            pass
        # 月末/季末资金面窗口。
        try:
            d = _last_day(y, m)
            if start <= d <= end:
                rows.append({"日期": _iso(d), "事件": "月末/季末资金面窗口", "类型": "资金面", "星级": "★", "影响": "资金调仓、结算、赎回和业绩排名扰动可能增加", "处理": "缩小计划外交易，优先看成交额核心", "来源": "规则估算"})
        except Exception:
            pass
    # 定期财报披露截止窗口。
    fixed = [
        (4, 30, "年报/一季报披露截止", "财报季", "★★★", "业绩证伪窗口，亏损/低于预期/问询风险上升"),
        (8, 31, "中报披露截止", "财报季", "★★★", "中报验证窗口，景气方向和题材兑现风险上升"),
        (10, 31, "三季报披露截止", "财报季", "★★★", "业绩验证窗口，趋势股和题材股分化可能增加"),
    ]
    for y in (start.year, start.year + 1):
        for mm, dd, name, typ, star, impact in fixed:
            d = date(y, mm, dd)
            if start <= d <= end:
                rows.append({"日期": _iso(d), "事件": name, "类型": typ, "星级": star, "影响": impact, "处理": "公告风险前置；没有业绩/订单验证的后排降权", "来源": "交易规则/披露规则窗口估算"})
    rows.sort(key=lambda r: str(r.get("日期") or ""))
    return rows


def _load_custom_calendar(root: Path) -> List[Dict[str, Any]]:
    ds = root / "data_sources"
    obj = _read_json(ds / "market_calendar.auto.json", None)
    if obj is None:
        obj = _read_json(ds / "market_calendar.json", None)
    rows = _items(obj)
    out = []
    for r in rows:
        d = str(r.get("日期") or r.get("date") or "")[:10]
        if not d:
            continue
        out.append({
            "日期": d,
            "事件": r.get("事件") or r.get("event") or r.get("name") or "市场事件",
            "类型": r.get("类型") or r.get("type") or "自定义",
            "星级": r.get("星级") or r.get("importance") or "★",
            "影响": r.get("影响") or r.get("impact") or r.get("summary") or "待评估",
            "处理": r.get("处理") or r.get("action") or "只作风险提示，不作为买点",
            "来源": r.get("来源") or r.get("source") or "自定义/导入",
        })
    return out


def _days_left(dstr: str, today: date) -> int | None:
    try:
        d = datetime.strptime(str(dstr)[:10], "%Y-%m-%d").date()
        return (d - today).days
    except Exception:
        return None


def _calendar_suite(root: Path) -> Dict[str, Any]:
    t = _today()
    custom = _load_custom_calendar(root)
    rule_rows = _rule_based_calendar(t, 120)
    # custom rows override/add to rule rows; de-duplicate by 日期+事件.
    seen = set()
    rows = []
    for r in custom + rule_rows:
        key = (str(r.get("日期")), str(r.get("事件")))
        if key in seen:
            continue
        seen.add(key)
        left = _days_left(str(r.get("日期") or ""), t)
        if left is None or left < 0 or left > 120:
            continue
        rr = dict(r)
        rr["剩余"] = "今天" if left == 0 else f"{left}天后"
        rr["days_left"] = left
        if left <= 3 and "★★★" in str(rr.get("星级")):
            rr["风险级别"] = "高"
        elif left <= 7 or "★★★" in str(rr.get("星级")):
            rr["风险级别"] = "中"
        else:
            rr["风险级别"] = "低"
        rows.append(rr)
    rows.sort(key=lambda r: (int(r.get("days_left") or 999), str(r.get("类型") or "")))
    return {
        "today": _iso(t),
        "rows": rows,
        "next_7d": [r for r in rows if int(r.get("days_left") or 999) <= 7],
        "next_30d": [r for r in rows if int(r.get("days_left") or 999) <= 30],
        "high_count_7d": sum(1 for r in rows if int(r.get("days_left") or 999) <= 7 and r.get("风险级别") in ("高", "中")),
        "source_cn": "自定义导入优先 + 规则估算兜底；涉及交割/到期需官方日历确认。",
    }


def _parse_number(x: Any) -> float:
    s = str(x or "").replace(",", "").replace("万", "").replace("手", "").replace("%", "").strip()
    try:
        return float(s)
    except Exception:
        return 0.0


def _load_derivative_positions(root: Path) -> Dict[str, Any]:
    ds = root / "data_sources"
    obj = _read_json(ds / "index_futures_position.auto.json", None)
    if obj is None:
        obj = _read_json(ds / "derivative_position.auto.json", None)
    if obj is None:
        obj = _read_json(ds / "index_futures_position.json", None)
    rows = _items(obj)
    out = []
    total_net_short = 0.0
    total_change = 0.0
    for i, r in enumerate(rows, 1):
        name = r.get("品种") or r.get("name") or r.get("symbol") or r.get("合约") or f"品种{i}"
        net_short = _parse_number(r.get("净空") or r.get("net_short") or r.get("net_short_lots") or r.get("净空手"))
        net_long = _parse_number(r.get("净多") or r.get("net_long") or r.get("net_long_lots") or r.get("净多手"))
        change = _parse_number(r.get("较昨净空") or r.get("change") or r.get("net_short_change"))
        total_net_short += net_short
        total_change += change
        status = "净空增加" if change > 0 else ("净空减少" if change < 0 else "持平/待确认")
        out.append({"品种": name, "净空": round(net_short, 2), "净多": round(net_long, 2), "较昨净空": round(change, 2), "状态": status, "解读": "指数对冲压力观察；不等于单边看空"})
    if not out:
        return {"ok": False, "rows": [], "summary_cn": "待导入股指期货持仓/龙虎榜数据", "pressure": "待确认", "action_cn": "先按市场温度和风险闸门处理", "source_cn": "data_sources/index_futures_position.auto.json 或 derivative_position.auto.json"}
    if total_net_short > 80000 and total_change > 5000:
        pressure, action = "偏高且加重", "指数压力升高；追高和打板降权，只看核心右侧确认"
    elif total_net_short > 50000:
        pressure, action = "偏高", "机构对冲压力偏高；现买门禁需更严格"
    elif total_change < -3000:
        pressure, action = "空头减压", "净空回落，若主桶和量能配合可恢复计划内观察"
    else:
        pressure, action = "中性/待确认", "只作风控辅助，不单独改变交易计划"
    return {"ok": True, "rows": out, "total_net_short": round(total_net_short, 2), "total_change": round(total_change, 2), "pressure": pressure, "summary_cn": f"四大股指/导入品种净空合计 {round(total_net_short,2)}，较昨 {round(total_change,2)}", "action_cn": action, "source_cn": "本地导入公开持仓/龙虎榜口径"}


def _load_option_sentiment(root: Path) -> Dict[str, Any]:
    ds = root / "data_sources"
    obj = _read_json(ds / "option_sentiment.auto.json", None)
    if obj is None:
        obj = _read_json(ds / "option_sentiment.json", None)
    rows = _items(obj)
    out = []
    hot = 0
    for i, r in enumerate(rows, 1):
        name = r.get("名称") or r.get("name") or r.get("合约") or r.get("contract") or f"期权{i}"
        pct = _parse_number(r.get("涨跌幅") or r.get("change_pct"))
        direction = r.get("方向") or r.get("direction") or ("偏多" if pct > 0 else ("偏空" if pct < 0 else "待确认"))
        heat = "过热" if abs(pct) >= 80 else ("活跃" if abs(pct) >= 30 else "普通")
        if heat in ("过热", "活跃"):
            hot += 1
        out.append({"排名": i, "名称": name, "代码": r.get("代码") or r.get("code") or r.get("symbol") or "-", "最新价": r.get("最新价") or r.get("price") or "-", "涨跌幅": r.get("涨跌幅") or r.get("change_pct") or "-", "方向": direction, "热度": heat, "处理": "只作指数/宽基情绪辅助，不作为个股买点"})
    if not out:
        return {"ok": False, "rows": [], "heat": "待确认", "summary_cn": "待导入期权情绪/ETF期权异动数据", "action_cn": "不使用期权异动作为买点", "source_cn": "data_sources/option_sentiment.auto.json"}
    heat_cn = "过热" if any(r.get("热度") == "过热" for r in out) else ("活跃" if hot else "普通")
    action = "期权情绪过热，盘中追高降权" if heat_cn == "过热" else "只作宽基方向辅助"
    return {"ok": True, "rows": out[:60], "heat": heat_cn, "hot_count": hot, "summary_cn": f"期权活跃样本 {hot} 个，热度：{heat_cn}", "action_cn": action, "source_cn": "本地导入公开期权行情/异动口径"}


def suite(root: Path, market_rows: List[Dict[str, Any]] | None = None, state: Dict[str, Any] | None = None) -> Dict[str, Any]:
    cal = _calendar_suite(root)
    fut = _load_derivative_positions(root)
    opt = _load_option_sentiment(root)
    high_calendar = cal.get("high_count_7d", 0)
    pressure = str(fut.get("pressure") or "待确认")
    heat = str(opt.get("heat") or "待确认")
    score = 0
    if high_calendar:
        score += min(35, 15 + high_calendar * 8)
    if "偏高" in pressure or "加重" in pressure:
        score += 30
    elif "减压" in pressure:
        score -= 10
    if heat == "过热":
        score += 20
    elif heat == "活跃":
        score += 8
    score = max(0, min(100, score))
    if score >= 70:
        level, action = "红灯", "临近高波动/衍生品压力叠加，禁止追高，只做计划内确认或降仓"
    elif score >= 40:
        level, action = "黄灯", "市场扰动偏高，现买和打板需要降级，只看核心右侧"
    else:
        level, action = "绿/待确认", "衍生品和日历未触发强风险，仍需服从主桶和风险闸门"
    rows = [
        {"模块": "风险日历", "核心": f"7日中高风险{high_calendar}个", "状态": "有扰动" if high_calendar else "平稳/待确认", "动作": "事件窗口不追后排" if high_calendar else "正常观察", "边界": cal.get("source_cn")},
        {"模块": "股指期货风向", "核心": fut.get("pressure"), "状态": fut.get("summary_cn"), "动作": fut.get("action_cn"), "边界": "净空多为对冲/套利口径，不等于单边看空"},
        {"模块": "期权情绪", "核心": opt.get("heat"), "状态": opt.get("summary_cn"), "动作": opt.get("action_cn"), "边界": "高杠杆情绪探针，不作为个股买点"},
    ]
    out = {
        "ok": True,
        "version": VERSION,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        "summary": {"risk_score": score, "level": level, "action_cn": action, "event_7d": len(cal.get("next_7d") or []), "event_30d": len(cal.get("next_30d") or []), "futures_pressure": pressure, "option_heat": heat},
        "rows": rows,
        "calendar": cal,
        "futures_position": fut,
        "option_sentiment": opt,
        "policy_cn": "本模块只做市场环境、波动窗口和衍生品情绪风控，不生成买卖指令。",
    }
    try:
        _write_json(root / "data" / "market_context" / "market_calendar_derivatives_latest.json", out)
    except Exception:
        pass
    return out
