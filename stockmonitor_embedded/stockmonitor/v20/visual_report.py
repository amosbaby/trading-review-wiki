# -*- coding: utf-8 -*-
"""Visual daily report generator for StockMonitor V20.

Creates clean, card-style HTML reports from local snapshots. It is a visual
review artifact only: no broker connection, no automatic order, no Level-2.
"""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from . import VERSION
from .data_store import num, pct, money, today_str


def _e(x: Any) -> str:
    return html.escape(str(x if x is not None else ""), quote=True)


def _css() -> str:
    return r'''
:root{--navy:#071d3a;--navy2:#0b2c55;--gold:#f5bd22;--red:#d91f3d;--green:#1c8a3b;--ink:#0b1f3d;--muted:#6b7280;--paper:#f7f2e9;--card:#ffffff;--line:#e7e0d6;--shadow:0 12px 28px rgba(8,29,58,.12)}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",Arial,sans-serif}.wrap{max-width:1080px;margin:0 auto;background:var(--paper);min-height:100vh}.hero{background:linear-gradient(135deg,#081b35,#102f59 72%,#071b34);color:white;padding:52px 70px 72px;position:relative;border-bottom:7px solid #ef3b2d}.hero:after{content:"";position:absolute;right:0;bottom:0;width:40%;height:100%;background:radial-gradient(circle at 80% 25%,rgba(245,189,34,.18),transparent 40%)}.kicker{letter-spacing:.42em;color:var(--gold);font-family:Georgia,serif;font-size:20px}.no{position:absolute;right:70px;top:52px;color:var(--gold);letter-spacing:.22em;font-family:Georgia,serif;font-size:20px}.hero h1{font-size:58px;line-height:1.08;margin:32px 0 16px;font-weight:900;letter-spacing:-.04em}.hero h1 span{display:block;color:var(--gold)}.sub{font-size:20px;color:#d9e5f5;letter-spacing:.04em}.sub i{display:inline-block;width:7px;height:7px;background:#e72544;border-radius:99px;margin:0 12px}.section{padding:34px 58px 0}.section-title{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}.section-title h2{font-size:28px;margin:0;font-weight:900;letter-spacing:-.03em}.section-title h2:before{content:"";display:inline-block;width:6px;height:26px;background:#d91f3d;margin-right:14px;vertical-align:-4px}.en{font-family:Georgia,monospace;letter-spacing:.18em;color:#8c8c8c;font-size:14px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}.card{background:var(--card);border-radius:10px;padding:24px 22px;box-shadow:var(--shadow);border-left:5px solid #d4d4d4}.card.red{border-left-color:var(--red)}.card.green{border-left-color:var(--green)}.card.gold{border-left-color:var(--gold)}.card b{display:block;color:#4b5563;font-size:18px;margin-bottom:12px}.big{font-size:38px;font-weight:900;letter-spacing:-.04em}.redtxt{color:var(--red)}.greentxt{color:var(--green)}.goldtxt{color:var(--gold)}.barline{background:#1c1c1c;color:white;border-radius:12px;padding:24px 32px;display:flex;justify-content:space-between;align-items:center;box-shadow:var(--shadow);margin-top:22px}.barline strong{font-size:26px}.tag{background:var(--gold);color:#081b35;border-radius:5px;padding:9px 14px;font-weight:900}.rows{display:grid;gap:12px}.row{display:grid;grid-template-columns:190px 1fr;gap:0;background:white;border-radius:8px;overflow:hidden;box-shadow:var(--shadow);border:1px solid var(--line)}.row .label{background:#0a2446;color:white;font-size:20px;font-weight:900;padding:17px 20px}.row .items{padding:17px 20px;display:flex;gap:20px;flex-wrap:wrap;font-size:18px}.row .items span{border-right:1px solid #e5e7eb;padding-right:18px}.row .items span:last-child{border-right:0}.news{display:grid;gap:16px}.news-card{background:white;border-left:6px solid var(--gold);border-radius:10px;padding:22px 28px;box-shadow:var(--shadow);font-size:17px;line-height:1.8}.news-card h3{font-size:23px;margin:0 0 8px}.table{width:100%;border-collapse:separate;border-spacing:0 10px}.table th{font-size:13px;color:#888;letter-spacing:.12em;text-align:left;padding:0 14px}.table td{background:white;padding:16px 14px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}.table td:first-child{border-left:1px solid var(--line);border-radius:8px 0 0 8px;font-weight:900}.table td:last-child{border-right:1px solid var(--line);border-radius:0 8px 8px 0}.footer{margin-top:42px;background:#081b35;color:#d7e7fb;padding:28px 58px;display:flex;justify-content:space-between;align-items:flex-end}.footer b{color:var(--gold)}.note{color:#6b7280;font-size:13px;line-height:1.7;margin-top:12px}.actions{position:sticky;top:0;background:rgba(247,242,233,.92);backdrop-filter:blur(10px);padding:10px 14px;border-bottom:1px solid #e7e0d6;display:flex;gap:8px;z-index:20}.actions button{border:0;background:#0a2446;color:white;border-radius:8px;padding:9px 12px;cursor:pointer}.actions button:nth-child(2){background:#b8860b}@media print{.actions{display:none}body{background:white}.wrap{max-width:none}.card,.row,.news-card{box-shadow:none}.hero{break-inside:avoid}}@media(max-width:760px){.hero{padding:36px 24px 50px}.no{position:static;margin-top:12px}.hero h1{font-size:42px}.section{padding:24px 18px 0}.cards{grid-template-columns:1fr 1fr}.row{grid-template-columns:1fr}.footer{padding:24px;display:block}.barline{display:block}.tag{display:inline-block;margin-top:12px}}
'''


