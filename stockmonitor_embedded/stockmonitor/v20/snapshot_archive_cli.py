# -*- coding: utf-8 -*-
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .snapshot_archiver import run_snapshot_archive, snapshot_suite


def main() -> int:
    ap = argparse.ArgumentParser(description="StockMonitor V20.2.12 automatic snapshot archiver")
    ap.add_argument("--root", default=".")
    ap.add_argument("--label", default="")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--crawl", action="store_true")
    ap.add_argument("--event-backtest", action="store_true")
    ap.add_argument("--status", action="store_true")
    ns = ap.parse_args()
    root = Path(ns.root).resolve()
    if ns.status:
        out = snapshot_suite(root)
    else:
        out = run_snapshot_archive(root, label=ns.label or None, refresh=ns.refresh, crawl=ns.crawl, run_event_backtest=ns.event_backtest)
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
