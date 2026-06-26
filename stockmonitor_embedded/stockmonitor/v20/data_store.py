# -*- coding: utf-8 -*-
"""V20 market data store and public A-share refresh engine.

Design goals:
- first screen reads only fixed cache paths, never recursively scans old releases;
- package contains no fake market cache;
- refresh uses public non-Level-2 quote endpoints;
- refresh failure never overwrites last-good cache as success.
"""
from __future__ import annotations

import json
import math
import os
import ssl
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

VERSION = "V20.2.12"
MIN_GOOD_ROWS = 3500
IDEAL_ROWS = 4500

_REFRESH_LOCK = threading.Lock()
_REFRESH_STATUS: Dict[str, Any] = {
    "ok": True,
    "version": VERSION,
    "running": False,
    "last_started_at": "",
    "last_finished_at": "",
    "last_result": {},
    "message_cn": "尚未启动刷新。",
}

# In-process fixed-path cache.  It removes repeated JSON disk reads from
# workbench-lite/search while still invalidating automatically when cache files change.
_MARKET_ROWS_CACHE: Dict[str, Any] = {"key": None, "rows": [], "meta": {}}
_SEARCH_INDEX_CACHE: Dict[str, Any] = {"key": None, "index": []}

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": "Mozilla/5.0 StockMonitor/20.2.1 ProfessionalCore",
    "Referer": "https://quote.eastmoney.com/",
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Connection": "close",
}

EAST_HOSTS = [
    "https://push2delay.eastmoney.com",
    "https://push2.eastmoney.com",
    "https://82.push2.eastmoney.com",
    "http://push2.eastmoney.com",
]
SEGMENTS = [
    ("sz_main_gem", "深市主板/创业板", "m:0+t:6,m:0+t:80"),
    ("sh_main_kcb", "沪市主板/科创板", "m:1+t:2,m:1+t:23"),
]
FIELDS = "f12,f14,f2,f3,f4,f5,f6,f8,f9,f15,f16,f17,f18,f20,f21,f62,f100"
UT = "bd1d9ddb04089700cf9c27f6f7426281"


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def num(v: Any, default: float = 0.0) -> float:
    try:
        if v in (None, "", "-", "--", "None", "nan", "null"):
            return default
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return default


def money(v: Any) -> str:
    x = num(v)
    if abs(x) >= 100000000:
        return f"{x / 100000000:.2f}亿"
    if abs(x) >= 10000:
        return f"{x / 10000:.2f}万"
    return f"{x:.0f}"


def pct(v: Any) -> str:
    return f"{num(v):.2f}%"


def read_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists() and path.is_file():
            return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        return default
    return default


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    tmp.replace(path)


def append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def clean_code(code: Any) -> str:
    s = "".join(ch for ch in str(code or "") if ch.isdigit())
    if not s:
        return ""
    return s[:6].zfill(6) if len(s) < 6 else s[:6]


def board_of(code: str) -> str:
    c = clean_code(code)
    if c.startswith(("688", "689")):
        return "科创板"
    if c.startswith(("300", "301")):
        return "创业板"
    if c.startswith("6"):
        return "沪市主板"
    if c.startswith(("0", "3")):
        return "深市主板"
    if c.startswith(("4", "8", "9")):
        return "北交所"
    return "未知"


def market_of(code: str) -> str:
    c = clean_code(code)
    if c.startswith("6"):
        return "SH"
    if c.startswith(("0", "3")):
        return "SZ"
    return "BJ" if c.startswith(("4", "8", "9")) else ""


def is_st_name(name: Any) -> bool:
    n = str(name or "").strip().upper()
    return "ST" in n or "退" in n or "退市" in n or "S*ST" in n or "SST" in n


def valid_main_a(row: Dict[str, Any]) -> bool:
    c = clean_code(row.get("code") or row.get("代码") or row.get("f12"))
    name = row.get("name") or row.get("名称") or row.get("f14")
    if len(c) != 6 or not c.startswith(("0", "3", "6")):
        return False
    if c.startswith(("4", "8", "9")) or board_of(c) == "北交所":
        return False
    if is_st_name(name):
        return False
    return True


