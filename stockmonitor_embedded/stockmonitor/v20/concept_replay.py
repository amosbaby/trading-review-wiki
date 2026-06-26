# -*- coding: utf-8 -*-
"""V20.2.12 concept-flow slicing, replay and migration signals.

This module builds a daily concept-flow time-slice library.  It prefers real
public FinFlow/board-flow files when present, otherwise it writes an explicitly
marked snapshot proxy slice from the current A-share snapshot.  It never uses
Level-2, never connects to brokers and never creates orders.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .data_store import append_jsonl, money, num, pct, read_json, today_str, write_json, read_market_rows
from .feature_engine import build_workbench
from . import settings

VERSION = "V20.2.12"

_SCHED_LOCK = threading.Lock()
_SCHED_STATUS: Dict[str, Any] = {
    "ok": True,
    "version": VERSION,
    "running": False,
    "last_started_at": "",
    "last_capture_at": "",
    "last_result": {},
    "interval_sec": 300,
    "message_cn": "尚未启动概念资金流切片调度。",
}


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def hhmm() -> str:
    return datetime.now().strftime("%H%M")


def time_label_from_hhmm(x: str) -> str:
    x = ''.join(ch for ch in str(x or '') if ch.isdigit())[:4].zfill(4)
    return f"{x[:2]}:{x[2:]}"


def date_dir(root: Path, trade_date: str | None = None) -> Path:
    d = trade_date or today_str()
    return root / "data" / "concept_flow" / d


def _extract_concept_name(x: Dict[str, Any]) -> str:
    return str(x.get("concept") or x.get("概念") or x.get("题材") or x.get("name") or x.get("板块") or "-")


def _flow_value(x: Dict[str, Any]) -> float:
    for k in ("net_inflow", "净流入", "净流出", "amount", "成交额"):
        if k in x:
            return num(x.get(k))
    return 0.0



def _normalize_finflow_rows(rows: List[Dict[str, Any]], source: str) -> Dict[str, Any]:
    norm_rows = []
    for i, x in enumerate(rows or [], 1):
        if not isinstance(x, dict):
            continue
        name = _extract_concept_name(x)
        if name in ("-", "", "None"):
            continue
        val = _flow_value(x)
        norm_rows.append({
            "rank": int(x.get("rank") or x.get("排名") or i),
            "concept": name,
            "net_inflow": val,
            "net_inflow_text": x.get("net_inflow_text") or money(val),
            "change_pct": num(x.get("change_pct") or x.get("涨跌幅") or x.get("pct")),
            "amount": num(x.get("amount") or x.get("成交额")),
            "source": source,
            "is_proxy": False,
        })
    inflow = sorted([r for r in norm_rows if num(r.get("net_inflow")) >= 0], key=lambda r: num(r.get("net_inflow")), reverse=True)[:20]
    outflow = sorted([r for r in norm_rows if num(r.get("net_inflow")) < 0], key=lambda r: num(r.get("net_inflow")))[:20]
    return {"top_inflow": inflow, "top_outflow": outflow, "rows": norm_rows, "source": source, "is_proxy": False}


def _parse_finflow_text(text: str, source: str) -> Dict[str, Any]:
    t = text.strip()
    # 1) direct JSON or embedded JSON returned by a public API/export endpoint.
    if t.startswith("{") or t.startswith("["):
        try:
            obj = json.loads(t)
            if isinstance(obj, list):
                return _normalize_finflow_rows(obj, source)
            if isinstance(obj, dict):
                rows = obj.get("rows") or obj.get("data") or obj.get("concepts") or obj.get("items") or []
                inflow = obj.get("top_inflow") or obj.get("inflow") or obj.get("topInflow") or []
                outflow = obj.get("top_outflow") or obj.get("outflow") or obj.get("topOutflow") or []
                if rows or inflow or outflow:
                    merged = list(rows or []) + list(inflow or []) + list(outflow or [])
                    parsed = _normalize_finflow_rows(merged, source)
                    if inflow:
                        parsed["top_inflow"] = _normalize_finflow_rows(inflow, source).get("top_inflow") or parsed["top_inflow"]
                    if outflow:
                        tmp = _normalize_finflow_rows(outflow, source)
                        parsed["top_outflow"] = tmp.get("top_outflow") or tmp.get("top_inflow") or parsed["top_outflow"]
                    return parsed
        except Exception:
            pass
    # 2) Next/Nuxt/SSR embedded JSON probe.  We keep it conservative; if the
    # page is only front-end rendered, we mark it as unparseable and fallback.
    for m in re.finditer(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', text, flags=re.S|re.I):
        try:
            obj = json.loads(m.group(1))
            blob = json.dumps(obj, ensure_ascii=False)
            # Try to extract dictionaries around known flow field names.
            if any(k in blob for k in ("top_inflow", "净流入", "concept", "概念")):
                # Generic extraction is intentionally disabled unless an export
                # shape is clear, to avoid hallucinating rows from layout text.
                return {"rows": [], "top_inflow": [], "top_outflow": [], "source": source, "parse_warning_cn": "发现页面JSON，但未识别为稳定资金流导出结构。"}
        except Exception:
            continue
    return {"rows": [], "top_inflow": [], "top_outflow": [], "source": source, "parse_warning_cn": "页面可访问，但未发现可稳定解析的资金流JSON/API。"}


def probe_finflow(root: Path, trade_date: str | None = None) -> Dict[str, Any]:
    cfg = settings.finflow_config(root)
    trade_date = trade_date or today_str()
    url = str(cfg.get("finflow_url_template") or "https://fin-flow.lingsbot.online/?date={date}").replace("{date}", trade_date)
    if not cfg.get("enabled", True):
        return {"ok": False, "version": VERSION, "enabled": False, "url": url, "message_cn": "FinFlow探测已关闭。"}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "StockMonitor/20.2.2 (+local personal research; no level2)"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read(2_000_000)
            status = getattr(resp, "status", 200)
            ctype = resp.headers.get("Content-Type", "")
        text = raw.decode("utf-8", errors="replace")
        parsed = _parse_finflow_text(text, "finflow_lingsbot")
        ok = bool(parsed.get("top_inflow") or parsed.get("top_outflow") or parsed.get("rows"))
        out = {"ok": ok, "version": VERSION, "url": url, "http_status": status, "content_type": ctype, "bytes": len(raw), "parsed_counts": {"rows": len(parsed.get("rows") or []), "top_inflow": len(parsed.get("top_inflow") or []), "top_outflow": len(parsed.get("top_outflow") or [])}, "parse_warning_cn": parsed.get("parse_warning_cn", ""), "message_cn": "FinFlow真实资金流已解析。" if ok else "FinFlow页面可访问但未发现稳定JSON；系统会自动回落到自采公开源/快照代理。"}
        if ok:
            ddir = date_dir(root, trade_date); ddir.mkdir(parents=True, exist_ok=True)
            parsed.update({"source": "finflow_lingsbot", "trade_date": trade_date, "fetched_at": now_iso(), "is_proxy": False})
            write_json(ddir / "latest.finflow.public.json", parsed)
            write_json(ddir / f"{hhmm()}.finflow.public.json", parsed)
        diag = root / "data_sources" / "finflow_probe_status.json"
        write_json(diag, out)
        return out
    except Exception as exc:
        out = {"ok": False, "version": VERSION, "url": url, "error": f"{type(exc).__name__}: {exc}", "message_cn": "FinFlow探测失败；系统会自动使用自采公开源/快照代理。"}
        try:
            write_json(root / "data_sources" / "finflow_probe_status.json", out)
        except Exception:
            pass
        return out


def latest_finflow_public(root: Path, trade_date: str | None = None) -> Dict[str, Any]:
    # First use already captured public FinFlow files, then optionally probe once.
    ddir = date_dir(root, trade_date)
    if ddir.exists():
        files = sorted(list(ddir.glob("*.finflow.public.json")) + [ddir / "latest.finflow.public.json"], key=lambda p: p.name, reverse=True)
        for p in files:
            if not p.exists():
                continue
            obj = read_json(p, {}) or {}
            if isinstance(obj, dict) and (obj.get("top_inflow") or obj.get("top_outflow") or obj.get("rows")):
                obj["_path"] = str(p)
                return obj
    cfg = settings.finflow_config(root)
    if cfg.get("enabled", True) and cfg.get("allow_html_probe", True):
        pr = probe_finflow(root, trade_date)
        if pr.get("ok"):
            return latest_finflow_public(root, trade_date)
    return {}


def latest_public_flow(root: Path, trade_date: str | None = None) -> Dict[str, Any]:
    ddir = date_dir(root, trade_date)
    candidates: List[Path] = []
    for name in ("latest.finflow.public.json", "1500.final.json", "latest.public_auto.json", "latest.json"):
        p = ddir / name
        if p.exists():
            candidates.append(p)
    if ddir.exists():
        candidates += sorted([p for p in ddir.glob("*.public.json") if p.is_file()], key=lambda p: p.name, reverse=True)
    for p in candidates:
        obj = read_json(p, {}) or {}
        if isinstance(obj, dict) and (obj.get("top_inflow") or obj.get("top_outflow") or obj.get("rows")):
            obj["_path"] = str(p)
            return obj
    return {}


def _proxy_rows_from_buckets(buckets: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    all_rows: List[Dict[str, Any]] = []
    for i, b in enumerate(buckets or [], 1):
        water = num(b.get("水位"))
        avg = num(str(b.get("平均涨跌") or "0").replace("%", ""))
        amount_proxy = num(str(b.get("成交额") or "0").replace("亿", "")) * 100000000
        net_proxy = amount_proxy * max(-0.12, min(0.12, avg / 100.0))
        if not net_proxy:
            net_proxy = (water - 50) * 10000000
        all_rows.append({
            "rank": i,
            "concept": b.get("题材") or "待确认",
            "type": "快照题材桶",
            "net_inflow": round(net_proxy, 2),
            "net_inflow_text": "快照代理",
            "change_pct": avg,
            "amount": amount_proxy,
            "water_level": water,
            "bucket": b.get("桶位"),
            "members": b.get("样本数"),
            "lead_names": b.get("代表标的"),
            "source": "snapshot_proxy_theme_bucket",
            "is_proxy": True,
        })
    inflow = sorted(all_rows, key=lambda r: num(r.get("net_inflow")), reverse=True)[:20]
    outflow = sorted(all_rows, key=lambda r: num(r.get("net_inflow")))[:20]
    return inflow, outflow, all_rows


def _real_rows_from_public(public: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    inflow = [x for x in (public.get("top_inflow") or []) if isinstance(x, dict)]
    outflow = [x for x in (public.get("top_outflow") or []) if isinstance(x, dict)]
    rows = [x for x in (public.get("rows") or []) if isinstance(x, dict)]
    if not rows:
        rows = inflow + outflow
    def norm(x: Dict[str, Any], rank: int) -> Dict[str, Any]:
        val = _flow_value(x)
        return {
            "rank": rank,
            "concept": _extract_concept_name(x),
            "type": x.get("type") or x.get("板块类型") or "公开资金流",
            "net_inflow": val,
            "net_inflow_text": x.get("net_inflow_text") or money(val),
            "change_pct": num(x.get("change_pct") or x.get("涨跌幅")),
            "amount": num(x.get("amount") or x.get("成交额")),
            "source": x.get("source") or public.get("source") or "public_concept_flow",
            "is_proxy": False,
        }
    ni = [norm(x, i) for i, x in enumerate(inflow, 1)]
    no = [norm(x, i) for i, x in enumerate(outflow, 1)]
    all_rows = [norm(x, i) for i, x in enumerate(rows, 1)]
    return ni, no, all_rows


def build_slice_payload(root: Path, rows: List[Dict[str, Any]], wb: Dict[str, Any], *, trade_date: str | None = None, label: str | None = None, force_proxy: bool = False) -> Dict[str, Any]:
    trade_date = trade_date or today_str()
    label = label or hhmm()
    public = {} if force_proxy else (latest_finflow_public(root, trade_date) or latest_public_flow(root, trade_date))
    if public and not public.get("is_proxy") and (public.get("top_inflow") or public.get("rows")):
        inflow, outflow, all_rows = _real_rows_from_public(public)
        source_type = "real_public_concept_flow"
        is_proxy = False
        source_note = "真实公开概念/行业资金流切片优先。"
    else:
        inflow, outflow, all_rows = _proxy_rows_from_buckets(wb.get("theme_buckets") or [])
        source_type = "snapshot_proxy"
        is_proxy = True
        source_note = "沪深A快照代理资金流；不得当作真实主力净流入。"
    metrics = wb.get("market_metrics") or {}
    buckets = wb.get("theme_buckets") or []
    main_bucket = buckets[0] if buckets else {}
    payload = {
        "ok": bool(inflow or outflow or all_rows),
        "version": VERSION,
        "trade_date": trade_date,
        "date": trade_date,
        "hhmm": ''.join(ch for ch in label if ch.isdigit())[:4].zfill(4),
        "time": time_label_from_hhmm(label),
        "generated_at": now_iso(),
        "source_type": source_type,
        "source_note_cn": source_note,
        "is_proxy": is_proxy,
        "no_level2": True,
        "top_inflow": inflow[:20],
        "top_outflow": outflow[:20],
        "concept_rank_all": all_rows[:200],
        "market_temperature": metrics.get("temperature"),
        "market_risk_score": metrics.get("risk_score"),
        "market_regime": metrics.get("regime_cn"),
        "main_bucket": main_bucket.get("题材") or "待确认",
        "main_bucket_water": main_bucket.get("水位"),
        "theme_buckets": buckets[:30],
        "source_quality": {
            "concept_flow": "proxy" if is_proxy else "real_public",
            "confidence": 0.42 if is_proxy else 0.82,
            "decision_boundary_cn": "代理数据只做观察；真实切片也需和中军、扩散、公告、指数共同验证。",
        },
        "safety_cn": "非Level-2；不连接券商；不自动下单；资金流只作为复盘与策略验证证据。",
    }
    return payload


def capture_concept_flow_slice(root: Path, rows: List[Dict[str, Any]], wb: Dict[str, Any], *, label: str | None = None, force_final: bool = False, force_proxy: bool = False) -> Dict[str, Any]:
    payload = build_slice_payload(root, rows, wb, label=label, force_proxy=force_proxy)
    ddir = date_dir(root, payload["trade_date"])
    ddir.mkdir(parents=True, exist_ok=True)
    hh = payload.get("hhmm") or hhmm()
    slice_path = ddir / f"{hh}.json"
    write_json(slice_path, payload)
    write_json(ddir / "latest.json", payload)
    write_json(ddir / "latest.provisional.json", payload)
    final_path = ddir / "1500.final.json"
    final_due = force_final or int(hh[:2] or 0) >= 15
    final_written = False
    final_locked = False
    if final_due:
        if final_path.exists() and not force_final:
            final_locked = True
        else:
            final_payload = dict(payload)
            final_payload["hhmm"] = "1500"
            final_payload["time"] = "15:00"
            final_payload["final_locked"] = True
            write_json(final_path, final_payload)
            final_written = True
    result = {
        "ok": True,
        "version": VERSION,
        "path": str(slice_path),
        "latest_path": str(ddir / "latest.json"),
        "final_path": str(final_path),
        "final_written": final_written,
        "final_locked": final_locked,
        "count_inflow": len(payload.get("top_inflow") or []),
        "count_outflow": len(payload.get("top_outflow") or []),
        "source_type": payload.get("source_type"),
        "message_cn": "概念资金流切片已写入；15:00 final会锁定为收盘复盘口径。",
        "safety_cn": payload.get("safety_cn"),
    }
    _SCHED_STATUS.update({"last_capture_at": now_iso(), "last_result": result, "message_cn": result["message_cn"]})
    return result


def _slice_files(root: Path, trade_date: str | None = None) -> List[Path]:
    ddir = date_dir(root, trade_date)
    if not ddir.exists():
        return []
    files = []
    for p in ddir.glob("*.json"):
        if p.name.startswith("latest"):
            continue
        if p.name.endswith(".public.json"):
            continue
        if p.name.endswith(".auto.json"):
            continue
        if p.name in {"replay_summary.json"}:
            continue
        files.append(p)
    def key(p: Path) -> Tuple[int, str]:
        if p.name.startswith("1500"):
            return (1500, p.name)
        digits = ''.join(ch for ch in p.stem if ch.isdigit())[:4]
        return (int(digits or 9999), p.name)
    return sorted(files, key=key)


def available_dates(root: Path, limit: int = 120) -> List[str]:
    base = root / "data" / "concept_flow"
    if not base.exists():
        return []
    out = [p.name for p in base.iterdir() if p.is_dir() and len(p.name) >= 8]
    return sorted(out, reverse=True)[:limit]


def load_replay_frames(root: Path, trade_date: str | None = None) -> List[Dict[str, Any]]:
    frames: List[Dict[str, Any]] = []
    for p in _slice_files(root, trade_date):
        obj = read_json(p, {}) or {}
        if isinstance(obj, dict) and (obj.get("top_inflow") or obj.get("top_outflow") or obj.get("theme_buckets")):
            obj["file"] = p.name
            obj["path"] = str(p)
            frames.append(obj)
    return frames


def migration_analysis(frames: List[Dict[str, Any]]) -> Dict[str, Any]:
    appear: Dict[str, List[str]] = defaultdict(list)
    ranks: Dict[str, List[int]] = defaultdict(list)
    main_path: List[Dict[str, Any]] = []
    for f in frames:
        t = f.get("time") or time_label_from_hhmm(f.get("hhmm") or "0000")
        inflow = [x for x in (f.get("top_inflow") or []) if isinstance(x, dict)]
        if inflow:
            lead = _extract_concept_name(inflow[0])
            main_path.append({"时间": t, "主流入": lead, "来源": f.get("source_type"), "是否代理": "是" if f.get("is_proxy") else "否"})
        for idx, x in enumerate(inflow[:10], 1):
            name = _extract_concept_name(x)
            appear[name].append(t)
            ranks[name].append(idx)
    rows = []
    for name, ts in sorted(appear.items(), key=lambda kv: (-len(kv[1]), min(ranks[kv[0]]) if ranks[kv[0]] else 99)):
        first, last = ts[0], ts[-1]
        rows.append({
            "题材": name,
            "首次进入": first,
            "最后出现": last,
            "Top10次数": len(ts),
            "最佳排名": min(ranks[name]) if ranks[name] else "-",
            "持续性": "主桶候选" if len(ts) >= 3 else ("脉冲观察" if len(ts) == 1 else "轮动观察"),
            "次日验证": "竞价中军承接+扩散继续" if len(ts) >= 3 else "防冲高回落",
        })
    tail_return = []
    if len(frames) >= 2:
        early = {_extract_concept_name(x) for f in frames[:max(1, len(frames)//2)] for x in (f.get("top_inflow") or [])[:10] if isinstance(x, dict)}
        late = {_extract_concept_name(x) for f in frames[-2:] for x in (f.get("top_inflow") or [])[:10] if isinstance(x, dict)}
        for name in sorted(late - early):
            tail_return.append({"题材": name, "信号": "尾盘/后半场新进入", "验证": "次日竞价确认，不追后排"})
    return {"main_path": main_path, "persistence": rows[:50], "tail_return": tail_return[:30]}


def replay_suite(root: Path, rows: List[Dict[str, Any]], wb: Dict[str, Any], *, trade_date: str | None = None, auto_virtual: bool = True) -> Dict[str, Any]:
    dates = available_dates(root)
    selected = trade_date or (dates[0] if dates else today_str())
    frames = load_replay_frames(root, selected)
    virtual_frame = None
    if not frames and auto_virtual:
        virtual_frame = build_slice_payload(root, rows, wb, trade_date=selected, label=hhmm())
        virtual_frame["virtual_only"] = True
        frames = [virtual_frame]
    mig = migration_analysis(frames)
    final = next((f for f in reversed(frames) if str(f.get("file") or "").startswith("1500") or f.get("final_locked")), frames[-1] if frames else {})
    timeline = []
    for i, f in enumerate(frames, 1):
        timeline.append({
            "序号": i,
            "时间": f.get("time") or time_label_from_hhmm(f.get("hhmm")),
            "主桶": f.get("main_bucket") or ((f.get("top_inflow") or [{}])[0].get("concept") if f.get("top_inflow") else "-"),
            "净流入Top": len(f.get("top_inflow") or []),
            "净流出Top": len(f.get("top_outflow") or []),
            "来源": f.get("source_type"),
            "代理": "是" if f.get("is_proxy") else "否",
            "文件": f.get("file") or ("virtual" if f.get("virtual_only") else ""),
        })
    out = {
        "ok": True,
        "version": VERSION,
        "selected_date": selected,
        "available_dates": dates,
        "frame_count": len(frames),
        "timeline": timeline,
        "frames": frames[-80:],
        "final_frame": final,
        "migration": mig,
        "playback_controls": ["按交易日查看", "日内时间轴", "播放/暂停", "1x/2x/5x", "15:00 final锁定"],
        "data_boundary_cn": "真实FinFlow/公开资金流优先；无真实切片时使用快照代理并明确标注。",
        "safety_cn": "资金流切片用于复盘、回测和AI证据包，不是买卖指令。",
    }
    write_json(date_dir(root, selected) / "replay_summary.json", {k: v for k, v in out.items() if k != "frames"})
    return out


def append_concept_flow_signals(root: Path, replay: Dict[str, Any]) -> Dict[str, Any]:
    sig_path = root / "data" / "strategy" / "concept_flow_signals_v20_2_7.jsonl"
    written = 0
    date = replay.get("selected_date") or today_str()
    for r in (replay.get("migration") or {}).get("persistence") or []:
        if int(r.get("Top10次数") or 0) < 2:
            continue
        row = {
            "ts": now_iso(),
            "version": VERSION,
            "trade_date": date,
            "signal_type": "concept_flow_top10_persist",
            "concept": r.get("题材"),
            "first_seen": r.get("首次进入"),
            "last_seen": r.get("最后出现"),
            "top10_count": r.get("Top10次数"),
            "best_rank": r.get("最佳排名"),
            "label_status": "pending_t1_t3_t5",
            "safety_cn": "题材资金流信号仅用于复盘统计和次日验证。",
        }
        append_jsonl(sig_path, row)
        written += 1
    return {"ok": True, "version": VERSION, "written": written, "path": str(sig_path), "message_cn": "概念资金流持续性信号已入库，后续可做T+1/T+3/T+5回填。"}


def start_background_capture(root: Path, interval_sec: int = 300) -> Dict[str, Any]:
    interval_sec = max(60, min(3600, int(interval_sec or 300)))
    with _SCHED_LOCK:
        if _SCHED_STATUS.get("running"):
            return dict(_SCHED_STATUS)
        _SCHED_STATUS.update({"running": True, "last_started_at": now_iso(), "interval_sec": interval_sec, "message_cn": "概念资金流切片后台调度已启动。"})

    def loop() -> None:
        while _SCHED_STATUS.get("running"):
            try:
                rows, meta = read_market_rows(root)
                wb = build_workbench(root, rows, meta, limit=80)
                capture_concept_flow_slice(root, rows, wb)
            except Exception as exc:
                _SCHED_STATUS.update({"message_cn": f"切片采集异常：{type(exc).__name__}: {exc}"})
            time.sleep(interval_sec)

    th = threading.Thread(target=loop, daemon=True, name="concept-flow-capture-v2022")
    th.start()
    return dict(_SCHED_STATUS)


def stop_background_capture() -> Dict[str, Any]:
    with _SCHED_LOCK:
        _SCHED_STATUS["running"] = False
        _SCHED_STATUS["message_cn"] = "概念资金流切片后台调度已停止。"
    return dict(_SCHED_STATUS)


def capture_status(root: Path) -> Dict[str, Any]:
    st = dict(_SCHED_STATUS)
    dates = available_dates(root, limit=10)
    st["available_dates"] = dates
    st["today_frame_count"] = len(load_replay_frames(root, today_str()))
    return st
