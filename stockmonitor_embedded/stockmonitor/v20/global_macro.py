# -*- coding: utf-8 -*-
"""Global macro 7-day radar and broker-view weighting for StockMonitor.

R9 design:
- A-share local trading still decides execution.
- Global macro / US events / broker views only adjust risk gates and observation priority.
- Citi views are treated as high-weight research inputs when the user imports them, never as buy/sell orders.
- If no external calendar is imported, the module clearly says "待导入/待确认" rather than inventing dates.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import VERSION


def _today() -> date:
    try:
        p = Path.cwd() / "configs" / "market_today.txt"
        if p.exists():
            s = p.read_text(encoding="utf-8").strip()[:10]
            return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception:
        pass
    return datetime.now().date()


def _iso(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        return default
    return default


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _items(obj: Any) -> List[Dict[str, Any]]:
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in ("items", "rows", "data", "events", "views"):
            v = obj.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def _days_left(dstr: str, today: date) -> int | None:
    try:
        d = datetime.strptime(str(dstr)[:10], "%Y-%m-%d").date()
        return (d - today).days
    except Exception:
        return None


def _importance_to_score(star: Any, typ: str = "") -> int:
    s = str(star or "")
    t = str(typ or "")
    if "★★★★★" in s or "FOMC" in t or "利率" in t or "点阵图" in t or "CPI" in t or "PCE" in t or "非农" in t:
        return 5
    if "★★★★" in s or "鲍威尔" in t or "美债" in t or "财报" in t:
        return 4
    if "★★★" in s:
        return 3
    if "★★" in s:
        return 2
    return 1


def _risk_label(days_left: int | None, importance: int) -> str:
    if days_left is None:
        return "待确认"
    if days_left <= 1 and importance >= 4:
        return "高"
    if days_left <= 3 and importance >= 3:
        return "中高"
    if days_left <= 7 and importance >= 3:
        return "中"
    return "低"


def _infer_themes(text: str) -> List[str]:
    blob = str(text or "")
    pairs = [
        ("FOMC|美联储|鲍威尔|点阵图|利率|降息|加息|美债|美元", ["AI算力", "CPO/光模块", "半导体", "港股映射", "黄金", "有色", "人民币汇率"]),
        ("CPI|PCE|通胀", ["黄金", "有色", "消费", "成长股估值", "CPO/半导体"]),
        ("非农|就业|失业率|薪资", ["美债收益率", "美元指数", "外资风险偏好", "高估值成长"]),
        ("英伟达|NVIDIA|NVDA|微软|Microsoft|AMD|博通|Broadcom|台积电|TSMC", ["AI算力", "CPO/光模块", "半导体", "先进封装", "PCB", "液冷"]),
        ("特斯拉|Tesla|机器人|自动驾驶", ["机器人", "汽车链", "消费电子", "传感器"]),
        ("关税|出口管制|制裁|地缘|中美", ["半导体国产替代", "军工", "稀土", "跨境链", "出口链"]),
        ("油价|原油|OPEC", ["油气", "化工", "航运", "通胀交易"]),
    ]
    out: List[str] = []
    for pat, themes in pairs:
        if re.search(pat, blob, re.I):
            out.extend(themes)
    seen = set()
    res = []
    for x in out:
        if x not in seen:
            seen.add(x)
            res.append(x)
    return res[:10]


def _normalize_event(r: Dict[str, Any], source_default: str) -> Dict[str, Any] | None:
    d = str(r.get("日期") or r.get("date") or r.get("event_date") or "")[:10]
    if not d:
        return None
    event = str(r.get("事件") or r.get("event") or r.get("name") or "全球宏观事件")[:120]
    typ = str(r.get("类型") or r.get("type") or r.get("category") or "全球宏观")[:60]
    star = r.get("星级") or r.get("importance") or r.get("重要级别") or "★★★"
    time_cn = str(r.get("北京时间") or r.get("time_cn") or r.get("time") or r.get("时间") or "待确认")[:40]
    impact = str(r.get("影响A股") or r.get("A股影响") or r.get("impact_a_share") or r.get("影响") or r.get("summary") or "待评估")[:260]
    action = str(r.get("处理") or r.get("action") or r.get("盘中门禁") or "事件前不追后排；只看核心右侧确认")[:260]
    themes = r.get("影响题材") or r.get("themes") or r.get("affected_themes") or []
    if isinstance(themes, str):
        themes_list = [x.strip() for x in re.split(r"[,，/、;；\s]+", themes) if x.strip()]
    elif isinstance(themes, list):
        themes_list = [str(x).strip() for x in themes if str(x).strip()]
    else:
        themes_list = []
    if not themes_list:
        themes_list = _infer_themes(" ".join([event, typ, impact, action]))
    return {
        "日期": d,
        "北京时间": time_cn,
        "事件": event,
        "类型": typ,
        "星级": star,
        "重要度": _importance_to_score(star, typ + event),
        "影响A股": impact,
        "影响题材": "、".join(themes_list) if themes_list else "待确认",
        "盘中门禁": action,
        "来源": str(r.get("来源") or r.get("source") or source_default)[:80],
    }


def _load_global_calendar(root: Path) -> List[Dict[str, Any]]:
    ds = root / "data_sources"
    out: List[Dict[str, Any]] = []
    for name in ["global_macro_calendar.auto.json", "global_macro_calendar.json", "us_macro_calendar.json", "us_events.json"]:
        obj = _read_json(ds / name, None)
        for r in _items(obj):
            ev = _normalize_event(r, name)
            if ev:
                out.append(ev)
    return out


def _default_watchlist(today: date) -> List[Dict[str, Any]]:
    # This is intentionally not a fake dated calendar. It is a checklist reminding the user what to import/verify.
    return [
        {"观察项": "FOMC利率决议/点阵图/鲍威尔发布会", "重要级别": "★★★★★", "影响链条": "美元、美债、纳指、成长股估值、AI科技风险偏好", "A股处理": "临近窗口不追后排；CPO/半导体/AI只看核心右侧和9:35承接", "需要导入": "官方日历或早盘新闻确认具体日期/时间"},
        {"观察项": "美国CPI/PCE/非农/失业率", "重要级别": "★★★★", "影响链条": "降息预期、美债收益率、美元指数、人民币、外资风险偏好", "A股处理": "数据公布前降低计划外交易；公布后看纳指/费半/人民币反馈", "需要导入": "财经日历或公开源快照"},
        {"观察项": "美股核心科技财报/指引", "重要级别": "★★★★", "影响链条": "AI算力、CPO、半导体、消费电子、机器人映射", "A股处理": "利好只进早盘验证，不直接追；必须看竞价金额和板块共振", "需要导入": "财报时间、盘后涨跌、指引摘要"},
        {"观察项": "美债收益率/美元指数/人民币中间价", "重要级别": "★★★", "影响链条": "风险偏好、北向/港股映射、黄金有色、外资敏感行业", "A股处理": "美债/美元急升时高位题材追高降权", "需要导入": "市场快照或早盘复盘"},
    ]


def _load_us_snapshot(root: Path) -> Dict[str, Any]:
    ds = root / "data_sources"
    obj = None
    for name in ["us_market_snapshot.auto.json", "global_market_snapshot.auto.json", "us_market_snapshot.json"]:
        obj = _read_json(ds / name, None)
        if obj is not None:
            break
    if not isinstance(obj, dict):
        return {"ok": False, "summary_cn": "待导入美股/美元/美债快照", "source_cn": "data_sources/us_market_snapshot.auto.json"}
    def g(*ks: str) -> Any:
        for k in ks:
            if k in obj:
                return obj.get(k)
        return None
    rows = [
        {"指标": "纳斯达克", "数值": g("nasdaq", "纳指"), "解读": "科技风险偏好"},
        {"指标": "费城半导体", "数值": g("sox", "费半"), "解读": "半导体/CPO映射"},
        {"指标": "10Y美债", "数值": g("us10y", "10y", "十年美债"), "解读": "估值和降息预期"},
        {"指标": "美元指数", "数值": g("dxy", "美元指数"), "解读": "人民币/外资风险偏好"},
        {"指标": "人民币", "数值": g("cnh", "usdcnh", "离岸人民币"), "解读": "汇率敏感和北向情绪"},
    ]
    return {"ok": True, "rows": rows, "summary_cn": str(g("summary_cn", "summary") or "已导入全球市场快照"), "source_cn": str(obj.get("source") or "本地导入")}


def _normalize_broker_view(r: Dict[str, Any], source_default: str) -> Dict[str, Any]:
    broker = str(r.get("机构") or r.get("broker") or r.get("source_broker") or r.get("来源") or source_default)
    title = str(r.get("标题") or r.get("title") or r.get("观点") or r.get("view") or "机构观点")[:140]
    summary = str(r.get("摘要") or r.get("summary") or r.get("内容") or r.get("content") or r.get("结论") or "")[:360]
    direction = str(r.get("方向") or r.get("direction") or r.get("stance") or "待确认")[:40]
    confidence = str(r.get("置信度") or r.get("confidence") or r.get("rating") or "中")[:20]
    date_s = str(r.get("日期") or r.get("date") or "")[:10]
    if not date_s:
        date_s = _iso(_today())
    themes = r.get("影响题材") or r.get("themes") or _infer_themes(title + summary)
    if isinstance(themes, str):
        themes_list = [x.strip() for x in re.split(r"[,，/、;；\s]+", themes) if x.strip()]
    elif isinstance(themes, list):
        themes_list = [str(x).strip() for x in themes if str(x).strip()]
    else:
        themes_list = []
    is_citi = any(k in broker.lower() for k in ["citi", "citigroup"]) or "花旗" in broker
    base_weight = 1.35 if is_citi else 1.0
    if "高" in confidence or "strong" in confidence.lower():
        base_weight += 0.15
    if "低" in confidence or "low" in confidence.lower():
        base_weight -= 0.15
    action = str(r.get("A股处理") or r.get("action") or "进入早盘验证；必须用市场反馈确认，不单独作为买点")[:220]
    return {
        "日期": date_s,
        "机构": "花旗/Citi" if is_citi else broker[:40],
        "标题": title,
        "摘要": summary,
        "方向": direction,
        "置信度": confidence,
        "权重": round(max(0.5, min(1.6, base_weight)), 2),
        "影响题材": "、".join(themes_list) if themes_list else "待确认",
        "A股处理": action,
        "边界": "机构观点只作高权重线索；需公告/市场/竞价验证；不直接生成买卖指令。",
    }


def _load_broker_views(root: Path) -> Dict[str, Any]:
    ds = root / "data_sources"
    rows: List[Dict[str, Any]] = []
    for name in ["broker_views.auto.json", "citi_views.auto.json", "broker_views.json", "citi_views.json"]:
        obj = _read_json(ds / name, None)
        for r in _items(obj):
            rows.append(_normalize_broker_view(r, name))
    rows.sort(key=lambda r: (r.get("日期") or "", float(r.get("权重") or 1)), reverse=True)
    citi = [r for r in rows if "花旗" in str(r.get("机构")) or "Citi" in str(r.get("机构"))]
    return {
        "ok": bool(rows),
        "rows": rows[:80],
        "citi_rows": citi[:30],
        "citi_count": len(citi),
        "summary_cn": f"已导入机构观点 {len(rows)} 条，其中花旗/Citi {len(citi)} 条。" if rows else "待导入花旗/Citi或其他机构观点。",
        "policy_cn": "花旗观点在本系统中作为高权重研究线索，但必须经过A股市场反馈、主桶和早盘验证确认。",
        "source_cn": "data_sources/citi_views.json 或 broker_views.auto.json",
    }


def suite(root: Path, market_rows: List[Dict[str, Any]] | None = None, state: Dict[str, Any] | None = None) -> Dict[str, Any]:
    t = _today()
    events_raw = _load_global_calendar(root)
    seen = set()
    events: List[Dict[str, Any]] = []
    for r in events_raw:
        left = _days_left(str(r.get("日期") or ""), t)
        if left is None or left < 0 or left > 60:
            continue
        key = (r.get("日期"), r.get("事件"), r.get("类型"))
        if key in seen:
            continue
        seen.add(key)
        rr = dict(r)
        rr["days_left"] = left
        rr["剩余"] = "今天" if left == 0 else f"{left}天后"
        rr["宏观风险"] = _risk_label(left, int(rr.get("重要度") or 1))
        events.append(rr)
    events.sort(key=lambda r: (int(r.get("days_left") or 999), -int(r.get("重要度") or 0)))
    next7 = [r for r in events if int(r.get("days_left") or 999) <= 7]
    next30 = [r for r in events if int(r.get("days_left") or 999) <= 30]
    us_snap = _load_us_snapshot(root)
    broker = _load_broker_views(root)
    high7 = sum(1 for r in next7 if str(r.get("宏观风险")) in ("高", "中高") or int(r.get("重要度") or 0) >= 4)
    citi_count = int(broker.get("citi_count") or 0)
    risk_score = min(100, high7 * 18 + min(25, citi_count * 5) + (8 if not us_snap.get("ok") else 0))
    if risk_score >= 70:
        level = "红灯"
        action = "全球宏观/机构观点扰动偏高；事件前不追后排，现买和打板降权，只看核心右侧确认。"
    elif risk_score >= 38:
        level = "黄灯"
        action = "存在宏观或美股映射扰动；计划票需要9:27/9:35验证，不做无确认追高。"
    else:
        level = "绿/待确认"
        action = "未导入高风险全球事件或暂无强扰动；仍需服从A股主桶、风控和竞价验证。"
    rows = [
        {"模块": "全球宏观七日", "核心": f"7日高相关{high7}个", "状态": level, "动作": action, "边界": "未导入官方/公开日历时不冒充真实日期。"},
        {"模块": "美股/美元/美债快照", "核心": "已导入" if us_snap.get("ok") else "待导入", "状态": us_snap.get("summary_cn"), "动作": "用于早盘门禁和科技映射确认", "边界": us_snap.get("source_cn")},
        {"模块": "花旗/Citi观点", "核心": f"{citi_count}条", "状态": broker.get("summary_cn"), "动作": "高权重线索进入AI过滤/早盘验证", "边界": broker.get("policy_cn")},
    ]
    out = {
        "ok": True,
        "version": VERSION,
        "build": "R9_GLOBAL_MACRO_CITI",
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        "today": _iso(t),
        "summary": {"risk_score": risk_score, "level": level, "action_cn": action, "event_7d": len(next7), "event_30d": len(next30), "high7": high7, "citi_count": citi_count, "us_snapshot_ok": bool(us_snap.get("ok"))},
        "rows": rows,
        "calendar": {"next_7d": next7, "next_30d": next30, "all_rows": events, "default_watchlist": _default_watchlist(t), "source_cn": "导入global_macro_calendar.json/auto.json；无导入则只显示待确认观察清单。"},
        "us_snapshot": us_snap,
        "broker_views": broker,
        "affected_theme_hint": _infer_themes(json.dumps(next7 + broker.get("rows", [])[:10], ensure_ascii=False)),
        "morning_gate_cn": "9:27/9:35早盘验证会读取全球宏观等级和花旗观点：红灯降级追高，黄灯提高承接要求，花旗观点只增加观察权重不直接晋级。",
        "policy_cn": "全球宏观、FOMC、点阵图、CPI/PCE/非农、美股科技财报和花旗观点均为市场环境/线索层，不是交易指令。",
    }
    try:
        _write_json(root / "data" / "market_context" / "global_macro_citi_latest.json", out)
    except Exception:
        pass
    return out