def _card(label: str, value: Any, cls: str = "gold") -> str:
    txt_cls = "redtxt" if cls == "red" else ("greentxt" if cls == "green" else "goldtxt")
    return f'<div class="card {cls}"><b>{_e(label)}</b><div class="big {txt_cls}">{_e(value)}</div></div>'


def _row(label: str, items: List[str]) -> str:
    body = "".join(f"<span>{_e(x)}</span>" for x in (items or ["待确认"])[:8])
    return f'<div class="row"><div class="label">{_e(label)}</div><div class="items">{body}</div></div>'


def _table(title: str, rows: List[Dict[str, Any]], cols: List[str]) -> str:
    if not rows:
        return f'<div class="news-card"><h3>{_e(title)}</h3><p>暂无数据，先刷新沪深A或等待自动快照归档。</p></div>'
    th = "".join(f"<th>{_e(c)}</th>" for c in cols)
    trs = []
    for r in rows[:12]:
        trs.append("<tr>" + "".join(f"<td>{_e(r.get(c, '-'))}</td>" for c in cols) + "</tr>")
    return f'<h3 style="margin:0 0 10px;font-size:22px">{_e(title)}</h3><table class="table"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>'


def _brief_stock(r: Dict[str, Any]) -> str:
    name = r.get("名称") or r.get("name") or "-"
    code = r.get("代码") or r.get("code") or ""
    chg = r.get("涨跌幅") or pct(r.get("change_pct"))
    return f"{name} {chg}" + (f"｜{code}" if code else "")


