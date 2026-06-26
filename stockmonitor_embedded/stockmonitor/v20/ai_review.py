# -*- coding: utf-8 -*-
"""V20.2.12 AI review packet and local analyst report center.

V20.2.12 retains browser AbortError handling by supporting local-first review and long external AI calls.

The AI layer reads a curated evidence packet rather than raw caches.  External
AI is optional; by default the module generates deterministic local Markdown and
AI-ready prompts.  No Level-2, no broker, no account, no order.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
import urllib.request

from .data_store import append_jsonl, money, num, pct, read_json, today_str, write_json
from .concept_replay import replay_suite
from . import settings

VERSION = "V20.2.12"


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def packet_dir(root: Path, trade_date: str | None = None) -> Path:
    return root / "data" / "ai_review_packets" / (trade_date or today_str())


def report_dir(root: Path) -> Path:
    return root / "reports" / "ai_review"


def _compact_candidates(rows: List[Dict[str, Any]], limit: int = 12) -> List[Dict[str, Any]]:
    out = []
    for r in rows[:limit]:
        out.append({k: r.get(k) for k in ("排名", "代码", "名称", "题材", "涨跌幅", "成交额", "评分", "策略", "风险")})
    return out


def build_ai_packet(root: Path, rows: List[Dict[str, Any]], wb: Dict[str, Any], *, kind: str = "close", trade_date: str | None = None) -> Dict[str, Any]:
    trade_date = trade_date or today_str()
    replay = replay_suite(root, rows, wb, trade_date=trade_date, auto_virtual=True)
    metrics = wb.get("market_metrics") or {}
    resonance = wb.get("resonance") or {}
    flow = wb.get("concept_flow") or {}
    src = wb.get("source_health") or {}
    packet = {
        "ok": True,
        "version": VERSION,
        "kind": kind,
        "trade_date": trade_date,
        "generated_at": now_iso(),
        "market": {
            "full_market_count": wb.get("full_market_count"),
            "market_temperature": metrics.get("temperature"),
            "risk_score": metrics.get("risk_score"),
            "regime": metrics.get("regime_cn"),
            "stance": metrics.get("stance_cn"),
            "position_cap": metrics.get("position_cap_cn"),
            "breadth": metrics.get("breadth_text"),
            "turnover": metrics.get("amount_total_text"),
            "limit_up_est": metrics.get("limit_up_est"),
            "limit_down_est": metrics.get("limit_down_est"),
        },
        "resonance": {
            "score": resonance.get("score"),
            "regime": resonance.get("regime_cn"),
            "action": resonance.get("action_cn"),
            "components": resonance.get("components") or [],
        },
        "concept_flow_replay": {
            "selected_date": replay.get("selected_date"),
            "frame_count": replay.get("frame_count"),
            "timeline": replay.get("timeline") or [],
            "main_path": (replay.get("migration") or {}).get("main_path") or [],
            "persistence": (replay.get("migration") or {}).get("persistence") or [],
            "tail_return": (replay.get("migration") or {}).get("tail_return") or [],
            "final_source": (replay.get("final_frame") or {}).get("source_type"),
            "final_is_proxy": bool((replay.get("final_frame") or {}).get("is_proxy")),
        },
        "themes": {
            "buckets": wb.get("theme_buckets") or [],
            "concept_top_inflow": flow.get("top_inflow") or [],
            "concept_top_outflow": flow.get("top_outflow") or [],
            "source_type": flow.get("source_type"),
            "note": flow.get("note_cn"),
        },
        "signals": {
            "top_candidates": _compact_candidates(wb.get("top_candidates") or [], 20),
            "alpha_window": ((wb.get("alpha_window") or {}).get("rows") or [])[:20],
            "money_bag": ((wb.get("money_bag") or {}).get("rows") or [])[:20],
            "kline_timing": ((wb.get("kline_timing") or {}).get("candidates") or [])[:20],
            "quant_exit": wb.get("quant_exit") or {},
            "risk_gates": wb.get("risk_gates") or [],
        },
        "watchlist_positions": wb.get("portfolio_suite") or {},
        "closed_loop": {
            "scorecard": wb.get("signal_scorecard") or {},
            "live_week_plan": wb.get("live_week_plan") or {},
            "signal_history": wb.get("signal_history") or {},
        },
        "source_quality": {
            "rows": src.get("rows") or [],
            "proxy_real_matrix": wb.get("proxy_real_matrix") or [],
            "data_freshness": wb.get("data_freshness") or {},
            "boundary_cn": "AI只读取结构化证据包；代理数据必须降权；结论必须给出证据和证伪条件。",
        },
        "external_ai": {
            "configured": bool(settings.ai_config(root).get("configured")),
            "provider": settings.ai_config(root).get("provider"),
            "model": settings.ai_config(root).get("model"),
            "mode_cn": "默认本地生成AI-ready证据包；配置本机AI Token后可由后端调用AI生成复盘。",
        },
        "safety_cn": "AI复盘用于研究、复盘、计划和风控，不是买卖指令；不连接券商、不自动下单。",
    }
    d = packet_dir(root, trade_date)
    d.mkdir(parents=True, exist_ok=True)
    fname = "close_review_packet.json" if kind == "close" else ("morning_plan_packet.json" if kind == "morning" else f"{kind}_packet.json")
    write_json(d / fname, packet)
    write_json(d / "source_quality.json", packet.get("source_quality") or {})
    write_json(d / "intraday_timeline.json", packet.get("concept_flow_replay") or {})
    return packet


def ai_prompt_from_packet(packet: Dict[str, Any]) -> str:
    kind = packet.get("kind") or "close"
    role = "收盘复盘分析师" if kind == "close" else "9:10盘前计划员"
    data = json.dumps(packet, ensure_ascii=False, separators=(",", ":"))[:24000]
    return (
        f"你是A股{role}，请只基于下面结构化证据包做分析。"
        "必须区分真实数据、代理数据、过期数据；必须输出证据、风险反驳、证伪条件；"
        "不得给出自动下单或保证收益结论。\n\n"
        "输出结构：1.市场状态 2.主桶/退潮桶 3.资金迁移路径 4.有效信号/无效信号 "
        "5.风险闸门 6.自选/持仓检查 7.明日验证条件 8.仓位纪律。\n\n"
        f"证据包JSON：{data}"
    )


def _line_value(v: Any, default: str = "-") -> str:
    return str(v if v not in (None, "") else default)


def local_review_markdown(packet: Dict[str, Any]) -> str:
    market = packet.get("market") or {}
    resonance = packet.get("resonance") or {}
    replay = packet.get("concept_flow_replay") or {}
    themes = packet.get("themes") or {}
    signals = packet.get("signals") or {}
    kind = packet.get("kind") or "close"
    title = "收盘AI复盘" if kind == "close" else ("9:10盘前AI计划" if kind == "morning" else "AI研究报告")
    lines: List[str] = []
    lines += [f"# {packet.get('trade_date')} {title}", ""]
    lines += ["## 1. 市场状态", f"- 市场温度：{_line_value(market.get('market_temperature'))}｜风险分：{_line_value(market.get('risk_score'))}｜共振分：{_line_value(resonance.get('score'))}", f"- 状态：{_line_value(market.get('regime'))}｜动作：{_line_value(market.get('stance'))}｜仓位上限：{_line_value(market.get('position_cap'))}", f"- 宽度：{_line_value(market.get('breadth'))}｜量能：{_line_value(market.get('turnover'))}", ""]
    lines += ["## 2. 主桶与资金迁移", f"- 切片数量：{_line_value(replay.get('frame_count'))}｜最终源：{_line_value(replay.get('final_source'))}｜是否代理：{replay.get('final_is_proxy')}"]
    persist = replay.get("persistence") or []
    if persist:
        lines += ["- 持续性题材：" + "、".join([f"{x.get('题材')}({x.get('Top10次数')}次)" for x in persist[:5]])]
    path = replay.get("main_path") or []
    if path:
        lines += ["- 主流入路径：" + " → ".join([f"{x.get('时间')} {x.get('主流入')}" for x in path[:8]])]
    lines += [""]
    lines += ["## 3. 题材与候选", f"- 资金口径：{_line_value(themes.get('source_type'))}｜说明：{_line_value(themes.get('note'))}"]
    candidates = signals.get("top_candidates") or []
    if candidates:
        lines += ["- 右侧候选前列：" + "、".join([f"{x.get('名称')}({x.get('题材')})" for x in candidates[:6]])]
    alpha = signals.get("alpha_window") or []
    if alpha:
        lines += ["- Alpha窗口：" + "、".join([str(x.get('题材') or x.get('概念') or '-') for x in alpha[:5]])]
    lines += [""]
    lines += ["## 4. 风险审查", "- 不接Level-2，打板撤单只能做代理风控；一字、尾盘偷袭、高位A杀必须人工复核。"]
    for g in (signals.get("risk_gates") or [])[:7]:
        lines += [f"- {g.get('闸门')}：{g.get('状态')}｜{g.get('结论')}"]
    lines += [""]
    lines += ["## 5. 明日/下一阶段验证条件", "- 主桶必须看竞价、中军承接、扩散继续；如果中军低开破位或后排大面积冲高回落，主桶降级。", "- 快照代理资金流不得当作真实主力净流入；真实切片也必须和公告、量能、涨停扩散共振。", "- 只做右侧确认，不追脉冲桶后排，不接高位三板/四板一字陷阱。", ""]
    lines += ["## 6. AI数据边界", packet.get("safety_cn") or "不连接券商、不自动下单。", ""]
    return "\n".join(lines)



def call_external_ai(root: Path, prompt: str) -> Dict[str, Any]:
    cfg = settings.ai_config(root, include_secret=True)
    if not cfg.get("configured") or not cfg.get("enabled"):
        return {"ok": False, "skipped": True, "message_cn": "AI未启用或未配置Token，已使用本地Prompt/Markdown。"}
    base = str(cfg.get("base_url") or "https://api.openai.com/v1").rstrip("/")
    model = str(cfg.get("model") or "gpt-4.1-mini")
    provider = settings.normalize_ai_provider(cfg.get("provider"), base, model)
    timeout = max(30, min(240, int(float(cfg.get("timeout_sec") or 120))))
    key = str(cfg.get("api_key") or "")
    try:
        if provider == "openai_compatible_chat":
            url = base + "/chat/completions"
            payload = {"model": model, "messages": [{"role": "system", "content": "你是A股职业复盘研究助理。只基于用户证据包分析，不给自动下单指令。"}, {"role": "user", "content": prompt}], "temperature": float(cfg.get("temperature") or 0.2)}
            extractor = lambda obj: (((obj.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
        else:
            url = base + "/responses"
            payload = {"model": model, "input": prompt, "temperature": float(cfg.get("temperature") or 0.2)}
            def extractor(obj: Dict[str, Any]) -> str:
                if obj.get("output_text"):
                    return str(obj.get("output_text"))
                out = []
                for item in obj.get("output") or []:
                    for c in item.get("content") or []:
                        if c.get("text"):
                            out.append(str(c.get("text")))
                return "\n".join(out)
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        obj = json.loads(raw)
        text = extractor(obj)
        return {"ok": bool(text), "provider": provider, "model": model, "text": text, "raw_preview": raw[:1200], "message_cn": "外部AI调用成功。" if text else "外部AI返回为空。"}
    except Exception as exc:
        hint = "外部AI调用失败，已保留本地报告和Prompt。"
        err = f"{type(exc).__name__}: {exc}"
        if "HTTP Error 404" in err and provider == "openai_responses":
            hint = "外部AI 404：该服务可能不支持 /responses。DeepSeek/通义/硅基等请选择 OpenAI兼容Chat。"
        elif "HTTP Error 404" in err and provider == "openai_compatible_chat":
            hint = "外部AI 404：请检查Base URL不要带 /v1 或多余路径；DeepSeek通常填 https://api.deepseek.com。"
        return {"ok": False, "provider": provider, "endpoint": "/chat/completions" if provider == "openai_compatible_chat" else "/responses", "model": model, "error": err, "message_cn": hint}


def test_external_ai(root: Path) -> Dict[str, Any]:
    return call_external_ai(root, "请用一句中文回复：StockMonitor AI配置测试成功。不要输出投资建议。")

def generate_ai_review(root: Path, rows: List[Dict[str, Any]], wb: Dict[str, Any], *, kind: str = "close", trade_date: str | None = None, external: bool = True) -> Dict[str, Any]:
    packet = build_ai_packet(root, rows, wb, kind=kind, trade_date=trade_date)
    md = local_review_markdown(packet)
    prompt = ai_prompt_from_packet(packet)
    rd = report_dir(root)
    rd.mkdir(parents=True, exist_ok=True)
    fname = f"{packet.get('trade_date')}_{kind}_ai_review.md"
    path = rd / fname
    path.write_text(md, encoding="utf-8")
    prompt_path = packet_dir(root, packet.get("trade_date")) / f"{kind}_ai_prompt.txt"
    prompt_path.write_text(prompt, encoding="utf-8")
    if external:
        external_result = call_external_ai(root, prompt)
    else:
        external_result = {"ok": False, "skipped": True, "message_cn": "已按本地模式生成证据包、Prompt和Markdown，未调用外部AI。"}
    external_path = ""
    if external_result.get("ok") and external_result.get("text"):
        external_path = str(report_dir(root) / f"{packet.get('trade_date')}_{kind}_external_ai_review.md")
        Path(external_path).write_text(str(external_result.get("text")), encoding="utf-8")
    return {"ok": True, "version": VERSION, "kind": kind, "path": str(path), "external_path": external_path, "packet_dir": str(packet_dir(root, packet.get("trade_date"))), "prompt_path": str(prompt_path), "markdown": md, "external_ai": {k:v for k,v in external_result.items() if k != "text"}, "external_text_preview": str(external_result.get("text") or "")[:1800], "external_requested": bool(external), "prompt_preview": prompt[:1800], "message_cn": "AI复盘证据包、Prompt、本地Markdown已生成；" + ("外部AI已尝试调用，结果见external_ai。" if external else "本次未调用外部AI。"), "external_ai_configured": packet.get("external_ai", {}).get("configured"), "safety_cn": packet.get("safety_cn")}


def ai_review_center(root: Path, rows: List[Dict[str, Any]], wb: Dict[str, Any]) -> Dict[str, Any]:
    d = packet_dir(root, today_str())
    reports = sorted(report_dir(root).glob("*.md"))[-20:] if report_dir(root).exists() else []
    replay = replay_suite(root, rows, wb, auto_virtual=True)
    return {
        "ok": True,
        "version": VERSION,
        "packet_dir": str(d),
        "packet_files": [p.name for p in sorted(d.glob("*"))] if d.exists() else [],
        "reports": [{"文件": p.name, "路径": str(p), "更新时间": datetime.fromtimestamp(p.stat().st_mtime).replace(microsecond=0).isoformat()} for p in reports],
        "concept_frame_count": replay.get("frame_count"),
        "main_path": (replay.get("migration") or {}).get("main_path") or [],
        "persistence": (replay.get("migration") or {}).get("persistence") or [],
        "roles": [
            {"角色": "复盘分析师", "任务": "盘面归因、主桶变化、资金迁移"},
            {"角色": "风控审查员", "任务": "代理数据降权、诱多/A杀/证伪点"},
            {"角色": "策略研究员", "任务": "信号入库、胜率回填、规则降权"},
            {"角色": "盘前计划员", "任务": "9:10计划、竞价验证、仓位纪律"},
        ],
        "external_ai": settings.ai_config(root, include_secret=False),
        "safety_cn": "AI复盘中心只做研究、计划、复盘与风控；不下单。",
    }


def commit_ai_review_signals(root: Path, packet: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if packet is None:
        p = packet_dir(root, today_str()) / "close_review_packet.json"
        packet = read_json(p, {}) or {}
    sig_path = root / "data" / "strategy" / "ai_review_signals_v20_2_7.jsonl"
    written = 0
    replay = packet.get("concept_flow_replay") or {}
    for x in replay.get("persistence") or []:
        append_jsonl(sig_path, {
            "ts": now_iso(),
            "version": VERSION,
            "trade_date": packet.get("trade_date"),
            "signal_type": "ai_review_main_bucket_candidate",
            "concept": x.get("题材"),
            "top10_count": x.get("Top10次数"),
            "evidence": "concept_flow_replay_persistence",
            "label_status": "pending_t1_t3_t5",
            "safety_cn": "AI复盘信号只用于观察和回测。",
        })
        written += 1
    return {"ok": True, "version": VERSION, "written": written, "path": str(sig_path), "message_cn": "AI复盘信号已入库，等待后续收益/回撤标签回填。"}