def normalize_row(row: Dict[str, Any]) -> Dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    code = clean_code(row.get("code") or row.get("代码") or row.get("f12") or row.get("symbol"))
    if len(code) != 6 or not code.startswith(("0", "3", "6")):
        return None
    name = str(row.get("name") or row.get("名称") or row.get("f14") or code)
    if is_st_name(name):
        return None
    price = num(row.get("price") if "price" in row else row.get("现价") if "现价" in row else row.get("f2"))
    change_pct = num(row.get("change_pct") if "change_pct" in row else row.get("涨跌幅") if "涨跌幅" in row else row.get("f3"))
    amount = num(row.get("amount") if "amount" in row else row.get("成交额") if "成交额" in row else row.get("f6"))
    turnover = num(row.get("turnover_rate") if "turnover_rate" in row else row.get("换手率") if "换手率" in row else row.get("f8"))
    theme = str(row.get("theme_cn") or row.get("theme") or row.get("题材") or row.get("industry") or row.get("f100") or board_of(code) or "-")
    open_px = num(row.get("open") if "open" in row else row.get("开盘") if "开盘" in row else row.get("f17"))
    high = num(row.get("high") if "high" in row else row.get("最高") if "最高" in row else row.get("f15"))
    low = num(row.get("low") if "low" in row else row.get("最低") if "最低" in row else row.get("f16"))
    pre_close = num(row.get("pre_close") if "pre_close" in row else row.get("昨收") if "昨收" in row else row.get("f18"))
    net_buy = num(row.get("net_buy") if "net_buy" in row else row.get("主力净流入") if "主力净流入" in row else row.get("f62"))
    rr = {
        "code": code,
        "name": name,
        "market": row.get("market") or market_of(code),
        "board": row.get("board") or board_of(code),
        "theme": theme,
        "theme_cn": theme,
        "price": price,
        "change_pct": change_pct,
        "change_pct_text": pct(change_pct),
        "amount": amount,
        "amount_text": money(amount),
        "turnover_rate": turnover,
        "open": open_px,
        "high": high,
        "low": low,
        "pre_close": pre_close,
        "net_buy": net_buy,
        "source": row.get("source") or row.get("quote_source") or "cache",
        "updated_at": row.get("updated_at") or row.get("snapshot_at") or now_iso(),
    }
    score = 35 + min(25, amount / 1e9) + max(0, min(30, (change_pct + 3) * 3.2)) + min(10, turnover / 2)
    if high and price >= high * 0.985 and change_pct > 0:
        score += 6
    rr["right_side_score"] = round(max(0, min(100, score)), 2)
    rr["rank_score"] = rr["right_side_score"]
    rr["risk_flag"] = "过热不追" if change_pct >= 9.5 else ("弱势/回避" if change_pct <= -7 else "观察")
    rr["strategy_level"] = strategy_level(rr)
    return rr


def strategy_level(r: Dict[str, Any]) -> str:
    p = num(r.get("change_pct"))
    amount = num(r.get("amount"))
    score = num(r.get("right_side_score"))
    if p >= 9.5:
        return "过热观察"
    if p <= -7:
        return "风险过滤"
    if score >= 84 and 1.2 <= p <= 8.8 and amount >= 5e8:
        return "S1右侧主攻"
    if score >= 76 and 0.5 <= p <= 7.5 and amount >= 3e8:
        return "S2突破确认"
    if score >= 66 and -2.5 <= p <= 3.8 and amount >= 1.5e8:
        return "S3回踩观察"
    return "观察"


def extract_rows(obj: Any) -> List[Dict[str, Any]]:
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in ("rows", "data", "items", "full_market", "market", "list", "diff"):
            v = obj.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
        data = obj.get("data")
        if isinstance(data, dict):
            for k in ("diff", "rows", "items", "list"):
                v = data.get(k)
                if isinstance(v, list):
                    return [x for x in v if isinstance(x, dict)]
    return []