def build_visual_report_payload(wb: Dict[str, Any], kind: str = "close") -> Dict[str, Any]:
    metrics = wb.get("market_metrics") or {}
    buckets = wb.get("theme_buckets") or []
    resonance = wb.get("resonance") or {}
    candidates = wb.get("top_candidates") or []
    portfolio = wb.get("portfolio_suite") or {}
    event = wb.get("event_backtest") or {}
    obs = wb.get("knowledge_observation") or {}
    auto = wb.get("auto_snapshot") or {}
    close = kind == "close"
    title = "今晚A股" if close else ("盘前计划" if kind == "morning" else "盘中快报")
    subtitle = "发生了什么？" if close else ("今天盯什么？" if kind == "morning" else "现在能不能买？")
    top_bucket = buckets[0] if buckets else {}
    main_gate = metrics.get("gate_cn") or metrics.get("regime_cn") or "等待确认"
    cards = [
        ("市场温度", metrics.get("temperature", "-"), "green" if num(metrics.get("temperature")) >= 60 else "gold"),
        ("风险分", metrics.get("risk_score", "-"), "red" if num(metrics.get("risk_score")) >= 60 else "green"),
        ("主桶", top_bucket.get("题材", "待确认"), "gold"),
        ("共振", resonance.get("score", "-"), "green" if num(resonance.get("score")) >= 60 else "gold"),
    ]
    bucket_rows = []
    for b in buckets[:5]:
        bucket_rows.append(_row(str(b.get("题材") or "待确认"), [
            f"桶位 {b.get('桶位','-')}", f"水位 {b.get('水位','-')}", f"样本 {b.get('样本数','-')}", f"成交 {b.get('成交额','-')}", f"代表 {b.get('代表标的','-')}"
        ]))
    watch_rows = []
    for r in (obs.get("rows") or obs.get("items") or [])[:8]:
        watch_rows.append({"标的": r.get("标的") or r.get("名称") or "-", "题材": r.get("题材") or "-", "等级": r.get("观察等级") or r.get("等级") or "观察", "验证": r.get("验证条件") or r.get("跟进动作") or "等待验证"})
    if not watch_rows:
        for c in candidates[:8]:
            watch_rows.append({"标的": c.get("名称") or "-", "题材": c.get("题材") or "-", "等级": c.get("策略") or "观察", "验证": c.get("风险") or "右侧确认"})
    event_rows = []
    for r in (event.get("recent_events") or event.get("events") or event.get("items") or [])[:8]:
        event_rows.append({"事件": r.get("事件类型") or r.get("type") or r.get("事件") or "事件", "标的": r.get("名称") or r.get("name") or r.get("标的") or "-", "结论": r.get("结论") or r.get("label") or r.get("状态") or "待回填"})
    holdings = (portfolio.get("linked_rows") or [])[:6]
    holding_items = [_brief_stock(x) for x in holdings]
    return {
        "title": title,
        "subtitle": subtitle,
        "kind": kind,
        "main_gate": main_gate,
        "top_bucket": top_bucket.get("题材", "待确认"),
        "cards": cards,
        "bucket_rows_html": "".join(bucket_rows) or _row("主桶", ["暂无主桶数据，先刷新沪深A"]),
        "watch_rows": watch_rows,
        "event_rows": event_rows,
        "holding_items": holding_items,
        "candidate_items": [_brief_stock(c) for c in candidates[:6]],
        "snapshot_status": auto.get("status_cn") or auto.get("message_cn") or "本地快照",
        "event_count": event.get("event_count", 0),
    }


def render_visual_report_html(wb: Dict[str, Any], kind: str = "close") -> str:
    p = build_visual_report_payload(wb, kind)
    now = datetime.now()
    cards_html = "".join(_card(a, b, c) for a, b, c in p["cards"])
    strong_line = f"{p['top_bucket']}｜{p['main_gate']}"
    holdings = p["holding_items"] or ["无持仓联动，去手动记录添加"]
    candidates = p["candidate_items"] or ["暂无候选，先刷新行情/知识入库"]
    event_html = _table("事件回测 / 待回填", p["event_rows"], ["事件", "标的", "结论"])
    watch_html = _table("明日观察 / 盘中跟踪", p["watch_rows"], ["标的", "题材", "等级", "验证"])
    html_text = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>StockMonitor Visual Report</title><style>{_css()}</style></head><body><div class="wrap">
