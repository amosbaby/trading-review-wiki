# -*- coding: utf-8 -*-
"""Manual personal editor for V20.2.13.

Local-first editor for watchlist, positions, trade plans and today's trade records.
It only writes local JSON files; it never connects to a broker or sends orders.
"""
from __future__ import annotations

from datetime import datetime
import re
from pathlib import Path
from typing import Any, Dict, List

from . import data_store
from .data_store import clean_code, num, read_json, write_json

VERSION = "V20.2.13"


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _cfg_dir(root: Path) -> Path:
    return root / "configs" / "legacy_selected"


def paths(root: Path, trade_date: str | None = None) -> Dict[str, Path]:
    d = trade_date or today_str()
    return {
        "watchlist": _cfg_dir(root) / "watchlist.json",
        "positions": _cfg_dir(root) / "positions.json",
        "plans": _cfg_dir(root) / "trade_plans.json",
        "trades": root / "data" / "personal_trades" / f"{d}.json",
    }


COLL_META: Dict[str, Dict[str, str]] = {
    "watchlist": {"key": "watchlist", "label": "自选"},
    "positions": {"key": "positions", "label": "持仓"},
    "plans": {"key": "plans", "label": "交易计划"},
    "trades": {"key": "trades", "label": "今日交易"},
}


def _empty_obj(collection: str, trade_date: str | None = None) -> Dict[str, Any]:
    key = COLL_META[collection]["key"]
    obj: Dict[str, Any] = {"version": "V20_2_13_QUICK_RECORD_EDITOR", "updated_at": "", key: []}
    if collection == "trades":
        obj["trade_date"] = trade_date or today_str()
    return obj


def _read_collection(root: Path, collection: str, trade_date: str | None = None) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    if collection not in COLL_META:
        raise ValueError(f"invalid_collection:{collection}")
    path = paths(root, trade_date).get(collection)
    assert path is not None
    obj = read_json(path, None)
    if not isinstance(obj, dict):
        obj = _empty_obj(collection, trade_date)
    key = COLL_META[collection]["key"]
    items = obj.get(key)
    if not isinstance(items, list):
        items = []
    clean_items = [x for x in items if isinstance(x, dict)]
    return obj, clean_items


def _backup(path: Path) -> None:
    try:
        if path.exists() and path.is_file():
            bdir = path.parent / "_backup"
            bdir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            (bdir / f"{path.stem}_{ts}{path.suffix}").write_text(path.read_text(encoding="utf-8-sig", errors="replace"), encoding="utf-8")
    except Exception:
        pass


def _write_collection(root: Path, collection: str, obj: Dict[str, Any], items: List[Dict[str, Any]], trade_date: str | None = None) -> Path:
    path = paths(root, trade_date)[collection]
    key = COLL_META[collection]["key"]
    obj = dict(obj) if isinstance(obj, dict) else _empty_obj(collection, trade_date)
    obj["version"] = "V20_2_13_QUICK_RECORD_EDITOR"
    obj["updated_at"] = now_iso()
    if collection == "trades":
        obj["trade_date"] = trade_date or today_str()
    obj[key] = items
    _backup(path)
    write_json(path, obj)
    return path


def _clean_text(v: Any, max_len: int = 300) -> str:
    return str(v or "").strip()[:max_len]


def _money(v: Any) -> float:
    x = num(v, 0.0)
    return round(x, 4)