def known_market_cache_paths(root: Path) -> List[Path]:
    rt = Path(root)
    paths: List[Path] = []
    def add(p: Any) -> None:
        try:
            paths.append(Path(str(p)).expanduser())
        except Exception:
            pass
    for status_path in [
        rt / "stockmonitor_runtime" / "v20" / "refresh_status.json",
        rt / "stockmonitor_runtime" / "v17_refresh" / "fullmarket_refresh_latest.json",
        rt / "stockmonitor_runtime" / "refresh_orchestrator_v19140" / "status.json",
    ]:
        st = read_json(status_path, {}) or {}
        if isinstance(st, dict):
            for key in ("last_good_written", "runtime_pool_written", "cache_path", "path", "file"):
                if st.get(key):
                    add(st.get(key))
    for p in [
        rt / "stockmonitor_runtime" / "v20" / "market" / "latest.json",
        rt / "stockmonitor_runtime" / "v20" / "market" / "last_good.json",
        rt / "data" / "market_snapshot" / "latest.json",
        rt / "stockmonitor_runtime" / "v17_last_good_fullmarket_cache.json",
        rt / "stockmonitor_runtime" / "market_pool_filter_st_kcb.json",
        Path.home() / ".stockmonitor_v12" / "v17_last_good_fullmarket_cache.json",
        Path.home() / ".stockmonitor_v12" / "fullmarket_refresh_latest.json",
        Path.home() / ".stockmonitor_v9" / "cache" / "eastmoney" / "market_pool_filter_st_kcb.json",
        Path.home() / ".stockmonitor_v9" / "market_pool_filter_st_kcb.json",
    ]:
        add(p)
    out: List[Path] = []
    seen = set()
    for p in paths:
        sp = str(p)
        if sp in seen:
            continue
        seen.add(sp)
        out.append(p)
    return out[:20]