<div class="actions"><button onclick="window.print()">打印 / 另存PDF</button><button onclick="location.reload()">刷新报告</button><button onclick="history.back()">返回系统</button></div>
<header class="hero"><div class="kicker">A STOCK MARKET WRAP</div><div class="no">No. {now.strftime('%Y-%m-%d')}</div><h1>{_e(p['title'])}<span>{_e(p['subtitle'])}</span></h1><div class="sub">{_e(now.strftime('%Y.%m.%d %H:%M'))} 本地复盘报告 <i></i> StockMonitor V20.2.16</div></header>
<section class="section"><div class="section-title"><h2>核心门禁</h2><div class="en">CORE GATE</div></div><div class="cards">{cards_html}</div><div class="barline"><div><strong>{_e(strong_line)}</strong><div style="margin-top:8px;color:#d7dde6">先判断市场能不能做，再看主桶，最后才看个股触发。</div></div><div class="tag">只作观察</div></div></section>
<section class="section"><div class="section-title"><h2>主桶看点</h2><div class="en">SECTOR HIGHLIGHTS</div></div><div class="rows">{p['bucket_rows_html']}</div></section>
<section class="section"><div class="section-title"><h2>观察与持仓</h2><div class="en">WATCHLIST</div></div><div class="rows">{_row('个人持仓', holdings)}{_row('右侧候选', candidates)}</div></section>
<section class="section"><div class="section-title"><h2>明日/盘中跟踪</h2><div class="en">FOLLOW UP</div></div>{watch_html}</section>
<section class="section"><div class="section-title"><h2>事件验证</h2><div class="en">EVENT BACKTEST</div></div>{event_html}<div class="news-card"><h3>复盘纪律</h3><p>报告只负责把市场状态、主桶、观察标的、事件回测和风险边界压缩成一页。真正执行仍以你的交易计划、触发条件、证伪条件为准；不连接券商，不自动下单，不使用Level-2。</p></div></section>
<footer class="footer"><div><b>数据来源</b><br>本地沪深A快照 / 知识库 / 事件回测 / 手动记录<br><span style="color:#9db5d4">{_e(p['snapshot_status'])} ｜ 事件样本 {p['event_count']}</span></div><div style="text-align:right"><b>视觉报告</b><br>StockMonitor V20.2.16</div></footer>
</div></body></html>'''
    return html_text


def generate_visual_report(root: Path, kind: str, wb: Dict[str, Any]) -> Dict[str, Any]:
    kind = kind if kind in ("morning", "close", "intraday") else "close"
    out_dir = root / "reports" / "daily_visual"
    out_dir.mkdir(parents=True, exist_ok=True)
    html_text = render_visual_report_html(wb, kind)
    path = out_dir / f"{today_str()}_{kind}_visual_v20_2_16.html"
    path.write_text(html_text, encoding="utf-8")
    manifest = {"ts": datetime.now().isoformat(timespec="seconds"), "kind": kind, "path": str(path), "file": path.name, "version": VERSION}
    (out_dir / "latest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "version": VERSION, "kind": kind, "path": str(path), "file": path.name, "url": f"/visual-report/view?file={path.name}", "html": html_text, "message_cn": "已生成美化HTML报告；可打开预览，也可打印/另存PDF。"}


def visual_report_suite(root: Path) -> Dict[str, Any]:
    out_dir = root / "reports" / "daily_visual"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(out_dir.glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True)[:20]
    rows = [{"文件": p.name, "路径": str(p), "大小KB": round(p.stat().st_size / 1024, 1), "打开": f"/visual-report/view?file={p.name}"} for p in files]
    latest = rows[0] if rows else None
    return {"ok": True, "version": VERSION, "count": len(rows), "latest": latest, "rows": rows, "dir": str(out_dir), "message_cn": "美化日报保存于 reports/daily_visual/，支持浏览器预览、打印、另存PDF。"}


def safe_report_path(root: Path, filename: str | None) -> Path | None:
    out_dir = (root / "reports" / "daily_visual").resolve()
    if not filename:
        files = sorted(out_dir.glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True)
        return files[0] if files else None
    p = (out_dir / Path(filename).name).resolve()
    try:
        p.relative_to(out_dir)
    except Exception:
        return None
    return p if p.exists() and p.suffix.lower() == ".html" else None
