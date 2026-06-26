# -*- coding: utf-8 -*-
"""V20 public crawler suite.

No Level-2, no broker, no account, no order.  All crawlers are best-effort and
write local files; failures degrade only the corresponding professional factor.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .data_store import money, num, read_market_rows, write_json

VERSION = "V20.2.12"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 StockMonitor/20.0 PublicCrawler",
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Connection": "close",
}

_LOCK = threading.Lock()
_STATUS: Dict[str, Any] = {
    "ok": True,
    "version": VERSION,
    "running": False,
    "last_started_at": "",
    "last_finished_at": "",
    "last_targets": [],
    "results": [],
    "message_cn": "尚未运行公开数据采集。",
}


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def ensure_dirs(root: Path) -> None:
    (root / "data_sources").mkdir(parents=True, exist_ok=True)
    (root / "data" / "concept_flow" / today()).mkdir(parents=True, exist_ok=True)
    (root / "runtime_logs").mkdir(parents=True, exist_ok=True)


def read_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists() and path.is_file():
            return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        return default
    return default


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("\n".join(json.dumps(r, ensure_ascii=False, default=str) for r in rows) + ("\n" if rows else ""), encoding="utf-8")
    tmp.replace(path)


def read_jsonl(path: Path, limit: int = 300) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        if not path.exists() or not path.is_file():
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
        pass
    return out


def http_bytes(url: str, *, method: str = "GET", data: Dict[str, Any] | None = None, timeout: float = 7.0, headers: Dict[str, str] | None = None) -> Tuple[bytes, str]:
    h = dict(_HEADERS)
    if headers:
        h.update(headers)
    body = None
    req_url = url
    if method.upper() == "POST":
        body = urllib.parse.urlencode(data or {}).encode("utf-8")
        h.setdefault("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
    elif data:
        qs = urllib.parse.urlencode(data)
        req_url = url + ("&" if "?" in url else "?") + qs
    req = urllib.request.Request(req_url, data=body, headers=h, method=method.upper())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        ctype = r.headers.get("Content-Type", "")
    return raw, ctype


def decode(raw: bytes, ctype: str = "") -> str:
    for enc in ("utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("utf-8", errors="replace")


def json_get(url: str, *, data: Dict[str, Any] | None = None, timeout: float = 7.0, headers: Dict[str, str] | None = None) -> Any:
    raw, ctype = http_bytes(url, data=data, timeout=timeout, headers=headers)
    txt = decode(raw, ctype).strip()
    if txt and not txt.startswith("{") and "{" in txt:
        txt = txt[txt.find("{"): txt.rfind("}") + 1]
    return json.loads(txt)


def items(obj: Any) -> List[Dict[str, Any]]:
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in ("items", "rows", "data", "list", "diff"):
            v = obj.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def em_clist(fs: str, fields: str, fid: str = "f62", pz: int = 100, timeout: float = 7.0) -> List[Dict[str, Any]]:
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    params = {
        "pn": 1,
        "pz": pz,
        "po": 1,
        "np": 1,
        "fltt": 2,
        "invt": 2,
        "fid": fid,
        "fs": fs,
        "fields": fields,
        "ut": "bd1d9ddb04089700cf9c27f6f7426281",
    }
    obj = json_get(url, data=params, timeout=timeout, headers={"Referer": "https://quote.eastmoney.com/"})
    data = obj.get("data") if isinstance(obj, dict) else {}
    diff = data.get("diff") if isinstance(data, dict) else []
    return [x for x in (diff or []) if isinstance(x, dict)]


def datacenter(report_name: str, columns: str, *, page_size: int = 80, timeout: float = 7.0, filter_: str = "") -> List[Dict[str, Any]]:
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    params = {
        "reportName": report_name,
        "columns": columns,
        "pageNumber": 1,
        "pageSize": page_size,
        "sortColumns": "TRADE_DATE,SECURITY_CODE",
        "sortTypes": "-1,1",
        "source": "WEB",
        "client": "WEB",
    }
    if filter_:
        params["filter"] = filter_
    obj = json_get(url, data=params, timeout=timeout, headers={"Referer": "https://data.eastmoney.com/"})
    result = obj.get("result") if isinstance(obj, dict) else {}
    data = result.get("data") if isinstance(result, dict) else []
    return [x for x in (data or []) if isinstance(x, dict)]


def crawl_finflow(root: Path, timeout: float = 7.0) -> Dict[str, Any]:
    fields = "f12,f14,f2,f3,f6,f20,f62,f66,f69,f72,f75,f78,f81,f84,f87,f124,f184"
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    for fs, typ in (("m:90+t:3", "概念"), ("m:90+t:2", "行业")):
        try:
            for r in em_clist(fs, fields, fid="f62", pz=80, timeout=timeout):
                rows.append({
                    "concept_code": str(r.get("f12") or ""),
                    "concept": str(r.get("f14") or "-"),
                    "type": typ,
                    "net_inflow": num(r.get("f62")),
                    "net_inflow_text": money(num(r.get("f62"))),
                    "change_pct": num(r.get("f3")),
                    "main_net_ratio": num(r.get("f184")),
                    "amount": num(r.get("f6")),
                    "source": "eastmoney_public_board_flow",
                    "updated_at": now(),
                })
        except Exception as exc:
            errors.append(f"{typ}:{type(exc).__name__}:{exc}")
    inflow = sorted([r for r in rows if num(r.get("net_inflow")) > 0], key=lambda x: num(x.get("net_inflow")), reverse=True)[:20]
    outflow = sorted([r for r in rows if num(r.get("net_inflow")) < 0], key=lambda x: num(x.get("net_inflow")))[:20]
    payload = {"ok": bool(rows), "version": VERSION, "date": today(), "time": datetime.now().strftime("%H:%M:%S"), "source": "eastmoney_public_board_flow", "source_type": "public_auto_crawl_no_level2", "top_inflow": inflow, "top_outflow": outflow, "rows": rows[:200], "errors": errors, "safety_cn": "公开资金流；非Level-2；非买卖指令。"}
    out_dir = root / "data" / "concept_flow" / today()
    write_json(out_dir / "latest.json", payload)
    write_json(out_dir / "latest.public_auto.json", payload)
    hhmm = datetime.now().strftime("%H%M")
    write_json(out_dir / f"{hhmm}.public.json", payload)
    if datetime.now().hour >= 15:
        final_path = out_dir / "1500.final.json"
        if not final_path.exists():
            final_payload = dict(payload)
            final_payload["time"] = "15:00"
            final_payload["hhmm"] = "1500"
            final_payload["final_locked"] = True
            write_json(final_path, final_payload)
    return {"target": "finflow", "ok": bool(rows), "count": len(rows), "path": str(out_dir / "latest.json"), "slice_path": str(out_dir / f"{hhmm}.public.json"), "errors": errors[:5]}


def crawl_external_linkage(root: Path, timeout: float = 6.0) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    try:
        raw, ctype = http_bytes("http://qt.gtimg.cn/q=sh000001,sz399001,sz399006", timeout=timeout, headers={"Referer": "https://gu.qq.com/"})
        txt = decode(raw, ctype)
        for sym, body in re.findall(r'v_([^=]+)="([^"]*)"', txt):
            parts = body.split("~")
            if len(parts) >= 33:
                rows.append({"name": parts[1], "symbol": sym, "value": parts[3], "change_pct": parts[32] if len(parts) > 32 else "", "status": "public_index_quote", "updated_at": now(), "source": "tencent_public_quote"})
    except Exception as exc:
        errors.append(f"tencent:{type(exc).__name__}:{exc}")
    try:
        symbols = "hf_CHA50CFD,hf_HSI,fx_susdcnh,gb_$dji,gb_ixic,gb_inx"
        raw, ctype = http_bytes("https://hq.sinajs.cn/list=" + symbols, timeout=timeout, headers={"Referer": "https://finance.sina.com.cn/"})
        txt = decode(raw, ctype)
        names = {"hf_CHA50CFD": "富时A50连续", "hf_HSI": "恒生指数期货", "fx_susdcnh": "美元离岸人民币", "gb_$dji": "道琼斯", "gb_ixic": "纳斯达克", "gb_inx": "标普500"}
        for m in re.finditer(r'var hq_str_([^=]+)="([^"]*)";', txt):
            sym, body = m.group(1), m.group(2)
            parts = body.split(",")
            if body:
                rows.append({"name": names.get(sym, sym), "symbol": sym, "value": parts[0] if parts else "", "change_pct": parts[8] if len(parts) > 8 else "", "status": "public_external_quote", "updated_at": now(), "source": "sina_public_quote"})
    except Exception as exc:
        errors.append(f"sina:{type(exc).__name__}:{exc}")
    path = root / "data_sources" / "external_linkage.auto.json"
    payload = {"ok": bool(rows), "version": VERSION, "updated_at": now(), "items": rows, "errors": errors, "source_type": "public_auto_crawl_no_level2"}
    write_json(path, payload)
    return {"target": "external_linkage", "ok": bool(rows), "count": len(rows), "path": str(path), "errors": errors[:5]}


def crawl_etf_margin(root: Path, timeout: float = 7.0) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    try:
        fields = "f12,f14,f2,f3,f6,f20,f21,f124"
        for r in em_clist("b:MK0021,b:MK0022,b:MK0023,b:MK0024", fields, fid="f6", pz=80, timeout=timeout):
            rows.append({"name": r.get("f14"), "code": r.get("f12"), "value": r.get("f2"), "change": r.get("f3"), "amount": r.get("f6"), "updated_at": now(), "source": "eastmoney_public_etf_quote", "note": "ETF公开行情代理"})
    except Exception as exc:
        errors.append(f"etf_quote:{type(exc).__name__}:{exc}")
    try:
        cols = "SECURITY_CODE,SECURITY_NAME_ABBR,TRADE_DATE,RZYE,RQYE,RZRQYE,RZMRE,RZCHE"
        for r in datacenter("RPTA_WEB_RZRQ_GGMX", cols, page_size=50, timeout=timeout):
            rows.append({"name": r.get("SECURITY_NAME_ABBR"), "code": r.get("SECURITY_CODE"), "value": r.get("RZRQYE"), "change": r.get("RZMRE"), "updated_at": r.get("TRADE_DATE") or now(), "source": "eastmoney_public_margin", "note": "两融公开明细"})
    except Exception as exc:
        errors.append(f"margin:{type(exc).__name__}:{exc}")
    path = root / "data_sources" / "etf_margin.auto.json"
    payload = {"ok": bool(rows), "version": VERSION, "updated_at": now(), "items": rows[:200], "errors": errors, "source_type": "public_auto_crawl_no_level2"}
    write_json(path, payload)
    return {"target": "etf_margin", "ok": bool(rows), "count": len(rows), "path": str(path), "errors": errors[:5]}


def crawl_dragon_tiger(root: Path, timeout: float = 7.0) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    try:
        cols = "SECURITY_CODE,SECUCODE,SECURITY_NAME_ABBR,TRADE_DATE,EXPLAIN,NET_BUY_AMT,BUY_AMT,SELL_AMT,CLOSE_PRICE,CHANGE_RATE"
        for r in datacenter("RPT_DAILYBILLBOARD_DETAILS", cols, page_size=100, timeout=timeout):
            rows.append({"date": r.get("TRADE_DATE"), "code": r.get("SECURITY_CODE"), "name": r.get("SECURITY_NAME_ABBR"), "reason": r.get("EXPLAIN"), "net_buy": r.get("NET_BUY_AMT"), "buyer": r.get("BUY_AMT"), "seller": r.get("SELL_AMT"), "change_pct": r.get("CHANGE_RATE"), "source": "eastmoney_public_dragon_tiger", "updated_at": now()})
    except Exception as exc:
        errors.append(f"dragon_tiger:{type(exc).__name__}:{exc}")
    path = root / "data_sources" / "dragon_tiger.auto.json"
    payload = {"ok": bool(rows), "version": VERSION, "updated_at": now(), "items": rows[:200], "errors": errors, "source_type": "public_auto_crawl_no_level2"}
    write_json(path, payload)
    return {"target": "dragon_tiger", "ok": bool(rows), "count": len(rows), "path": str(path), "errors": errors[:5]}


def crawl_risk_events(root: Path, timeout: float = 8.0) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    keywords = ["减持", "解禁", "监管", "问询", "立案", "处罚", "退市", "风险", "亏损", "业绩预告", "澄清", "异动"]
    try:
        url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
        data = {"pageNum": 1, "pageSize": 50, "column": "szse", "tabName": "fulltext", "plate": "", "stock": "", "searchkey": "", "secid": "", "category": "", "trade": "", "seDate": "", "sortName": "", "sortType": "", "isHLtitle": "true"}
        raw, _ = http_bytes(url, method="POST", data=data, timeout=timeout, headers={"Referer": "http://www.cninfo.com.cn/new/commonUrl/pageOfSearch?url=disclosure/list/search"})
        obj = json.loads(decode(raw))
        anns = obj.get("announcements") if isinstance(obj, dict) else []
        for a in anns or []:
            if not isinstance(a, dict):
                continue
            title = re.sub(r"<[^>]+>", "", str(a.get("announcementTitle") or ""))
            if not any(k in title for k in keywords):
                continue
            ms = a.get("announcementTime")
            try:
                date = datetime.fromtimestamp(float(ms) / 1000.0).strftime("%Y-%m-%d")
            except Exception:
                date = str(ms or "")
            event = next((k for k in keywords if k in title), "公告")
            rows.append({"date": date, "code": a.get("secCode"), "name": a.get("secName"), "event_type": event, "summary": title, "url": "http://static.cninfo.com.cn/" + str(a.get("adjunctUrl") or ""), "source": "cninfo_public_announcement", "updated_at": now()})
    except Exception as exc:
        errors.append(f"cninfo:{type(exc).__name__}:{exc}")
    path = root / "data_sources" / "risk_events.auto.jsonl"
    write_jsonl(path, rows[:100])
    return {"target": "risk_events", "ok": bool(rows), "count": len(rows), "path": str(path), "errors": errors[:5]}


def crawl_futures_materials(root: Path, timeout: float = 6.0) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    try:
        symbols = "nf_RB0,nf_HC0,nf_CU0,nf_AL0,nf_ZN0,nf_AU0,nf_AG0,nf_I0,nf_MA0,nf_SC0,nf_SA0,nf_LH0"
        raw, ctype = http_bytes("https://hq.sinajs.cn/list=" + symbols, timeout=timeout, headers={"Referer": "https://finance.sina.com.cn/futures/"})
        txt = decode(raw, ctype)
        name_map = {"nf_RB0": "螺纹钢", "nf_HC0": "热卷", "nf_CU0": "沪铜", "nf_AL0": "沪铝", "nf_ZN0": "沪锌", "nf_AU0": "沪金", "nf_AG0": "沪银", "nf_I0": "铁矿石", "nf_MA0": "甲醇", "nf_SC0": "原油", "nf_SA0": "纯碱", "nf_LH0": "生猪"}
        ind = {"nf_RB0": "钢铁/基建/地产链", "nf_HC0": "钢铁/基建/地产链", "nf_I0": "钢铁/基建/地产链", "nf_CU0": "有色金属/制造", "nf_AL0": "有色金属/制造", "nf_ZN0": "有色金属/制造", "nf_AU0": "贵金属/避险", "nf_AG0": "贵金属/避险", "nf_SC0": "能源化工", "nf_MA0": "能源化工", "nf_SA0": "能源化工"}
        for m in re.finditer(r'var hq_str_([^=]+)="([^"]*)";', txt):
            sym, body = m.group(1), m.group(2)
            parts = body.split(",")
            if len(parts) < 8:
                continue
            rows.append({"name": name_map.get(sym, sym), "symbol": sym, "price": parts[8] if len(parts) > 8 else parts[0], "change_pct": "", "industry_map": ind.get(sym, "产业链观察"), "updated_at": now(), "source": "sina_public_futures"})
    except Exception as exc:
        errors.append(f"futures:{type(exc).__name__}:{exc}")
    path = root / "data_sources" / "futures_materials.auto.json"
    payload = {"ok": bool(rows), "version": VERSION, "updated_at": now(), "items": rows, "errors": errors, "source_type": "public_auto_crawl_no_level2"}
    write_json(path, payload)
    return {"target": "futures_materials", "ok": bool(rows), "count": len(rows), "path": str(path), "errors": errors[:5]}


def crawl_microstructure_proxy(root: Path, timeout: float = 1.0) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    try:
        market, meta = read_market_rows(root)
        ranked = sorted(market, key=lambda r: (num(r.get("change_pct")), num(r.get("amount"))), reverse=True)[:120]
        for r in ranked:
            rows.append({"code": r.get("code"), "name": r.get("name"), "metric": "non_level2_snapshot_proxy", "value": r.get("change_pct"), "change_pct": r.get("change_pct"), "amount_proxy": r.get("amount"), "theme": r.get("theme_cn"), "updated_at": now(), "source": "local_fullmarket_snapshot_proxy", "note": "非Level2；仅由全市场快照派生"})
    except Exception as exc:
        errors.append(f"micro_proxy:{type(exc).__name__}:{exc}")
    path = root / "data_sources" / "microstructure.auto.json"
    payload = {"ok": bool(rows), "version": VERSION, "updated_at": now(), "items": rows, "errors": errors, "source_type": "local_snapshot_proxy_no_level2"}
    write_json(path, payload)
    return {"target": "microstructure", "ok": bool(rows), "count": len(rows), "path": str(path), "errors": errors[:5]}


CRAWLERS = {
    "finflow": crawl_finflow,
    "external_linkage": crawl_external_linkage,
    "etf_margin": crawl_etf_margin,
    "dragon_tiger": crawl_dragon_tiger,
    "risk_events": crawl_risk_events,
    "futures_materials": crawl_futures_materials,
    "microstructure": crawl_microstructure_proxy,
}


def target_names(targets: str | List[str] | None) -> List[str]:
    if targets in (None, "", "all"):
        return list(CRAWLERS.keys())
    if isinstance(targets, str):
        parts = [x.strip() for x in targets.split(",") if x.strip()]
    else:
        parts = [str(x).strip() for x in targets if str(x).strip()]
    return [x for x in parts if x in CRAWLERS]


def run_crawlers(root: Path, targets: str | List[str] | None = "all", timeout: float = 7.0) -> Dict[str, Any]:
    ensure_dirs(root)
    names = target_names(targets)
    started = now()
    results: List[Dict[str, Any]] = []
    for name in names:
        t0 = time.time()
        try:
            res = CRAWLERS[name](root, timeout=timeout)
            res.setdefault("target", name)
            res["elapsed_ms"] = int((time.time() - t0) * 1000)
            results.append(res)
        except Exception as exc:
            results.append({"target": name, "ok": False, "count": 0, "error": f"{type(exc).__name__}: {exc}", "elapsed_ms": int((time.time() - t0) * 1000)})
    payload = {"ok": True, "version": VERSION, "running": False, "started_at": started, "finished_at": now(), "targets": names, "results": results, "success_count": sum(1 for r in results if r.get("ok")), "safety_cn": "公开数据自动采集；不含Level-2；不连接券商；失败不阻塞系统。"}
    write_json(root / "data_sources" / "crawler_status_v20.json", payload)
    with _LOCK:
        _STATUS.update({"ok": True, "version": VERSION, "running": False, "last_started_at": started, "last_finished_at": payload["finished_at"], "last_targets": names, "results": results, "message_cn": f"采集完成：{payload['success_count']}/{len(names)} 个源成功。"})
    return payload


def start_background_crawl(root: Path, targets: str | List[str] | None = "all", timeout: float = 7.0) -> Dict[str, Any]:
    names = target_names(targets)
    with _LOCK:
        if _STATUS.get("running"):
            return dict(_STATUS)
        _STATUS.update({"ok": True, "version": VERSION, "running": True, "last_started_at": now(), "last_finished_at": "", "last_targets": names, "results": [], "message_cn": "后台公开数据采集中。"})
    def worker() -> None:
        try:
            run_crawlers(root, names, timeout=timeout)
        except Exception as exc:
            with _LOCK:
                _STATUS.update({"running": False, "last_finished_at": now(), "message_cn": f"采集异常：{type(exc).__name__}: {exc}", "results": []})
    threading.Thread(target=worker, name="stockmonitor-v20-crawler", daemon=True).start()
    return get_status(root)


def get_status(root: Path | None = None) -> Dict[str, Any]:
    with _LOCK:
        cur = dict(_STATUS)
    if root is not None:
        disk = read_json(root / "data_sources" / "crawler_status_v20.json", {}) or read_json(root / "data_sources" / "crawler_status_v19171.json", {}) or {}
        if disk and not cur.get("running"):
            cur["disk_status"] = disk
            cur["last_disk_finished_at"] = disk.get("finished_at", "")
            cur["last_disk_success_count"] = disk.get("success_count", 0)
    return cur


def file_counts(root: Path) -> Dict[str, Any]:
    ds = root / "data_sources"
    cf = root / "data" / "concept_flow"
    mapping = {
        "dragon_tiger.auto.json": "dragon_tiger",
        "etf_margin.auto.json": "etf_margin",
        "external_linkage.auto.json": "external_linkage",
        "futures_materials.auto.json": "futures_materials",
        "microstructure.auto.json": "microstructure",
        "risk_events.auto.jsonl": "risk_events",
        "crawler_status_v20.json": "crawler_status",
    }
    files = []
    counts: Dict[str, int] = {}
    for fname, key in mapping.items():
        p = ds / fname
        if fname.endswith(".jsonl"):
            cnt = len(read_jsonl(p))
        else:
            cnt = len(items(read_json(p, {}) or {}))
        counts[key] = cnt
        files.append({"file": str(p), "key": key, "exists": p.exists(), "count": cnt, "mtime": int(p.stat().st_mtime) if p.exists() else 0})
    latest = []
    if cf.exists():
        latest = sorted(cf.glob("*/latest.json"), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)[:5]
    cf_count = 0
    if latest:
        obj = read_json(latest[0], {}) or {}
        cf_count = len(obj.get("top_inflow") or []) + len(obj.get("top_outflow") or [])
    counts["finflow"] = cf_count
    files.append({"file": str(latest[0]) if latest else str(cf), "key": "finflow", "exists": bool(latest), "count": cf_count, "mtime": int(latest[0].stat().st_mtime) if latest else 0})
    return {"version": VERSION, "generated_at": now(), "files": files, "counts": counts}


def crawler_suite(root: Path) -> Dict[str, Any]:
    registry = [
        {"key": "finflow", "name": "FinFlow/概念行业资金流", "auto": True, "level2": False, "output": "data/concept_flow/YYYY-MM-DD/latest.json", "note": "公开概念/行业资金流；失败时保留快照代理。"},
        {"key": "risk_events", "name": "公告/减持/解禁/监管风险", "auto": True, "level2": False, "output": "data_sources/risk_events.auto.jsonl", "note": "巨潮公开公告标题风险词提取。"},
        {"key": "dragon_tiger", "name": "龙虎榜/席位", "auto": True, "level2": False, "output": "data_sources/dragon_tiger.auto.json", "note": "公开龙虎榜明细。"},
        {"key": "etf_margin", "name": "ETF/两融/宽基资金", "auto": True, "level2": False, "output": "data_sources/etf_margin.auto.json", "note": "公开ETF行情与两融明细。"},
        {"key": "external_linkage", "name": "A50/港股/汇率/外盘", "auto": True, "level2": False, "output": "data_sources/external_linkage.auto.json", "note": "腾讯/新浪公开指数与外部联动。"},
        {"key": "futures_materials", "name": "期货/材料/产业链价格", "auto": True, "level2": False, "output": "data_sources/futures_materials.auto.json", "note": "公开期货报价。"},
        {"key": "microstructure", "name": "非Level2微结构代理", "auto": True, "level2": False, "output": "data_sources/microstructure.auto.json", "note": "从沪深A快照派生，不是真盘口。"},
    ]
    return {"ok": True, "version": VERSION, "registry": registry, "status": get_status(root), "file_counts": file_counts(root), "no_level2": True, "no_broker": True, "auto_crawl_supported": True, "safety_cn": "自动采集只使用公开数据；不需要Level-2；不连接券商；不读取账户；不自动下单。"}