def _read_market_rows_uncached(root: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    best_rows: List[Dict[str, Any]] = []
    best_meta: Dict[str, Any] = {
        "source": "known_path_empty",
        "path": "",
        "unique_code_count": 0,
        "raw_count": 0,
        "can_drive_dashboard": False,
        "age_seconds": None,
        "cache_mode": "known_path_no_recursive_scan",
    }
    for p in known_market_cache_paths(root):
        try:
            if not p.exists() or not p.is_file():
                continue
            if p.stat().st_size > 120 * 1024 * 1024:
                continue
            obj = read_json(p, None)
            raw = extract_rows(obj)
            if not raw:
                continue
            rows: List[Dict[str, Any]] = []
            seen = set()
            for r in raw:
                nr = normalize_row(r)
                if not nr:
                    continue
                c = nr.get("code")
                if c in seen:
                    continue
                seen.add(c)
                rows.append(nr)
            if len(rows) < max(1000, len(best_rows)):
                continue
            age = None
            try:
                age = int(max(0, time.time() - p.stat().st_mtime))
            except Exception:
                pass
            if len(rows) > len(best_rows) or (len(rows) == len(best_rows) and age is not None and (best_meta.get("age_seconds") is None or age < int(best_meta.get("age_seconds") or 10**9))):
                best_rows = rows
                best_meta = {
                    "source": "known_path_last_good",
                    "path": str(p),
                    "unique_code_count": len(rows),
                    "raw_count": len(raw),
                    "can_drive_dashboard": len(rows) >= MIN_GOOD_ROWS,
                    "age_seconds": age,
                    "cache_mode": "known_path_no_recursive_scan",
                    "mtime": p.stat().st_mtime,
                    "generated_at": datetime.fromtimestamp(p.stat().st_mtime).replace(microsecond=0).isoformat(),
                }
        except Exception:
            continue
    return best_rows, best_meta


def _market_cache_key(root: Path) -> Tuple[Tuple[str, int, int], ...]:
    key = []
    for p in known_market_cache_paths(root):
        try:
            if p.exists() and p.is_file():
                st = p.stat()
                key.append((str(p), int(st.st_mtime_ns), int(st.st_size)))
        except Exception:
            continue
    return tuple(key)


def read_market_rows(root: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    key = _market_cache_key(root)
    if _MARKET_ROWS_CACHE.get("key") == key:
        rows = _MARKET_ROWS_CACHE.get("rows") or []
        meta = dict(_MARKET_ROWS_CACHE.get("meta") or {})
        meta["memory_cache_hit"] = True
        return rows, meta
    rows, meta = _read_market_rows_uncached(root)
    meta = dict(meta or {})
    meta["memory_cache_hit"] = False
    meta["known_path_count"] = len(key)
    _MARKET_ROWS_CACHE.update({"key": key, "rows": rows, "meta": meta})
    _SEARCH_INDEX_CACHE.update({"key": None, "index": []})
    return rows, meta


def invalidate_market_cache() -> None:
    _MARKET_ROWS_CACHE.update({"key": None, "rows": [], "meta": {}})
    _SEARCH_INDEX_CACHE.update({"key": None, "index": []})


def write_market_cache(root: Path, rows: List[Dict[str, Any]], source: str, report: Dict[str, Any] | None = None) -> Dict[str, Any]:
    normalized: List[Dict[str, Any]] = []
    seen = set()
    for r in rows:
        nr = normalize_row(r)
        if not nr:
            continue
        c = nr.get("code")
        if c in seen:
            continue
        seen.add(c)
        nr["source"] = source
        nr["updated_at"] = now_iso()
        normalized.append(nr)
    generated = now_iso()
    payload = {
        "ok": len(normalized) >= MIN_GOOD_ROWS,
        "version": VERSION,
        "generated_at": generated,
        "source": source,
        "universe_policy": "mainland_a_no_st_no_bj_keep_kcb_gem",
        "full_market_count": len(normalized),
        "rows": normalized,
        "report": report or {},
        "safety_cn": "沪深A公开快照；非Level-2；不连接券商；不自动下单。",
    }
    local_latest = root / "stockmonitor_runtime" / "v20" / "market" / "latest.json"
    local_good = root / "stockmonitor_runtime" / "v20" / "market" / "last_good.json"
    data_latest = root / "data" / "market_snapshot" / "latest.json"
    write_json(local_latest, payload)
    write_json(data_latest, payload)
    if payload["ok"]:
        write_json(local_good, payload)
        write_json(Path.home() / ".stockmonitor_v12" / "v17_last_good_fullmarket_cache.json", normalized)
        write_json(Path.home() / ".stockmonitor_v9" / "cache" / "eastmoney" / "market_pool_filter_st_kcb.json", normalized)
    status = {
        "ok": payload["ok"],
        "version": VERSION,
        "network_refresh_ok": payload["ok"],
        "message_cn": "沪深A股公开快照刷新完成" if payload["ok"] else "刷新返回数量不足，未作为实时成功",
        "refresh_count": len(normalized),
        "verified_cache_count": len(normalized) if payload["ok"] else 0,
        "last_good_written": str(local_good if payload["ok"] else local_latest),
        "runtime_pool_written": str(Path.home() / ".stockmonitor_v9" / "cache" / "eastmoney" / "market_pool_filter_st_kcb.json"),
        "source": source,
        "generated_at": generated,
        "report": report or {},
    }
    write_json(root / "stockmonitor_runtime" / "v20" / "refresh_status.json", status)
    invalidate_market_cache()
    return status


def page_url(host: str, fs: str, pn: int, pz: int = 100) -> str:
    q = urllib.parse.urlencode({
        "pn": pn,
        "pz": pz,
        "po": 1,
        "np": 1,
        "ut": UT,
        "fltt": 2,
        "invt": 2,
        "fid": "f3",
        "fs": fs,
        "fields": FIELDS,
        "_": int(time.time() * 1000) + pn,
    })
    return f"{host}/api/qt/clist/get?{q}"


def http_json(url: str, timeout: float = 5.0) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        raw = resp.read()
    text = raw.decode("utf-8", errors="replace").strip()
    if text.startswith("jQuery") or text.startswith("var "):
        text = text[text.find("(") + 1:text.rfind(")")]
    return json.loads(text)


def try_urls(urls: Iterable[str], timeout: float = 5.0) -> Tuple[Dict[str, Any], str, List[str]]:
    errors: List[str] = []
    for url in urls:
        try:
            return http_json(url, timeout=timeout), url, errors
        except Exception as exc:
            errors.append(f"{url} -> {type(exc).__name__}: {exc}")
            time.sleep(0.05)
    raise RuntimeError("all quote urls failed: " + " | ".join(errors[-4:]))


def parse_eastmoney_row(x: Dict[str, Any], seg_key: str, seg_name: str, used_url: str, pn: int) -> Dict[str, Any]:
    code = clean_code(x.get("f12"))
    return {
        "code": code,
        "name": str(x.get("f14") or ""),
        "market": market_of(code),
        "board": board_of(code),
        "segment": seg_key,
        "segment_name": seg_name,
        "theme": str(x.get("f100") or board_of(code) or "-"),
        "price": num(x.get("f2")),
        "change_pct": num(x.get("f3")),
        "change_amount": num(x.get("f4")),
        "volume": num(x.get("f5")),
        "amount": num(x.get("f6")),
        "turnover_rate": num(x.get("f8")),
        "pe": num(x.get("f9")),
        "high": num(x.get("f15")),
        "low": num(x.get("f16")),
        "open": num(x.get("f17")),
        "pre_close": num(x.get("f18")),
        "total_mv": num(x.get("f20")),
        "float_mv": num(x.get("f21")),
        "net_buy": num(x.get("f62")),
        "source": "eastmoney_public_full_market",
        "source_page": pn,
        "source_url": used_url,
        "updated_at": now_iso(),
    }


def fetch_segment(seg_key: str, seg_name: str, fs: str, max_pages: int = 80, timeout: float = 5.0) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    rep: Dict[str, Any] = {"segment": seg_key, "segment_name": seg_name, "success_pages": [], "failed_pages": [], "empty_pages": [], "errors": [], "rows": 0, "reported_total": None}
    expected_pages = None
    consecutive_failed = 0
    consecutive_empty = 0
    for pn in range(1, max_pages + 1):
        ok = False
        last_err = ""
        for attempt in range(3):
            try:
                js, used, errs = try_urls([page_url(h, fs, pn) for h in EAST_HOSTS], timeout=timeout)
                rep["errors"].extend(errs[-1:])
                data = (js or {}).get("data") or {}
                if rep["reported_total"] is None:
                    total = int(num(data.get("total")))
                    if total > 0:
                        rep["reported_total"] = total
                        expected_pages = max(1, math.ceil(total / 100))
                diff = data.get("diff") or []
                if not diff:
                    rep["empty_pages"].append(pn)
                    consecutive_empty += 1
                    ok = True
                    break
                rep["success_pages"].append(pn)
                consecutive_failed = 0
                consecutive_empty = 0
                for item in diff:
                    r = parse_eastmoney_row(item, seg_key, seg_name, used, pn)
                    if r.get("code") and valid_main_a(r) and (num(r.get("price")) > 0 or num(r.get("pre_close")) > 0):
                        rows.append(r)
                ok = True
                break
            except Exception as exc:
                last_err = f"page {pn} attempt {attempt + 1}: {type(exc).__name__}: {exc}"
                time.sleep(0.15 + 0.1 * attempt)
        if not ok:
            rep["failed_pages"].append(pn)
            rep["errors"].append(last_err)
            consecutive_failed += 1
            if consecutive_failed >= 4:
                break
        if expected_pages and pn >= expected_pages:
            break
        if not expected_pages and consecutive_empty >= 3:
            break
        time.sleep(0.01)
    rep["rows"] = len(rows)
    rep["success_page_count"] = len(rep["success_pages"])
    rep["failed_page_count"] = len(rep["failed_pages"])
    return rows, rep


def refresh_market_snapshot(root: Path) -> Dict[str, Any]:
    started = time.time()
    all_rows: List[Dict[str, Any]] = []
    reports: List[Dict[str, Any]] = []
    seen = set()
    for key, name, fs in SEGMENTS:
        try:
            rows, rep = fetch_segment(key, name, fs, timeout=float(os.environ.get("SM_V20_HTTP_TIMEOUT", "5")))
        except Exception as exc:
            rows, rep = [], {"segment": key, "segment_name": name, "rows": 0, "errors": [f"{type(exc).__name__}: {exc}"]}
        reports.append(rep)
        for r in rows:
            c = clean_code(r.get("code"))
            if c and c not in seen and valid_main_a(r):
                seen.add(c)
                all_rows.append(r)
    report = {
        "segments": reports,
        "raw_count": len(all_rows),
        "elapsed_seconds": round(time.time() - started, 2),
        "generated_at": now_iso(),
        "failed_segments": [r.get("segment") for r in reports if int(r.get("rows") or 0) == 0],
    }
    status = write_market_cache(root, all_rows, source="eastmoney_public_full_market_v20", report=report)
    status["elapsed_seconds"] = report["elapsed_seconds"]
    return status


def get_refresh_status(root: Path) -> Dict[str, Any]:
    with _REFRESH_LOCK:
        cur = dict(_REFRESH_STATUS)
    disk = read_json(root / "stockmonitor_runtime" / "v20" / "refresh_status.json", {}) or {}
    if isinstance(disk, dict) and disk:
        cur["disk_status"] = disk
        if not cur.get("running"):
            cur["last_result"] = disk
            cur["message_cn"] = disk.get("message_cn") or cur.get("message_cn")
    return cur


def start_background_refresh(root: Path) -> Dict[str, Any]:
    with _REFRESH_LOCK:
        if _REFRESH_STATUS.get("running"):
            return dict(_REFRESH_STATUS)
        _REFRESH_STATUS.update({"ok": True, "version": VERSION, "running": True, "last_started_at": now_iso(), "last_finished_at": "", "message_cn": "后台刷新沪深A公开快照中。", "last_result": {}})

    def worker() -> None:
        try:
            result = refresh_market_snapshot(root)
            msg = result.get("message_cn") or "刷新结束"
        except Exception as exc:
            result = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "refresh_count": 0, "generated_at": now_iso()}
            msg = "刷新异常：" + result["error"]
        with _REFRESH_LOCK:
            _REFRESH_STATUS.update({"ok": True, "version": VERSION, "running": False, "last_finished_at": now_iso(), "message_cn": msg, "last_result": result})

    threading.Thread(target=worker, name="stockmonitor-v20-refresh", daemon=True).start()
    return get_refresh_status(root)


def _optional_pinyin_key(text: str) -> str:
    # Keep the clean source package dependency-light.  Chinese name/code search is native;
    # pinyin can be added later as an optional plugin without slowing the first query.
    return ""


def _search_index_key(rows: List[Dict[str, Any]]) -> Tuple[int, str, str]:
    if not rows:
        return (0, "", "")
    return (len(rows), str(rows[0].get("updated_at") or rows[0].get("code") or ""), str(rows[-1].get("updated_at") or rows[-1].get("code") or ""))


def _build_search_index(rows: List[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    key = _search_index_key(rows)
    if _SEARCH_INDEX_CACHE.get("key") == key:
        return _SEARCH_INDEX_CACHE.get("index") or []
    index: List[Tuple[str, Dict[str, Any]]] = []
    for r in rows:
        code = str(r.get("code") or "")
        name = str(r.get("name") or "")
        theme = str(r.get("theme_cn") or r.get("theme") or "")
        board = str(r.get("board") or "")
        blob = " ".join([code, name, theme, board, _optional_pinyin_key(name), _optional_pinyin_key(theme)]).lower()
        index.append((blob, r))
    _SEARCH_INDEX_CACHE.update({"key": key, "index": index})
    return index


def search_index_status(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    idx = _build_search_index(rows)
    return {"ok": True, "version": VERSION, "rows": len(rows), "index_rows": len(idx), "cache_hit": _SEARCH_INDEX_CACHE.get("key") == _search_index_key(rows), "supports_cn": True, "supports_code": True, "supports_optional_pinyin": bool(_optional_pinyin_key("昊华能源"))}


def search_rows(rows: List[Dict[str, Any]], q: str, limit: int = 30) -> List[Dict[str, Any]]:
    q0 = str(q or "").strip().lower()
    if not q0:
        return []
    idx = _build_search_index(rows)
    out: List[Dict[str, Any]] = []
    # Exact code/name prefix matches first.
    for blob, r in idx:
        code = str(r.get("code") or "").lower()
        name = str(r.get("name") or "").lower()
        if code.startswith(q0) or name.startswith(q0):
            out.append(r)
            if len(out) >= limit:
                return out
    seen = {str(r.get("code") or "") for r in out}
    for blob, r in idx:
        c = str(r.get("code") or "")
        if c in seen:
            continue
        if q0 in blob:
            out.append(r)
            seen.add(c)
            if len(out) >= limit:
                break
    return out


def secid_of(code: Any) -> str:
    """Eastmoney secid for public K-line API.  Non-Level-2."""
    c = clean_code(code)
    if c.startswith("6"):
        return "1." + c
    if c.startswith(("0", "3")):
        return "0." + c
    if c.startswith(("4", "8", "9")):
        return "0." + c
    return c


def kline_cache_file(root: Path, code: str, klt: str = "101", fqt: str = "1") -> Path:
    c = clean_code(code)
    safe_klt = "".join(ch for ch in str(klt or "101") if ch.isdigit()) or "101"
    safe_fqt = "".join(ch for ch in str(fqt or "1") if ch.isdigit()) or "1"
    return root / "stockmonitor_runtime" / "v20" / "kline" / f"{c}_{safe_klt}_{safe_fqt}.json"


def _parse_eastmoney_klines(obj: Any, code: str, source_url: str) -> List[Dict[str, Any]]:
    data = obj.get("data") if isinstance(obj, dict) else {}
    if not isinstance(data, dict):
        data = {}
    raw = data.get("klines") or []
    out: List[Dict[str, Any]] = []
    for line in raw:
        parts = str(line).split(",")
        if len(parts) < 11:
            continue
        row = {
            "日期": parts[0],
            "开盘": num(parts[1]),
            "收盘": num(parts[2]),
            "最高": num(parts[3]),
            "最低": num(parts[4]),
            "成交量": num(parts[5]),
            "成交额": num(parts[6]),
            "振幅": pct(parts[7]),
            "涨跌幅": pct(parts[8]),
            "涨跌额": num(parts[9]),
            "换手率": pct(parts[10]),
            "code": clean_code(code),
            "source": "eastmoney_public_kline",
            "source_url": source_url,
        }
        hi = num(row.get("最高"))
        lo = num(row.get("最低"))
        close = num(row.get("收盘"))
        op = num(row.get("开盘"))
        loc = (close - lo) / max(0.0001, hi - lo) if hi > lo else 0.5
        row["收盘位置"] = f"{max(0,min(1,loc))*100:.1f}%"
        if close >= hi * 0.985 and close > op:
            row["结构"] = "近高收盘"
        elif close < op and loc < 0.35:
            row["结构"] = "低收偏弱"
        elif abs(num(parts[8])) <= 1 and num(parts[7]) <= 3:
            row["结构"] = "窄幅蓄势"
        elif num(parts[8]) >= 7:
            row["结构"] = "强趋势/防追高"
        elif num(parts[8]) <= -6:
            row["结构"] = "破位风险"
        else:
            row["结构"] = "震荡确认"
        out.append(row)
    return out


def fetch_kline_public(root: Path, code: Any, klt: str = "101", fqt: str = "1", limit: int = 250, refresh: bool = False, timeout: float = 6.0) -> Dict[str, Any]:
    """Fetch public OHLC K-line data on demand.  This is not Level-2 data."""
    c = clean_code(code)
    if len(c) != 6:
        return {"ok": False, "version": VERSION, "error": "invalid_code", "code": str(code), "items": [], "no_level2": True}
    klt = "".join(ch for ch in str(klt or "101") if ch.isdigit()) or "101"
    fqt = "".join(ch for ch in str(fqt or "1") if ch.isdigit()) or "1"
    limit = max(20, min(1000, int(num(limit, 250))))
    cache = kline_cache_file(root, c, klt, fqt)
    if not refresh and cache.exists():
        obj = read_json(cache, {}) or {}
        if isinstance(obj, dict) and obj.get("items"):
            try:
                age = int(max(0, time.time() - cache.stat().st_mtime))
            except Exception:
                age = None
            obj["cache_age_seconds"] = age
            obj["cache_hit"] = True
            return obj
    url = "https://push2his.eastmoney.com/api/qt/stock/kline/get?" + urllib.parse.urlencode({
        "secid": secid_of(c),
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        "klt": klt,
        "fqt": fqt,
        "end": "20500101",
        "lmt": limit,
        "_": int(time.time() * 1000),
    })
    try:
        js = http_json(url, timeout=timeout)
        items = _parse_eastmoney_klines(js, c, url)
        payload = {
            "ok": bool(items),
            "version": VERSION,
            "code": c,
            "klt": klt,
            "fqt": fqt,
            "limit": limit,
            "count": len(items),
            "items": items[-limit:],
            "source": "eastmoney_public_kline",
            "source_url": url,
            "generated_at": now_iso(),
            "cache_hit": False,
            "no_level2": True,
            "safety_cn": "公开K线OHLC；非Level-2；不连接券商；不自动下单。",
        }
        if items:
            write_json(cache, payload)
        return payload
    except Exception as exc:
        fallback = read_json(cache, {}) or {}
        if isinstance(fallback, dict) and fallback.get("items"):
            fallback.update({"ok": True, "cache_hit": True, "fetch_error": f"{type(exc).__name__}: {exc}", "no_level2": True})
            return fallback
        return {"ok": False, "version": VERSION, "code": c, "error": f"{type(exc).__name__}: {exc}", "source_url": url, "items": [], "no_level2": True, "safety_cn": "公开K线请求失败；未使用Level-2。"}