def _normalize_item(collection: str, raw: Dict[str, Any], old: Dict[str, Any] | None = None) -> Dict[str, Any]:
    old = old or {}
    r = dict(old)
    if collection == "watchlist":
        r.update({
            "code": clean_code(raw.get("code") or raw.get("代码") or old.get("code") or old.get("代码")),
            "name": _clean_text(raw.get("name") or raw.get("名称") or old.get("name") or old.get("名称"), 80),
            "group": _clean_text(raw.get("group") or raw.get("分组") or raw.get("theme") or old.get("group") or old.get("分组"), 80),
            "plan": _clean_text(raw.get("plan") or raw.get("计划") or old.get("plan") or old.get("计划"), 300),
            "note": _clean_text(raw.get("note") or raw.get("备注") or old.get("note") or old.get("备注"), 500),
        })
    elif collection == "positions":
        r.update({
            "code": clean_code(raw.get("code") or raw.get("代码") or old.get("code") or old.get("代码")),
            "name": _clean_text(raw.get("name") or raw.get("名称") or old.get("name") or old.get("名称"), 80),
            "shares": _money(raw.get("shares") or raw.get("数量") or raw.get("qty") or old.get("shares") or old.get("数量")),
            "cost": _money(raw.get("cost") or raw.get("成本") or raw.get("cost_price") or old.get("cost") or old.get("成本")),
            "note": _clean_text(raw.get("note") or raw.get("备注") or old.get("note") or old.get("备注"), 500),
        })
    elif collection == "plans":
        r.update({
            "code": clean_code(raw.get("code") or raw.get("代码") or old.get("code") or old.get("代码")),
            "name": _clean_text(raw.get("name") or raw.get("名称") or old.get("name") or old.get("名称"), 80),
            "direction": _clean_text(raw.get("direction") or raw.get("方向") or old.get("direction") or old.get("方向") or "观察", 40),
            "condition": _clean_text(raw.get("condition") or raw.get("条件") or raw.get("trigger") or old.get("condition") or old.get("条件"), 500),
            "invalid": _clean_text(raw.get("invalid") or raw.get("失效") or raw.get("stop") or old.get("invalid") or old.get("失效"), 300),
            "note": _clean_text(raw.get("note") or raw.get("备注") or old.get("note") or old.get("备注"), 500),
        })
    elif collection == "trades":
        shares = _money(raw.get("shares") or raw.get("数量") or raw.get("qty") or old.get("shares") or old.get("数量"))
        price = _money(raw.get("price") or raw.get("成交价") or old.get("price") or old.get("成交价"))
        amount = round(shares * price, 2) if shares and price else _money(raw.get("amount") or old.get("amount"))
        r.update({
            "time": _clean_text(raw.get("time") or raw.get("时间") or old.get("time") or datetime.now().strftime("%H:%M"), 20),
            "code": clean_code(raw.get("code") or raw.get("代码") or old.get("code") or old.get("代码")),
            "name": _clean_text(raw.get("name") or raw.get("名称") or old.get("name") or old.get("名称"), 80),
            "action": _clean_text(raw.get("action") or raw.get("方向") or raw.get("side") or old.get("action") or old.get("方向") or "观察", 40),
            "shares": shares,
            "price": price,
            "amount": amount,
            "reason": _clean_text(raw.get("reason") or raw.get("理由") or old.get("reason") or old.get("理由"), 500),
            "result": _clean_text(raw.get("result") or raw.get("结果") or raw.get("review") or old.get("result") or old.get("结果"), 500),
            "tag": _clean_text(raw.get("tag") or raw.get("标签") or old.get("tag") or old.get("标签") or "manual", 80),
        })
    else:
        raise ValueError(f"invalid_collection:{collection}")
    if not r.get("created_at"):
        r["created_at"] = now_iso()
    r["updated_at"] = now_iso()
    return r


