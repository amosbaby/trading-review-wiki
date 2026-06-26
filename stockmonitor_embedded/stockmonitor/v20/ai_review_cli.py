# -*- coding: utf-8 -*-
from __future__ import annotations
import argparse, json, os
from pathlib import Path
from . import data_store
from .feature_engine import build_workbench
from .ai_review import generate_ai_review, build_ai_packet, commit_ai_review_signals
from .concept_replay import capture_concept_flow_slice, replay_suite, append_concept_flow_signals


def main() -> int:
    ap = argparse.ArgumentParser(description='Generate StockMonitor V20.2.12 AI review packet/report or capture concept-flow slice.')
    ap.add_argument('--kind', choices=['morning','close','risk','intraday'], default='close')
    ap.add_argument('--root', default=os.environ.get('SM_ROOT') or os.getcwd())
    ap.add_argument('--capture-slice', action='store_true')
    ap.add_argument('--final', action='store_true')
    ap.add_argument('--commit-signals', action='store_true')
    ns = ap.parse_args()
    root = Path(ns.root).resolve()
    rows, meta = data_store.read_market_rows(root)
    wb = build_workbench(root, rows, meta, limit=120)
    out = {}
    if ns.capture_slice:
        out['capture'] = capture_concept_flow_slice(root, rows, wb, force_final=ns.final)
        rep = replay_suite(root, rows, wb, auto_virtual=True)
        if ns.commit_signals:
            out['concept_signals'] = append_concept_flow_signals(root, rep)
    out['ai_review'] = generate_ai_review(root, rows, wb, kind=ns.kind)
    if ns.commit_signals:
        packet = build_ai_packet(root, rows, wb, kind=ns.kind)
        out['ai_signals'] = commit_ai_review_signals(root, packet)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get('ai_review', {}).get('ok') else 1

if __name__ == '__main__':
    raise SystemExit(main())
