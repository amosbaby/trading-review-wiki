# -*- coding: utf-8 -*-
"""Automatic real-market snapshot archiver for StockMonitor V20.2.12.

This module persists daily and intraday public A-share snapshots so event replay,
T+1/T+3/T+5 labels and personal rule validation have an auditable data trail.
It is research-only: no broker, no account, no auto order.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from . import data_store
from . import public_crawler
from .event_backtester import archive_current_snapshot, auto_event_backtest
from .data_store import read_json, write_json, append_jsonl, num

VERSION = "V20.2.12"

SNAPSHOT_PLAN: List[Dict[str, Any]] = [
    {"time": "09:25", "label": "0925_auction", "role_cn": "\u7ade\u4ef7\u5b9a\u4f4d", "refresh": True, "event_backtest": False},
    {"time": "09:35", "label": "0935_open_confirm", "role_cn": "\u5f00\u76d8\u627f\u63a5", "refresh": True, "event_backtest": False},
    {"time": "10:00", "label": "1000_main_bucket", "role_cn": "\u4e3b\u6876\u786e\u8ba4", "refresh": True, "event_backtest": False},
    {"time": "10:30", "label": "1030_divergence", "role_cn": "\u5206\u6b67\u5f3a\u5f31", "refresh": True, "event_backtest": False},
    {"time": "11:30", "label": "1130_midday", "role_cn": "\u5348\u76d8\u5b9a\u6027", "refresh": True, "event_backtest": False},
    {"time": "14:00", "label": "1400_afternoon", "role_cn": "\u5348\u540e\u56de\u6d41", "refresh": True, "event_backtest": False},
    {"time": "14:30", "label": "1430_tail_risk", "role_cn": "\u5c3e\u76d8\u98ce\u9669", "refresh": True, "event_backtest": False},
    {"time": "15:00", "label": "1500_close", "role_cn": "\u7ec8\u76d8\u5feb\u7167", "refresh": True, "event_backtest": False},
    {"time": "15:10", "label": "1510_final", "role_cn": "final\u5f52\u6863", "refresh": True, "event_backtest": False},
    {"time": "15:25", "label": "1525_event_backtest", "role_cn": "\u4e8b\u4ef6\u56de\u6d4b", "refresh": False, "event_backtest": True},
]


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def hhmm_now() -> str:
    return datetime.now().strftime("%H%M")


def _paths(root: Path) -> Dict[str, Path]:
    return {
        "status": root / "data" / "market_archive" / "status.json",
        "log": root / "data" / "market_archive" / "run_log.jsonl",
        "manifest_dir": root / "data" / "market_intraday" / today_str(),
    }


def _read_jsonl(path: Path, limit: int = 80) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    try:
        if not path.exists():
            return rows
        for line in reversed(path.read_text(encoding="utf-8-sig", errors="replace").splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
            if len(rows) >= limit:
                break
    except Exception:
        return rows
    return rows


def _copy_to_label_path(root: Path, label: str, archive_result: Dict[str, Any]) -> str:
    src = Path(str(archive_result.get("intraday_path") or ""))
    if not src.exists():
        return ""
    d = today_str()
    safe_label = "".join(ch if (ch.isalnum() or ch in "_-.") else "_" for ch in str(label or "manual"))[:80]
    dst = root / "data" / "market_intraday" / d / f"{safe_label}.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        obj = read_json(src, {}) or {}
        if isinstance(obj, dict):
            obj["archive_label"] = safe_label
            obj["archive_label_path"] = str(dst)
            write_json(dst, obj)
        else:
            shutil.copyfile(src, dst)
    except Exception:
        shutil.copyfile(src, dst)
    return str(dst)


def _update_manifest(root: Path, record: Dict[str, Any]) -> Dict[str, Any]:
    d = today_str()
    path = root / "data" / "market_intraday" / d / "manifest.json"
    obj = read_json(path, {}) or {}
    entries = obj.get("entries") if isinstance(obj, dict) else []
    if not isinstance(entries, list):
        entries = []
    entries.append({
        "ts": record.get("generated_at"),
        "label": record.get("label"),
        "count": record.get("count"),
        "ok": record.get("ok"),
        "refresh_ok": record.get("refresh_ok"),
        "daily_path": record.get("daily_path"),
        "intraday_path": record.get("intraday_path"),
        "label_path": record.get("label_path"),
        "message_cn": record.get("message_cn"),
    })
    obj = {"ok": True, "version": VERSION, "date": d, "updated_at": now_iso(), "entries": entries[-200:]}
    write_json(path, obj)
    return obj


def run_snapshot_archive(root: Path, label: str | None = None, refresh: bool = False, crawl: bool = False, run_event_backtest: bool = False) -> Dict[str, Any]:
    label = label or f"{hhmm_now()}_manual"
    steps: List[Dict[str, Any]] = []
    refresh_ok = None
    if refresh:
        try:
            r = data_store.refresh_market_snapshot(root)
            refresh_ok = bool(r.get("ok"))
            steps.append({"step": "refresh_market", "result": r})
        except Exception as exc:
            refresh_ok = False
            steps.append({"step": "refresh_market", "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    if crawl:
        try:
            c = public_crawler.run_crawlers(root, targets="all", timeout=6.0)
            steps.append({"step": "crawl_public_sources", "result": c})
        except Exception as exc:
            steps.append({"step": "crawl_public_sources", "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    rows, meta = data_store.read_market_rows(root)
    arch = archive_current_snapshot(root, rows, meta, label=label)
    label_path = ""
    if arch.get("ok"):
        label_path = _copy_to_label_path(root, label, arch)
    record = {
        "ok": bool(arch.get("ok")),
        "version": VERSION,
        "generated_at": now_iso(),
        "label": label,
        "count": len(rows or []),
        "refresh_requested": bool(refresh),
        "refresh_ok": refresh_ok,
        "crawl_requested": bool(crawl),
        "event_backtest_requested": bool(run_event_backtest),
        "daily_path": arch.get("daily_path") or "",
        "intraday_path": arch.get("intraday_path") or "",
        "label_path": label_path,
        "source_meta": meta,
        "archive_result": arch,
        "steps": steps,
        "message_cn": arch.get("message_cn") or "\u5feb\u7167\u6570\u91cf\u4e0d\u8db3\uff0c\u672a\u5199\u5165\u5386\u53f2\u5207\u7247\u3002",
        "safety_cn": "\u672c\u5730\u81ea\u52a8\u5f52\u6863\uff1b\u4ec5\u7528\u4e8e\u590d\u76d8\u3001\u56de\u6d4b\u3001\u8bc1\u4f2a\uff1b\u4e0d\u8fde\u63a5\u5238\u5546\uff0c\u4e0d\u81ea\u52a8\u4e0b\u5355\u3002",
    }
    try:
        manifest = _update_manifest(root, record)
        record["manifest_path"] = str(root / "data" / "market_intraday" / today_str() / "manifest.json")
        record["manifest_count"] = len(manifest.get("entries") or [])
    except Exception as exc:
        record["manifest_error"] = f"{type(exc).__name__}: {exc}"
    paths = _paths(root)
    write_json(paths["status"], record)
    append_jsonl(paths["log"], record)
    if run_event_backtest:
        try:
            eb = auto_event_backtest(root, refresh=False, crawl=crawl, archive=False)
            record["event_backtest_result"] = eb
            write_json(paths["status"], record)
        except Exception as exc:
            record["event_backtest_error"] = f"{type(exc).__name__}: {exc}"
            write_json(paths["status"], record)
    return record


def snapshot_suite(root: Path) -> Dict[str, Any]:
    paths = _paths(root)
    status = read_json(paths["status"], {}) or {}
    log_rows = _read_jsonl(paths["log"], 80)
    hist_dir = root / "data" / "market_history"
    intraday_root = root / "data" / "market_intraday"
    history_files = sorted([p for p in hist_dir.glob("*.json") if p.is_file()]) if hist_dir.exists() else []
    intraday_days = sorted([p.name for p in intraday_root.iterdir() if p.is_dir()]) if intraday_root.exists() else []
    today_manifest = read_json(root / "data" / "market_intraday" / today_str() / "manifest.json", {}) or {}
    plan_rows = []
    for x in SNAPSHOT_PLAN:
        plan_rows.append({
            "time": x["time"],
            "label": x["label"],
            "role_cn": x["role_cn"],
            "refresh": "yes" if x.get("refresh") else "no",
            "event_backtest": "yes" if x.get("event_backtest") else "no",
            "task_name": f"StockMonitor_V20_2_12_{x['label']}",
        })
    return {
        "ok": True,
        "version": VERSION,
        "enabled_by_windows_tasks": True,
        "latest": status,
        "last_label": status.get("label") or "",
        "last_run_at": status.get("generated_at") or "",
        "last_ok": bool(status.get("ok")) if status else False,
        "last_count": int(num(status.get("count"))) if status else 0,
        "history_snapshot_count": len(history_files),
        "intraday_day_count": len(intraday_days),
        "today_intraday_count": len((today_manifest.get("entries") or [])) if isinstance(today_manifest, dict) else 0,
        "today_manifest": today_manifest,
        "plan_rows": plan_rows,
        "log_rows": log_rows,
        "paths": {
            "status": str(paths["status"]),
            "log": str(paths["log"]),
            "market_history": str(hist_dir),
            "market_intraday": str(intraday_root),
            "event_backtest": str(root / "reports" / "event_backtest"),
        },
        "install_bat": "INSTALL_V20_2_12_WINDOWS_AUTO_SNAPSHOT_TASKS_ASCII.bat",
        "uninstall_bat": "UNINSTALL_V20_2_12_WINDOWS_AUTO_SNAPSHOT_TASKS_ASCII.bat",
        "status_cn": "\u81ea\u52a8\u5feb\u7167\u5f15\u64ce\u5df2\u63a5\u5165\uff1a\u76d8\u4e2d\u8282\u70b9\u5feb\u7167 + final\u5f52\u6863 + 15:25\u4e8b\u4ef6\u56de\u6d4b\u3002",
        "safety_cn": "\u8fd9\u662f\u7814\u7a76\u6570\u636e\u751f\u547d\u7ebf\uff1b\u53ea\u4fdd\u5b58\u516c\u5f00\u884c\u60c5\u548c\u672c\u5730\u590d\u76d8\u7ed3\u679c\uff0c\u4e0d\u8fde\u63a5\u5238\u5546\uff0c\u4e0d\u4e0b\u5355\u3002",
    }