def _display_rows(collection: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for i, x in enumerate(items):
        if collection == "watchlist":
            rows.append({"_index": i, "序号": i + 1, "代码": x.get("code") or x.get("代码") or "", "名称": x.get("name") or x.get("名称") or "", "分组": x.get("group") or x.get("分组") or "", "计划": x.get("plan") or x.get("计划") or "", "备注": x.get("note") or x.get("备注") or ""})
        elif collection == "positions":
            rows.append({"_index": i, "序号": i + 1, "代码": x.get("code") or x.get("代码") or "", "名称": x.get("name") or x.get("名称") or "", "数量": x.get("shares") or x.get("数量") or "", "成本": x.get("cost") or x.get("成本") or "", "备注": x.get("note") or x.get("备注") or ""})
        elif collection == "plans":
            rows.append({"_index": i, "序号": i + 1, "代码": x.get("code") or x.get("代码") or "", "名称": x.get("name") or x.get("名称") or "", "方向": x.get("direction") or x.get("方向") or "", "条件": x.get("condition") or x.get("条件") or "", "失效": x.get("invalid") or x.get("失效") or "", "备注": x.get("note") or x.get("备注") or ""})
        elif collection == "trades":
            rows.append({"_index": i, "序号": i + 1, "时间": x.get("time") or "", "代码": x.get("code") or "", "名称": x.get("name") or "", "方向": x.get("action") or "", "数量": x.get("shares") or "", "成交价": x.get("price") or "", "金额": x.get("amount") or "", "理由": x.get("reason") or "", "结果/复盘": x.get("result") or "", "标签": x.get("tag") or ""})
    return rows


def suite(root: Path, trade_date: str | None = None) -> Dict[str, Any]:
    d = trade_date or today_str()
    out: Dict[str, Any] = {"ok": True, "version": VERSION, "trade_date": d, "manual_edit_enabled": True, "no_broker": True, "no_auto_order": True}
    p = paths(root, d)
    counts: Dict[str, int] = {}
    for collection in ("watchlist", "positions", "plans", "trades"):
        _, items = _read_collection(root, collection, d)
        rows = _display_rows(collection, items)
        out[collection if collection != "trades" else "today_trades"] = rows
        counts[collection] = len(rows)
    out["summary"] = {
        "watchlist_count": counts.get("watchlist", 0),
        "positions_count": counts.get("positions", 0),
        "plans_count": counts.get("plans", 0),
        "today_trades_count": counts.get("trades", 0),
    }
    out["edit_paths"] = {k: str(v) for k, v in p.items()}
    out["message_cn"] = "已启用页面手动编辑和快捷录入：支持名称/代码自动匹配、自然语言一行记录、批量粘贴；只写入本地文件，不连接券商、不自动下单。"
    return out



def _resolve_stock(root: Path, raw: Dict[str, Any]) -> Dict[str, Any]:
    """Fill code/name from current market snapshot when the user typed only a name or only a code.

    This is intentionally local-first and read-only; it does not query broker/account data.
    """
    out = dict(raw or {})
    code0 = clean_code(out.get("code") or out.get("代码") or "")
    name0 = str(out.get("name") or out.get("名称") or "").strip()
    q = code0 or name0
    if not q:
        return out
    try:
        rows, _ = data_store.read_market_rows(root)
        hits = data_store.search_rows(rows, q, limit=5)
        if hits:
            best = hits[0]
            if not code0 and best.get("code"):
                out["code"] = best.get("code")
            if not name0 and best.get("name"):
                out["name"] = best.get("name")
            if not out.get("theme") and not out.get("group") and (best.get("theme_cn") or best.get("theme")):
                out["theme"] = best.get("theme_cn") or best.get("theme")
    except Exception:
        pass
    return out


def _parse_num_after(patterns: List[str], text: str) -> float:
    for pat in patterns:
        m = re.search(pat, text, flags=re.I)
        if m:
            return _money(m.group(1))
    return 0.0


def parse_quick_line(line: str, collection: str = "trades") -> Dict[str, Any]:
    """Parse one natural-language line into a record.

    Examples:
    买 300308 中际旭创 100股 120.5 龙头回封 计划内
    持仓 昊华能源 200股 成本8.61 煤炭右侧
    计划 中际旭创 右侧确认 突破新高 回踩不破失效
    """
    text = str(line or "").strip()
    text = re.sub(r"[，,；;]+", " ", text)
    code = ""
    m = re.search(r"\b(\d{6})\b", text)
    if m:
        code = m.group(1)
    action = "观察"
    if re.search(r"\b(B|BUY)\b|买入|买 |加仓|低吸|打板|半路|试错", text, flags=re.I):
        action = "买入" if "加仓" not in text else "加仓"
    if re.search(r"\b(S|SELL)\b|卖出|卖 |减仓|清仓|止盈|止损", text, flags=re.I):
        action = "清仓" if "清仓" in text else ("减仓" if "减仓" in text else "卖出")
    if "撤单" in text:
        action = "撤单"
    if "观察未买" in text or "没买" in text:
        action = "观察未买"
    shares = _parse_num_after([r"(\d+(?:\.\d+)?)\s*(?:股|手|shares|qty)", r"数量\s*[:：]?\s*(\d+(?:\.\d+)?)"], text)
    if "手" in text and shares and "股" not in text:
        shares *= 100
    price = _parse_num_after([r"(?:成交价|价格|价|成本|cost)\s*[:：]?\s*(\d+(?:\.\d+)?)", r"\b(\d+\.\d{1,3})\b"], text)
    cost = _parse_num_after([r"(?:成本|cost)\s*[:：]?\s*(\d+(?:\.\d+)?)", r"\b(\d+\.\d{1,3})\b"], text)
    # Remove common trading words to infer a stock name when no code is present.
    tmp = re.sub(r"\b\d{6}\b", " ", text)
    tmp = re.sub(r"\d+(?:\.\d+)?\s*(?:股|手|shares|qty)?", " ", tmp, flags=re.I)
    for w in ["买入","买","卖出","卖","加仓","减仓","清仓","撤单","观察未买","持仓","计划","自选","成本","成交价","价格","计划内","计划外","右侧确认","观察","试错"]:
        tmp = tmp.replace(w, " ")
    tokens = [x for x in re.split(r"\s+", tmp.strip()) if x]
    name = tokens[0] if tokens else ""
    tag_words = []
    for w in ["龙头", "右侧", "主桶", "中军", "补涨", "计划内", "计划外", "打板", "低吸", "半路", "风控", "止损", "止盈"]:
        if w in text:
            tag_words.append(w)
    tag = "/".join(tag_words) if tag_words else "quick"
    now = datetime.now().strftime("%H:%M")
    if collection == "positions":
        return {"code": code, "name": name, "shares": shares, "cost": cost or price, "note": text}
    if collection == "plans":
        direction = "右侧确认" if "右侧" in text else ("试错" if "试错" in text else "观察")
        invalid = ""
        if "失效" in text:
            invalid = text.split("失效", 1)[-1].strip()[:180]
        return {"code": code, "name": name, "direction": direction, "condition": text, "invalid": invalid, "note": tag}
    if collection == "watchlist":
        return {"code": code, "name": name, "group": tag, "plan": "观察验证：" + text[:180], "note": text}
    return {"time": now, "code": code, "name": name, "action": action, "shares": shares, "price": price, "reason": text, "result": "", "tag": tag}


def quick_add(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    collection = str(payload.get("collection") or "trades").strip()
    if collection == "today_trades":
        collection = "trades"
    if collection not in COLL_META:
        return {"ok": False, "version": VERSION, "error": "invalid_collection", "message_cn": "未知快捷录入类型。"}
    trade_date = _clean_text(payload.get("trade_date"), 20) or today_str()
    text = str(payload.get("text") or "").strip()
    if not text:
        return {"ok": False, "version": VERSION, "error": "empty_text", "message_cn": "请先粘贴一行或多行记录。"}
    lines = [x.strip() for x in re.split(r"[\n]+", text) if x.strip()]
    obj, items = _read_collection(root, collection, trade_date)
    created = []
    for line in lines[:80]:
        raw = parse_quick_line(line, collection)
        raw = _resolve_stock(root, raw)
        item = _normalize_item(collection, raw)
        items.append(item)
        created.append(item)
    path = _write_collection(root, collection, obj, items, trade_date)
    return {"ok": True, "version": VERSION, "collection": collection, "created_count": len(created), "count": len(items), "path": str(path), "records": created, "message_cn": f"已快捷录入{len(created)}条{COLL_META[collection]['label']}记录。", "suite": suite(root, trade_date)}

def save_record(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    collection = str(payload.get("collection") or "").strip()
    if collection == "today_trades":
        collection = "trades"
    if collection not in COLL_META:
        return {"ok": False, "version": VERSION, "error": "invalid_collection", "message_cn": "未知记录类型。"}
    trade_date = _clean_text(payload.get("trade_date"), 20) or today_str()
    raw = payload.get("item") if isinstance(payload.get("item"), dict) else {}
    raw = _resolve_stock(root, raw)
    obj, items = _read_collection(root, collection, trade_date)
    index_raw = payload.get("index", -1)
    try:
        index = int(index_raw)
    except Exception:
        index = -1
    if index >= 0 and index < len(items):
        item = _normalize_item(collection, raw, old=items[index])
        items[index] = item
        action = "updated"
    else:
        item = _normalize_item(collection, raw)
        items.append(item)
        action = "created"
    path = _write_collection(root, collection, obj, items, trade_date)
    return {"ok": True, "version": VERSION, "action": action, "collection": collection, "count": len(items), "path": str(path), "message_cn": f"已保存{COLL_META[collection]['label']}记录。", "suite": suite(root, trade_date)}


def delete_record(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    collection = str(payload.get("collection") or "").strip()
    if collection == "today_trades":
        collection = "trades"
    if collection not in COLL_META:
        return {"ok": False, "version": VERSION, "error": "invalid_collection", "message_cn": "未知记录类型。"}
    trade_date = _clean_text(payload.get("trade_date"), 20) or today_str()
    obj, items = _read_collection(root, collection, trade_date)
    try:
        index = int(payload.get("index"))
    except Exception:
        index = -1
    if index < 0 or index >= len(items):
        return {"ok": False, "version": VERSION, "error": "invalid_index", "message_cn": "删除失败：序号不存在。"}
    removed = items.pop(index)
    path = _write_collection(root, collection, obj, items, trade_date)
    return {"ok": True, "version": VERSION, "collection": collection, "removed": removed, "count": len(items), "path": str(path), "message_cn": f"已删除{COLL_META[collection]['label']}记录。", "suite": suite(root, trade_date)}
