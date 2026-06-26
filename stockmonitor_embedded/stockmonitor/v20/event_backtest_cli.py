# -*- coding: utf-8 -*-
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .event_backtester import auto_event_backtest, archive_current_snapshot, event_backtest_suite
from . import data_store
from .feature_engine import build_workbench


def main() -> int:
    ap = argparse.ArgumentParser(description="StockMonitor event backtest auto replay")
    ap.add_argument("--root", default=os.environ.get("SM_ROOT") or os.getcwd())
    ap.add_argument("--refresh", action="store_true", help="refresh public market snapshot before replay")
    ap.add_argument("--crawl", action="store_true", help="crawl public event sources before replay")
    ap.add_argument("--archive", action="store_true", help="archive current market snapshot")
    ap.add_argument("--archive-only", action="store_true")
    ap.add_argument("--json", action="store_true", help="print full json")
    ns = ap.parse_args()
    root = Path(ns.root).resolve()
    if ns.archive_only:
        rows, meta = data_store.read_market_rows(root)
        out = archive_current_snapshot(root, rows, meta, label="cli_archive_only")
    elif ns.refresh or ns.crawl or ns.archive:
        out = auto_event_backtest(root, refresh=bool(ns.refresh), crawl=bool(ns.crawl), archive=bool(ns.archive))
    else:
        rows, meta = data_store.read_market_rows(root)
        wb = build_workbench(root, rows, meta, limit=120)
        out = event_backtest_suite(root, rows, wb)
    if ns.json:
        print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    else:
        print(json.dumps({
            "ok": out.get("ok"),
            "version": out.get("version"),
            "message_cn": out.get("message_cn") or out.get("status_cn"),
            "event_count": ((out.get("suite") or out).get("event_count")),
            "history_snapshot_count": ((out.get("suite") or out).get("history_snapshot_count")),
            "report": out.get("report"),
        }, ensure_ascii=False, indent=2, default=str))
    return 0 if out.get("ok", True) is not False else 1


if __name__ == "__main__":
    raise SystemExit(main())
