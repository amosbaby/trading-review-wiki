# -*- coding: utf-8 -*-
"""Event-driven replay and backtest engine for StockMonitor V20.

The module turns daily public events and local market snapshots into research
samples.  It never connects to a broker, never places orders, and never treats
community/news/event text as a buy instruction.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import data_store
from .data_store import clean_code, money, num, pct, read_json, write_json
from .feature_engine import build_workbench
from . import public_crawler

VERSION = "V20.2.12"

C = {
    "date": "\u4e8b\u4ef6\u65e5\u671f",
    "type": "\u4e8b\u4ef6\u7c7b\u578b",
    "code": "\u4ee3\u7801",
    "name": "\u540d\u79f0",
    "theme": "\u9898\u6750",
    "direction": "\u65b9\u5411",
    "summary": "\u4e8b\u4ef6\u6458\u8981",
    "source": "\u6765\u6e90",
    "gate": "\u95e8\u7981",
    "entry": "\u5165\u573a\u4ef7",
    "current": "\u5f53\u524d\u4ef7",
    "current_ret": "\u5f53\u524d\u6536\u76ca",
    "t1": "T+1",
    "t3": "T+3",
    "t5": "T+5",
    "mdd": "\u6700\u5927\u56de\u64a4",
    "result": "\u7ed3\u8bba",
    "failure": "\u8bc1\u4f2a\u539f\u56e0",
    "sample": "\u6837\u672c\u6570",
    "win": "\u80dc\u7387",
    "avg_t1": "\u5e73\u5747T+1",
    "avg_t3": "\u5e73\u5747T+3",
    "avg_t5": "\u5e73\u5747T+5",
    "action": "\u4fdd\u7559\u52a8\u4f5c",
    "yes": "\u662f",
    "no": "\u5426",
}

EVENT_WEIGHTS = {
    "right_side_top": 18,
    "amount_top": 12,
    "limit_or_near_limit": 10,
    "concept_inflow": 10,
    "dragon_tiger": 6,
    "risk_announcement": -22,
    "big_loser": -16,
    "etf_margin": 4,
    "material_linkage": 5,
}


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _date(s: Any, default: str | None = None) -> str:
    txt = str(s or "").strip()
    if not txt and default:
        return default
    if len(txt) >= 10 and txt[4:5] == "-":
        return txt[:10]
    for fmt in ("%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(txt[:10], fmt).strftime("%Y-%m-%d")
        except Exception:
            pass
    return default or today_str()


def _read_jsonl(path: Path, limit: int = 1000) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    try:
        if not path.exists():
            return rows
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    rows.append(obj)
            except Exception:
                continue
            if len(rows) >= limit:
                break
    except Exception:
        return rows
    return rows


def _market_map(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        c = clean_code(r.get("code") or r.get("f12") or r.get("\u4ee3\u7801"))
        if c:
            out[c] = r
    return out


def _row_price(r: Dict[str, Any]) -> float:
    return num(r.get("price") or r.get("\u73b0\u4ef7") or r.get("close") or r.get("f2"))


def _row_low(r: Dict[str, Any]) -> float:
    return num(r.get("low") or r.get("\u6700\u4f4e") or r.get("price") or r.get("\u73b0\u4ef7"))


def _row_name(r: Dict[str, Any]) -> str:
    return str(r.get("name") or r.get("\u540d\u79f0") or r.get("f14") or "")


def _row_theme(r: Dict[str, Any]) -> str:
    return str(r.get("theme_cn") or r.get("theme") or r.get("\u9898\u6750") or r.get("industry") or r.get("f100") or "-")


def _history_files(root: Path) -> List[Path]:
    bases = [
        root / "data" / "market_history",
        root / "stockmonitor_runtime" / "v20" / "history",
    ]
    files: List[Path] = []
    for base in bases:
        if base.exists():
            files.extend([p for p in base.glob("*.json") if p.is_file()])
    return sorted(set(files), key=lambda p: p.name)


def _snapshot_date(path: Path, obj: Any) -> str:
    if isinstance(obj, dict):
        for k in ("trading_date", "date", "generated_at", "updated_at"):
            if obj.get(k):
                return _date(obj.get(k))
    stem = path.stem
    return _date(stem[:10])


def _extract_snapshot_rows(obj: Any) -> List[Dict[str, Any]]:
    rows = data_store.extract_rows(obj)
    out: List[Dict[str, Any]] = []
    seen = set()
    for r in rows:
        nr = data_store.normalize_row(r)
        if not nr:
            continue
        c = nr.get("code")
        if c in seen:
            continue
        seen.add(c)
        out.append(nr)
    return out


def load_history(root: Path) -> List[Dict[str, Any]]:
    hist: List[Dict[str, Any]] = []
    for p in _history_files(root):
        obj = read_json(p, {}) or {}
        rows = _extract_snapshot_rows(obj)
        if not rows:
            continue
        hist.append({"date": _snapshot_date(p, obj), "path": str(p), "rows": rows, "map": _market_map(rows)})
    hist.sort(key=lambda x: str(x.get("date") or ""))
    dedup: List[Dict[str, Any]] = []
    for h in hist:
        if dedup and dedup[-1].get("date") == h.get("date"):
            dedup[-1] = h
        else:
            dedup.append(h)
    return dedup


def archive_current_snapshot(root: Path, rows: List[Dict[str, Any]] | None = None, meta: Dict[str, Any] | None = None, label: str = "manual") -> Dict[str, Any]:
    if rows is None:
        rows, meta = data_store.read_market_rows(root)
    rows = rows or []
    meta = meta or {}
    if len(rows) < 100:
        return {"ok": False, "version": VERSION, "count": len(rows), "message_cn": "\u5f53\u524d\u5feb\u7167\u4e0d\u8db3\uff0c\u672a\u5199\u5165\u5386\u53f2\u5207\u7247\u3002"}
    d = today_str()
    hhmm = datetime.now().strftime("%H%M")
    payload = {
        "ok": True,
        "version": VERSION,
        "trading_date": d,
        "generated_at": now_iso(),
        "archive_label": label,
        "source_meta": meta,
        "full_market_count": len(rows),
        "rows": rows,
        "safety_cn": "\u672c\u5730\u5386\u53f2\u5207\u7247\uff0c\u7528\u4e8e\u4fe1\u53f7\u56de\u6d4b\u4e0e\u590d\u76d8\uff0c\u4e0d\u4e0b\u5355\u3002",
    }
    day_path = root / "data" / "market_history" / f"{d}.json"
    intraday_path = root / "data" / "market_intraday" / d / f"{hhmm}.json"
    runtime_path = root / "stockmonitor_runtime" / "v20" / "history" / f"{d}.json"
    for p in (day_path, intraday_path, runtime_path):
        write_json(p, payload)
    return {"ok": True, "version": VERSION, "count": len(rows), "daily_path": str(day_path), "intraday_path": str(intraday_path), "message_cn": "\u5df2\u5c06\u5f53\u524d\u5168\u5e02\u573a\u5feb\u7167\u5f52\u6863\uff0c\u540e\u7eed\u53ef\u505aT+1/T+3/T+5\u56de\u586b\u3002"}


def _make_event(event_date: str, event_type: str, code: str, name: str, theme: str, summary: str, source: str, direction: str = "observe", evidence: Dict[str, Any] | None = None) -> Dict[str, Any]:
    code = clean_code(code)
    return {
        "event_date": _date(event_date),
        "event_type": event_type,
        "code": code,
        "name": name,
        "theme": theme or "-",
        "summary": summary,
        "source": source,
        "direction": direction,
        "evidence": evidence or {},
        "created_at": now_iso(),
    }


def _theme_hit(a: str, b: str) -> bool:
    aa = str(a or "").replace("/", " ")
    bb = str(b or "").replace("/", " ")
    if not aa or not bb or aa == "-" or bb == "-":
        return False
    if aa in bb or bb in aa:
        return True
    aset = {x for x in aa.replace("-", " ").split() if len(x) >= 2}
    bset = {x for x in bb.replace("-", " ").split() if len(x) >= 2}
    return bool(aset & bset)


def _events_from_current_market(rows: List[Dict[str, Any]], d: str) -> List[Dict[str, Any]]:
    ev: List[Dict[str, Any]] = []
    top_score = sorted(rows, key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)[:60]
    top_gain = sorted(rows, key=lambda r: (num(r.get("change_pct")), num(r.get("amount"))), reverse=True)[:50]
    top_amount = sorted(rows, key=lambda r: num(r.get("amount")), reverse=True)[:40]
    big_loser = sorted(rows, key=lambda r: num(r.get("change_pct")))[:30]
    for r in top_score:
        ev.append(_make_event(d, "right_side_top", r.get("code"), _row_name(r), _row_theme(r), "\u53f3\u4fa7\u8bc4\u5206Top\u5019\u9009\uff0c\u9700\u770b\u5e02\u573a\u95e8\u7981\u548c\u4e3b\u6876\u6301\u7eed\u6027", "local_snapshot", "long_watch", r))
    for r in top_gain:
        et = "limit_or_near_limit" if num(r.get("change_pct")) >= 9.2 else "daily_gainer"
        ev.append(_make_event(d, et, r.get("code"), _row_name(r), _row_theme(r), "\u5f53\u65e5\u6da8\u5e45\u524d\u5217\uff1a" + pct(r.get("change_pct")), "local_snapshot", "long_watch", r))
    for r in top_amount:
        ev.append(_make_event(d, "amount_top", r.get("code"), _row_name(r), _row_theme(r), "\u5f53\u65e5\u6210\u4ea4\u989d\u524d\u5217\uff1a" + money(r.get("amount")), "local_snapshot", "observe", r))
    for r in big_loser:
        if num(r.get("change_pct")) <= -5:
            ev.append(_make_event(d, "big_loser", r.get("code"), _row_name(r), _row_theme(r), "\u5f53\u65e5\u8d1f\u53cd\u9988\u524d\u5217\uff1a" + pct(r.get("change_pct")), "local_snapshot", "risk_watch", r))
    return ev


def _expand_theme_events(root: Path, rows: List[Dict[str, Any]], event_date: str, theme: str, event_type: str, summary: str, source: str, limit: int = 8) -> List[Dict[str, Any]]:
    candidates = [r for r in rows if _theme_hit(theme, _row_theme(r))]
    candidates.sort(key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)
    return [_make_event(event_date, event_type, r.get("code"), _row_name(r), _row_theme(r), summary, source, "theme_watch", {"theme_source": theme, "row": r}) for r in candidates[:limit]]


def load_recent_events(root: Path, rows: List[Dict[str, Any]], workbench: Dict[str, Any] | None = None, lookback_days: int = 20) -> List[Dict[str, Any]]:
    workbench = workbench or {}
    d = today_str()
    cutoff = datetime.now() - timedelta(days=lookback_days)
    events: List[Dict[str, Any]] = []
    events.extend(_events_from_current_market(rows, d))

    ds = root / "data_sources"
    # Dragon tiger list.
    obj = read_json(ds / "dragon_tiger.auto.json", {}) or {}
    for item in (obj.get("items") or [])[:300]:
        code = clean_code(item.get("code") or item.get("SECURITY_CODE"))
        if not code:
            continue
        ed = _date(item.get("date") or item.get("TRADE_DATE"), d)
        try:
            if datetime.strptime(ed, "%Y-%m-%d") < cutoff:
                continue
        except Exception:
            pass
        events.append(_make_event(ed, "dragon_tiger", code, item.get("name") or item.get("SECURITY_NAME_ABBR") or code, "-", "\u9f99\u864e\u699c/\u5f02\u52a8\u7406\u7531\uff1a" + str(item.get("reason") or ""), "dragon_tiger_public", "observe", item))

    # Risk announcements.
    for item in _read_jsonl(ds / "risk_events.auto.jsonl", 500):
        code = clean_code(item.get("code") or item.get("secCode"))
        if not code:
            continue
        ed = _date(item.get("date"), d)
        try:
            if datetime.strptime(ed, "%Y-%m-%d") < cutoff:
                continue
        except Exception:
            pass
        events.append(_make_event(ed, "risk_announcement", code, item.get("name") or code, "-", str(item.get("event_type") or "\u98ce\u9669\u516c\u544a") + "\uff1a" + str(item.get("summary") or ""), "cninfo_public", "risk_watch", item))

    # ETF/margin public rows.
    obj = read_json(ds / "etf_margin.auto.json", {}) or {}
    for item in (obj.get("items") or [])[:160]:
        code = clean_code(item.get("code"))
        if not code:
            continue
        events.append(_make_event(_date(item.get("updated_at"), d), "etf_margin", code, item.get("name") or code, "-", "ETF/\u4e24\u878d\u516c\u5f00\u884c\u60c5\u6216\u660e\u7ec6\u5f02\u52a8", "etf_margin_public", "observe", item))

    # Concept flow slices.
    cf_root = root / "data" / "concept_flow"
    if cf_root.exists():
        dirs = sorted([p for p in cf_root.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)[:lookback_days]
        for day_dir in dirs:
            ed = _date(day_dir.name, d)
            for fname in ("1500.final.json", "latest.json", "latest.public_auto.json", "latest.provisional.json"):
                p = day_dir / fname
                if not p.exists():
                    continue
                obj = read_json(p, {}) or {}
                for item in (obj.get("top_inflow") or obj.get("rows") or [])[:20]:
                    theme = str(item.get("concept") or item.get("name") or item.get("\u9898\u6750") or "")
                    if not theme:
                        continue
                    summary = "\u6982\u5ff5/\u884c\u4e1a\u8d44\u91d1\u6d41\u5165\uff1a" + theme + " " + money(item.get("net_inflow"))
                    events.extend(_expand_theme_events(root, rows, ed, theme, "concept_inflow", summary, "concept_flow_public", 6))
                break

    # Materials / futures linkage.
    obj = read_json(ds / "futures_materials.auto.json", {}) or {}
    for item in (obj.get("items") or [])[:80]:
        theme = str(item.get("industry_map") or item.get("name") or "")
        if not theme:
            continue
        summary = "\u671f\u8d27/\u6750\u6599\u94fe\u6761\u7ebf\u7d22\uff1a" + str(item.get("name") or "") + " -> " + theme
        events.extend(_expand_theme_events(root, rows, _date(item.get("updated_at"), d), theme, "material_linkage", summary, "futures_materials_public", 5))

    # De-duplicate.
    out: List[Dict[str, Any]] = []
    seen = set()
    market = _market_map(rows)
    buckets = workbench.get("theme_buckets") or []
    main_bucket = str((buckets[0] or {}).get("\u9898\u6750") or "") if buckets else ""
    risk_score = num((workbench.get("market_metrics") or {}).get("risk_score"))
    for e in events:
        code = clean_code(e.get("code"))
        q = market.get(code) or {}
        if q:
            e["name"] = e.get("name") or _row_name(q)
            if e.get("theme") in ("", "-"):
                e["theme"] = _row_theme(q)
            e["current_price"] = _row_price(q)
            e["current_change_pct"] = num(q.get("change_pct"))
            e["right_side_score"] = num(q.get("right_side_score"))
            e["amount"] = num(q.get("amount"))
        score = 50 + EVENT_WEIGHTS.get(str(e.get("event_type")), 0)
        if main_bucket and _theme_hit(main_bucket, str(e.get("theme"))):
            score += 8
        score += min(15, max(0, num(e.get("right_side_score")) - 70) / 2)
        if risk_score >= 65:
            score -= 10
        if e.get("direction") == "risk_watch":
            score = min(score, 38)
        e["event_score"] = round(max(0, min(100, score)), 2)
        if e.get("direction") == "risk_watch":
            e["gate_decision_cn"] = "\u98ce\u9669\u4e8b\u4ef6\uff1a\u7981\u6b62\u5f53\u4f5c\u4e70\u70b9\uff0c\u53ea\u505a\u8bc1\u4f2a/\u964d\u4ed3\u95e8\u7981"
        elif e["event_score"] >= 72:
            e["gate_decision_cn"] = "\u901a\u8fc7\u521d\u7b5b\uff1a\u53ea\u5141\u8bb8\u53f3\u4fa7\u786e\u8ba4\uff0c\u7b49\u5f85\u627f\u63a5\u548c\u8bc1\u4f2a\u70b9"
        else:
            e["gate_decision_cn"] = "\u89c2\u5bdf/\u964d\u6743\uff1a\u6837\u672c\u6216\u73af\u5883\u4e0d\u591f\u5f3a"
        key = (e.get("event_date"), e.get("event_type"), code, e.get("theme"), e.get("source"))
        if key in seen:
            continue
        seen.add(key)
        out.append(e)
    out.sort(key=lambda x: (str(x.get("event_date") or ""), num(x.get("event_score")), num(x.get("amount"))), reverse=True)
    return out[:800]


def _find_entry_index(hist: List[Dict[str, Any]], event_date: str, code: str) -> int | None:
    for i, h in enumerate(hist):
        if str(h.get("date")) >= event_date and code in (h.get("map") or {}):
            return i
    return None


def _fmt_ret(v: Any) -> str:
    x = num(v, 999999)
    if x == 999999:
        return "-"
    return f"{x:.2f}%"


def _ret(entry: float, price: float) -> float | None:
    if entry > 0 and price > 0:
        return (price / entry - 1) * 100
    return None


def backtest_events(root: Path, events: List[Dict[str, Any]], max_events: int = 600) -> Dict[str, Any]:
    hist = load_history(root)
    rows: List[Dict[str, Any]] = []
    for e in events[:max_events]:
        code = clean_code(e.get("code"))
        if not code:
            continue
        idx = _find_entry_index(hist, str(e.get("event_date") or today_str()), code)
        if idx is None:
            rows.append(_result_row(e, None, None, {}, "pending_no_history"))
            continue
        h0 = hist[idx]
        q0 = (h0.get("map") or {}).get(code) or {}
        entry = _row_price(q0)
        calc: Dict[str, Any] = {"entry_date": h0.get("date"), "entry_price": entry}
        rets: Dict[str, float | None] = {}
        lows: List[float] = []
        for n in (1, 3, 5):
            j = idx + n
            if j < len(hist):
                qn = (hist[j].get("map") or {}).get(code) or {}
                rets[f"t{n}"] = _ret(entry, _row_price(qn))
            else:
                rets[f"t{n}"] = None
        for h in hist[idx:min(len(hist), idx + 6)]:
            q = (h.get("map") or {}).get(code) or {}
            lo = _row_low(q)
            if lo > 0:
                lows.append(lo)
        calc.update(rets)
        if entry > 0 and lows:
            calc["max_drawdown_pct"] = (min(lows) / entry - 1) * 100
        rows.append(_result_row(e, h0, q0, calc, "labeled"))
    return _summarize_results(root, rows, hist)


def _result_row(e: Dict[str, Any], h0: Dict[str, Any] | None, q0: Dict[str, Any] | None, calc: Dict[str, Any], status: str) -> Dict[str, Any]:
    entry = num(calc.get("entry_price"))
    cur = num(e.get("current_price")) or (_row_price(q0 or {}) if q0 else 0)
    current_ret = _ret(entry, cur) if entry and cur else None
    t1, t3, t5 = calc.get("t1"), calc.get("t3"), calc.get("t5")
    mdd = calc.get("max_drawdown_pct")
    result = "\u5f85\u56de\u586b"
    failure = "\u7f3a\u5c11\u8fde\u7eed\u5386\u53f2\u5207\u7247"
    if status == "labeled":
        vals = [x for x in (t1, t3, t5, current_ret) if x is not None]
        if e.get("direction") == "risk_watch":
            result = "\u98ce\u9669\u9a8c\u8bc1" if any(x <= -3 for x in vals) else "\u98ce\u9669\u5f85\u9a8c\u8bc1"
            failure = "\u98ce\u9669\u4e8b\u4ef6\u53ea\u80fd\u7528\u4e8e\u56de\u907f/\u8bc1\u4f2a\uff0c\u4e0d\u80fd\u5f53\u4e70\u70b9"
        elif t1 is None and t3 is None and t5 is None:
            result = "\u5f85T+1/T+3/T+5\u56de\u586b"
            failure = "\u6837\u672c\u5df2\u5165\u5e93\uff0c\u7b49\u540e\u7eed\u5feb\u7167"
        elif any(x is not None and x <= -5 for x in (mdd, t1, t3)):
            result = "\u5931\u8d25/\u964d\u6743"
            failure = "\u4e8b\u4ef6\u540e\u627f\u63a5\u4e0d\u8db3\u6216\u4e3b\u6876\u8bc1\u4f2a\uff0c\u4e0b\u6b21\u8981\u964d\u6743"
        elif any(x is not None and x > 0 for x in (t1, t3, t5, current_ret)):
            result = "\u6709\u6548/\u7ee7\u7eed\u89c2\u5bdf"
            failure = "\u6682\u65e0\u8bc1\u4f2a\uff0c\u9700\u7ee7\u7eed\u770b\u56de\u64a4\u548c\u4e3b\u6876\u5ef6\u7eed"
        else:
            result = "\u65e0\u6548/\u7b49\u5f85\u66f4\u591a\u6837\u672c"
            failure = "\u672a\u8dd1\u51fa\u4f18\u52bf\u6536\u76ca"
    return {
        "event_date": e.get("event_date"),
        "event_type": e.get("event_type"),
        "code": clean_code(e.get("code")),
        "name": e.get("name"),
        "theme": e.get("theme"),
        "direction": e.get("direction"),
        "summary": e.get("summary"),
        "source": e.get("source"),
        "event_score": e.get("event_score"),
        "gate_decision_cn": e.get("gate_decision_cn"),
        "entry_date": calc.get("entry_date") or "-",
        "entry_price": entry or "-",
        "current_price": cur or "-",
        "current_return_pct": round(current_ret, 3) if current_ret is not None else "-",
        "t1_return_pct": round(t1, 3) if t1 is not None else "-",
        "t3_return_pct": round(t3, 3) if t3 is not None else "-",
        "t5_return_pct": round(t5, 3) if t5 is not None else "-",
        "max_drawdown_pct": round(mdd, 3) if mdd is not None else "-",
        "result_cn": result,
        "failure_reason": failure,
        "label_status": status,
    }


def _summarize_results(root: Path, result_rows: List[Dict[str, Any]], hist: List[Dict[str, Any]]) -> Dict[str, Any]:
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in result_rows:
        groups[str(r.get("event_type") or "unknown")].append(r)
    summary_rows: List[Dict[str, Any]] = []
    for et, xs in groups.items():
        def vals(k: str) -> List[float]:
            out: List[float] = []
            for x in xs:
                v = num(x.get(k), 999999)
                if v != 999999:
                    out.append(v)
            return out
        t1, t3, t5 = vals("t1_return_pct"), vals("t3_return_pct"), vals("t5_return_pct")
        base = t1 or t3 or t5
        win = sum(1 for x in base if x > 0)
        avg1 = sum(t1) / len(t1) if t1 else 0.0
        avg3 = sum(t3) / len(t3) if t3 else 0.0
        avg5 = sum(t5) / len(t5) if t5 else 0.0
        action = "\u6837\u672c\u4e0d\u8db3\uff0c\u7ee7\u7eed\u6536\u96c6"
        if len(base) >= 20:
            action = "\u4fdd\u7559/\u63d0\u9ad8\u6743\u91cd" if (avg1 + avg3 + avg5) > 0 else "\u964d\u6743/\u52a0\u5165\u8fc7\u6ee4"
        summary_rows.append({
            C["type"]: et,
            C["sample"]: len(xs),
            C["win"]: f"{(win / max(1, len(base)) * 100):.1f}%" if base else "-",
            C["avg_t1"]: _fmt_ret(avg1) if t1 else "-",
            C["avg_t3"]: _fmt_ret(avg3) if t3 else "-",
            C["avg_t5"]: _fmt_ret(avg5) if t5 else "-",
            C["action"]: action,
        })
    summary_rows.sort(key=lambda x: int(x.get(C["sample"]) or 0), reverse=True)
    pending = sum(1 for r in result_rows if str(r.get("result_cn") or "").startswith("\u5f85"))
    labeled = len(result_rows) - pending
    return {
        "ok": True,
        "version": VERSION,
        "history_snapshot_count": len(hist),
        "event_count": len(result_rows),
        "labeled_count": labeled,
        "pending_count": pending,
        "summary_rows": summary_rows,
        "result_rows": result_rows[:500],
        "history_dates": [h.get("date") for h in hist[-12:]],
        "status_cn": "\u5df2\u5c06\u5f53\u5929/\u8fd1\u671f\u4e8b\u4ef6\u8f6c\u6210\u53ef\u56de\u586b\u6837\u672c\uff1b\u5386\u53f2\u5207\u7247\u8d8a\u591a\uff0cT+1/T+3/T+5\u8d8a\u5b8c\u6574\u3002",
        "safety_cn": "\u53ea\u505a\u56de\u6d4b/\u590d\u76d8/\u8bc1\u4f2a\uff1b\u4e0d\u8bfb\u5238\u5546\u3001\u4e0d\u8bfb\u8d26\u6237\u3001\u4e0d\u81ea\u52a8\u4e0b\u5355\u3002",
    }


def _display_results(rows: List[Dict[str, Any]], limit: int = 120) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in rows[:limit]:
        out.append({
            C["date"]: r.get("event_date"),
            C["type"]: r.get("event_type"),
            C["code"]: r.get("code"),
            C["name"]: r.get("name"),
            C["theme"]: r.get("theme"),
            C["direction"]: r.get("direction"),
            C["gate"]: r.get("gate_decision_cn"),
            C["entry"]: r.get("entry_price"),
            C["current"]: r.get("current_price"),
            C["current_ret"]: _fmt_ret(r.get("current_return_pct")),
            C["t1"]: _fmt_ret(r.get("t1_return_pct")),
            C["t3"]: _fmt_ret(r.get("t3_return_pct")),
            C["t5"]: _fmt_ret(r.get("t5_return_pct")),
            C["mdd"]: _fmt_ret(r.get("max_drawdown_pct")),
            C["result"]: r.get("result_cn"),
            C["failure"]: r.get("failure_reason"),
        })
    return out


def _display_events(events: List[Dict[str, Any]], limit: int = 120) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for e in events[:limit]:
        out.append({
            C["date"]: e.get("event_date"),
            C["type"]: e.get("event_type"),
            C["code"]: e.get("code"),
            C["name"]: e.get("name"),
            C["theme"]: e.get("theme"),
            C["direction"]: e.get("direction"),
            C["summary"]: e.get("summary"),
            C["source"]: e.get("source"),
            "score": e.get("event_score"),
            C["gate"]: e.get("gate_decision_cn"),
        })
    return out


def _latest_report(root: Path) -> Dict[str, Any]:
    return read_json(root / "data" / "event_backtest" / "latest.json", {}) or {}


def event_backtest_suite(root: Path, rows: List[Dict[str, Any]] | None = None, workbench: Dict[str, Any] | None = None, lookback_days: int = 20) -> Dict[str, Any]:
    if rows is None:
        rows, meta = data_store.read_market_rows(root)
    else:
        meta = {}
    if workbench is None:
        workbench = build_workbench(root, rows or [], meta or {}, limit=120)
    events = load_recent_events(root, rows or [], workbench, lookback_days=lookback_days)
    back = backtest_events(root, events)
    latest = _latest_report(root)
    suite = {
        "ok": True,
        "version": VERSION,
        "market_count": len(rows or []),
        "event_count": len(events),
        "history_snapshot_count": back.get("history_snapshot_count"),
        "labeled_count": back.get("labeled_count"),
        "pending_count": back.get("pending_count"),
        "summary_rows": back.get("summary_rows") or [],
        "event_rows": _display_events(events),
        "result_rows": _display_results(back.get("result_rows") or []),
        "raw_result_rows": back.get("result_rows") or [],
        "history_dates": back.get("history_dates") or [],
        "last_auto_run": latest.get("generated_at") or "",
        "last_report_path": latest.get("report_path") or "",
        "status_cn": back.get("status_cn"),
        "safety_cn": back.get("safety_cn"),
        "next_actions_cn": [
            "\u76d8\u524d\u5237\u65b0\u5feb\u7167\uff0c\u76d8\u540e\u5f52\u6863final\uff0c\u81f3\u5c1160\u4e2a\u4ea4\u6613\u65e5\u540e\u518d\u8bc4\u4f30\u7b56\u7565\u7a33\u5b9a\u6027\u3002",
            "\u98ce\u9669\u516c\u544a/\u5927\u8dcc/\u9ad8\u4f4d\u4e00\u81f4\u6837\u672c\u8981\u5355\u72ec\u505a\u8bc1\u4f2a\u5e93\uff0c\u4e0d\u4e0e\u53f3\u4fa7\u4e70\u70b9\u6df7\u5728\u4e00\u8d77\u3002",
            "\u6bcf\u65e5\u81ea\u52a8\u8dd1\u4e00\u6b21\uff1a\u5237\u884c\u60c5 -> \u91c7\u516c\u5f00\u6e90 -> \u5f52\u6863 -> \u4e8b\u4ef6\u56de\u6d4b -> \u590d\u76d8\u62a5\u544a\u3002",
        ],
    }
    return suite


def _write_report(root: Path, suite: Dict[str, Any]) -> Dict[str, Any]:
    d = today_str()
    out_dir = root / "reports" / "event_backtest"
    data_dir = root / "data" / "event_backtest"
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"{d}_event_backtest_review.md"
    json_path = data_dir / f"{d}_event_backtest_review.json"
    lines = []
    lines.append(f"# StockMonitor {VERSION} Event Backtest Review")
    lines.append("")
    lines.append(f"Generated: {now_iso()}")
    lines.append("")
    lines.append("## Summary")
    lines.append(f"- Market rows: {suite.get('market_count')}")
    lines.append(f"- Events: {suite.get('event_count')}")
    lines.append(f"- History snapshots: {suite.get('history_snapshot_count')}")
    lines.append(f"- Labeled: {suite.get('labeled_count')} / Pending: {suite.get('pending_count')}")
    lines.append("")
    lines.append("## Event Type Scorecard")
    for r in suite.get("summary_rows") or []:
        lines.append(f"- {r.get(C['type'])}: samples={r.get(C['sample'])}, win={r.get(C['win'])}, avg_T1={r.get(C['avg_t1'])}, action={r.get(C['action'])}")
    lines.append("")
    lines.append("## Recent Results")
    for r in (suite.get("result_rows") or [])[:80]:
        lines.append(f"- {r.get(C['date'])} {r.get(C['code'])} {r.get(C['name'])} {r.get(C['type'])}: T1={r.get(C['t1'])}, T3={r.get(C['t3'])}, result={r.get(C['result'])}, reason={r.get(C['failure'])}")
    lines.append("")
    lines.append("Safety: research/backtest only. No broker, no account, no auto order.")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    payload = dict(suite)
    payload.update({"generated_at": now_iso(), "report_path": str(md_path), "json_path": str(json_path)})
    write_json(json_path, payload)
    write_json(data_dir / "latest.json", payload)
    return {"ok": True, "version": VERSION, "report_path": str(md_path), "json_path": str(json_path), "message_cn": "\u4e8b\u4ef6\u56de\u6d4b\u590d\u76d8\u62a5\u544a\u5df2\u751f\u6210\u3002"}


def auto_event_backtest(root: Path, refresh: bool = False, crawl: bool = True, archive: bool = True) -> Dict[str, Any]:
    steps: List[Dict[str, Any]] = []
    if refresh:
        try:
            steps.append({"step": "refresh_market", "result": data_store.refresh_market_snapshot(root)})
        except Exception as exc:
            steps.append({"step": "refresh_market", "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    if crawl:
        try:
            steps.append({"step": "crawl_public_sources", "result": public_crawler.run_crawlers(root, targets="all", timeout=6.0)})
        except Exception as exc:
            steps.append({"step": "crawl_public_sources", "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    rows, meta = data_store.read_market_rows(root)
    if archive:
        steps.append({"step": "archive_snapshot", "result": archive_current_snapshot(root, rows, meta, label="auto_event_backtest")})
    wb = build_workbench(root, rows, meta, limit=140)
    suite = event_backtest_suite(root, rows, wb)
    rep = _write_report(root, suite)
    return {"ok": True, "version": VERSION, "generated_at": now_iso(), "steps": steps, "suite": suite, "report": rep, "message_cn": "\u81ea\u52a8\u4e8b\u4ef6\u56de\u6d4b\u5df2\u5b8c\u6210\uff1a\u91c7\u96c6/\u5f52\u6863/\u9a8c\u8bc1/\u590d\u76d8\u62a5\u544a\u3002"}
