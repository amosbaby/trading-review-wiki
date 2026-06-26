# -*- coding: utf-8 -*-
from __future__ import annotations
import argparse, json, os
from pathlib import Path
from . import VERSION
from . import data_store
from .feature_engine import build_workbench
from .alpha_playbook import generate_daily_report


def main() -> int:
    ap = argparse.ArgumentParser(description='Generate StockMonitor V20 daily report without web server.')
    ap.add_argument('--kind', choices=['morning','close','intraday'], default='morning')
    ap.add_argument('--root', default=os.environ.get('SM_ROOT') or os.getcwd())
    ap.add_argument('--limit', type=int, default=120)
    ns = ap.parse_args()
    root = Path(ns.root).resolve()
    rows, meta = data_store.read_market_rows(root)
    wb = build_workbench(root, rows, meta, limit=ns.limit)
    out = generate_daily_report(root, ns.kind, wb)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get('ok') else 1

if __name__ == '__main__':
    raise SystemExit(main())
