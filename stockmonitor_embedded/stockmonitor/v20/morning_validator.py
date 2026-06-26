# -*- coding: utf-8 -*-
"""R9 morning validator for StockMonitor V20.2.18.

Purpose: take yesterday/last AI noise-gate plan, add early-news context, then
validate candidates at 09:27 auction and 09:35 opening confirmation.
R9 also reads global macro / US event / Citi-view context as a gate.

Safety: local research only. No broker connection. No auto order.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import VERSION
from . import data_store
from . import private_wiki
from . import global_macro


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        pass
    return default


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _num(x: Any, default: float = 0.0) -> float:
    try:
        if x is None:
            return default
        s = str(x).replace("%", "").replace(",", "").replace("万", "").strip()
        return float(s)
    except Exception:
        return default


def _money_yuan(x: Any) -> float:
    try:
        if x is None:
            return 0.0
        s = str(x).replace(",", "").strip()
        if s.endswith("亿"):
            return float(s[:-1]) * 100000000
        if s.endswith("万"):
            return float(s[:-1]) * 10000
        return float(s)
    except Exception:
        return 0.0


def _market_maps(rows: List[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    by_code: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, Dict[str, Any]] = {}
    for r in rows or []:
        c = str(r.get("code") or r.get("代码") or "").strip()
        n = str(r.get("name") or r.get("名称") or "").strip()
        if c:
            by_code[c] = r
        if n:
            by_name[n] = r
    return by_code, by_name


def _candidate_rows(root: Path, rows: List[Dict[str, Any]], state: Dict[str, Any], use_latest: bool = True) -> Dict[str, Any]:
    p = root / "data" / "knowledge_observation" / "noise_gate_latest.json"
    latest = _read_json(p, {}) if use_latest else {}
    if not latest.get("ok"):
        try:
            latest = private_wiki.noise_gate_suite(root, rows, state, use_ai=False, crawl=False)
        except Exception as exc:
            latest = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "focus_rows": [], "plan_rows": [], "clue_rows": []}
    focus = list(latest.get("focus_rows") or [])
    plan = list(latest.get("plan_rows") or [])
    clue = list(latest.get("clue_rows") or [])
    return {"latest": latest, "focus": focus, "plan": plan, "clue": clue, "candidates": (focus + plan + clue)[:120]}


def _recent_early_notes(root: Path, limit: int = 20) -> List[Dict[str, Any]]:
    base = private_wiki.wiki_root(root)
    out: List[Dict[str, Any]] = []
    candidates = []
    for sub in ["raw/盘前", "raw/临时资料", "raw/日复盘", "wiki/复盘"]:
        d = base / sub
        if d.exists():
            candidates += list(d.glob("*.md"))
    for p in sorted(candidates, key=lambda x: x.stat().st_mtime if x.exists() else 0, reverse=True):
        txt = private_wiki.read_text(p)
        head = txt[:2400]
        name = p.name
        if any(k in (name + head) for k in ["早盘", "盘前", "新闻", "消息", "公告", today()]):
            out.append({"文件": str(p.relative_to(base)).replace("\\", "/"), "标题": name[:80], "摘要": re.sub(r"\s+", " ", head)[:500]})
        if len(out) >= limit:
            break
    return out


def _news_hits_for(row: Dict[str, Any], notes: List[Dict[str, Any]]) -> List[str]:
    keys = [str(row.get("代码") or ""), str(row.get("名称") or ""), str(row.get("题材") or "")]
    keys = [k for k in keys if k and k != "-" and k != "待确认"]
    hits = []
    for n in notes:
        blob = (str(n.get("标题") or "") + " " + str(n.get("摘要") or ""))
        if any(k and k in blob for k in keys):
            hits.append(str(n.get("标题") or n.get("文件") or "早盘资料")[:80])
        if len(hits) >= 3:
            break
    return hits


def _stage_name(stage: str) -> str:
    s = str(stage or "0927")
    if s in ("pre", "pre_news", "0850"):
        return "早盘新闻补充过滤"
    if s in ("0935", "open", "open_confirm"):
        return "9:35开盘确认"
    return "9:27竞价验证"


def _validate_one(row: Dict[str, Any], market: Dict[str, Any] | None, state: Dict[str, Any], notes: List[Dict[str, Any]], stage: str) -> Dict[str, Any]:
    r = dict(row)
    m = market or {}
    chg = _num(m.get("change_pct") if m else r.get("涨跌幅"), 0.0)
    amount = _money_yuan(m.get("amount") or m.get("成交额") or r.get("成交额"))
    right = _num(m.get("right_side_score") if m else r.get("右侧评分"), 0.0)
    risk_flag = str(m.get("risk_flag") or r.get("风险") or r.get("风险扣分") or "")
    theme = str(r.get("题材") or m.get("theme_cn") or m.get("theme") or "")
    name = str(r.get("名称") or m.get("name") or "")
    code = str(r.get("代码") or m.get("code") or "")
    score = _num(r.get("过滤后评分") or r.get("观察评分"), 50.0)
    reason: List[str] = []
    bad: List[str] = []
    if not m:
        score -= 8
        bad.append("当前行情快照未匹配，需人工确认")
    else:
        if chg >= 5:
            score += 15; reason.append("竞价/早盘明显超预期")
        elif chg >= 2:
            score += 8; reason.append("高开或早盘主动反馈")
        elif chg <= -4:
            score -= 22; bad.append("低开/早盘显著低于预期")
        elif chg <= -1.5:
            score -= 10; bad.append("早盘反馈偏弱")
        if amount >= 1_000_000_000:
            score += 10; reason.append("成交额达到核心级别")
        elif amount >= 300_000_000:
            score += 5; reason.append("成交额具备观察量")
        elif amount and amount < 50_000_000:
            score -= 7; bad.append("量能不足")
        if right >= 78:
            score += 10; reason.append("右侧评分强")
        elif right >= 65:
            score += 5; reason.append("右侧结构尚可")
        elif right and right < 45:
            score -= 12; bad.append("右侧结构不达标")
    buckets = state.get("theme_buckets") or []
    top_themes = [str(x.get("题材") or "") for x in buckets[:5]]
    if theme and any(theme in t or t in theme for t in top_themes if t):
        score += 8; reason.append("题材处于主桶/前排")
    risk_score = _num((state.get("market_metrics") or {}).get("risk_score"), 0)
    if risk_score >= 70:
        score -= 8; bad.append("市场风险分高，晋级降权")
    gm = state.get("global_macro") or {}
    gms = gm.get("summary") or {}
    gm_level = str(gms.get("level") or "")
    gm_themes = [str(x) for x in (gm.get("affected_theme_hint") or [])]
    citi_count = int(gms.get("citi_count") or 0)
    if gm_level == "红灯":
        score -= 10; bad.append("全球宏观红灯，追高和打板降权")
    elif gm_level == "黄灯":
        score -= 5; bad.append("全球宏观黄灯，提高承接要求")
    if theme and any(theme in x or x in theme for x in gm_themes if x):
        score += 3; reason.append("全球宏观/美股映射命中题材")
    if citi_count and theme and any(theme in str(x.get("影响题材") or "") for x in (((gm.get("broker_views") or {}).get("citi_rows") or [])[:20])):
        score += 4; reason.append("花旗/Citi观点命中题材，但仍需市场验证")
    if any(k in risk_flag for k in ["过热", "不追", "退潮", "A杀", "高危"]):
        score -= 10; bad.append("风险标签提示不可追高/需降级")
    news_hits = _news_hits_for(r, notes)
    if news_hits:
        score += 4; reason.append("早盘新增资料命中")
    # Decide stage result. This is observation-gating, not trade instruction.
    score = max(0, min(100, round(score, 1)))
    if score >= 88 and not any("低开" in x for x in bad):
        status = "晋级观察"
        action = "进入9:30-9:35开盘确认；只看计划内触发，不追无承接高开。"
    elif score >= 72:
        status = "保持观察"
        action = "保留在盘中观察池，等待板块/中军/个股右侧确认。"
    elif score >= 55:
        status = "降级观察"
        action = "不作为第一优先级；除非主桶回流且个股重新转强。"
    else:
        status = "淘汰/暂缓"
        action = "今日先移出盘中重点，避免幻想交易。"
    if any(k in risk_flag for k in ["过热", "不追"]):
        if status == "晋级观察":
            status = "需人工确认"
        action = "高开/过热只允许观察承接，不做无计划追高。"
    if str(stage) in ("0935", "open", "open_confirm") and chg < 0:
        if status in ("晋级观察", "保持观察"):
            status = "降级观察"
            action = "开盘确认阶段转弱，等二次转强再说。"
    return {
        "代码": code,
        "名称": name,
        "题材": theme,
        "昨晚等级": r.get("AI过滤等级") or r.get("观察等级") or "-",
        "早盘验证": status,
        "验证评分": score,
        "涨跌幅": data_store.pct(chg),
        "成交额": data_store.money(amount),
        "右侧评分": right or "-",
        "市场反馈": "；".join(reason) or "待确认",
        "风险/证伪": "；".join(bad) or "未触发明显证伪",
        "早盘新闻命中": "；".join(news_hits) or "-",
        "验证条件": r.get("验证条件") or "看主桶、竞价、承接和右侧确认",
        "证伪条件": r.get("证伪条件") or "低于预期、主桶退潮、放量回落或承接失败",
        "盘中动作": action,
        "安全": "仅观察验证，不自动买卖",
    }


def _ai_prompt(packet: Dict[str, Any]) -> str:
    data = json.dumps(packet, ensure_ascii=False, separators=(",", ":"))[:22000]
    return (
        "你是A股右侧/龙头/极短风格的早盘验证助手。只做观察晋级/降级，不给买卖指令。"
        "请基于昨晚计划、早盘新闻、市场快照，在9:27竞价或9:35开盘确认阶段给出晋级/保持/降级/淘汰。"
        "只输出JSON，不要Markdown。格式："
        "{\"summary_cn\":\"...\",\"items\":[{\"code\":\"000001\",\"morning_status\":\"晋级观察/保持观察/降级观察/淘汰/需人工确认\",\"ai_reason\":\"...\",\"intraday_watch\":\"...\",\"invalidation\":\"...\"}]}。"
        "原则：竞价强不等于买点；必须等承接和主桶；高开过热要防兑现；传闻只作线索。\n证据包：" + data
    )


def _extract_json(text: str) -> Dict[str, Any] | None:
    if not text:
        return None
    s = re.sub(r"^```(?:json)?", "", text.strip()).strip()
    s = re.sub(r"```$", "", s).strip()
    i, j = s.find("{"), s.rfind("}")
    if i >= 0 and j > i:
        try:
            obj = json.loads(s[i:j+1])
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
    return None


def _run_ai(root: Path, packet: Dict[str, Any], enabled: bool) -> Dict[str, Any]:
    if not enabled:
        return {"enabled": False, "ok": False, "message_cn": "省Token模式：未调用AI，只用规则+市场快照验证。"}
    try:
        from .ai_review import call_external_ai
        res = call_external_ai(root, _ai_prompt(packet))
        parsed = _extract_json(str(res.get("text") or "")) if res.get("ok") else None
        return {"enabled": True, "ok": bool(parsed), "provider": res.get("provider"), "model": res.get("model"), "parsed": parsed, "raw_text": (res.get("text") or "")[:6000], "message_cn": "AI早盘验证完成。" if parsed else (res.get("message_cn") or "AI未返回可解析JSON，已保留规则结果。")}
    except Exception as exc:
        return {"enabled": True, "ok": False, "error": f"{type(exc).__name__}: {exc}", "message_cn": "AI早盘验证失败，已使用规则结果。"}


def run(root: Path, market_rows: List[Dict[str, Any]] | None = None, state: Dict[str, Any] | None = None, *, stage: str = "0927", use_ai: bool = False, crawl: bool = False, refresh: bool = False) -> Dict[str, Any]:
    if refresh:
        try:
            data_store.refresh_market_snapshot(root)
        except Exception:
            pass
    if market_rows is None:
        market_rows, _ = data_store.read_market_rows(root)
    state = state or {}
    if not state.get("global_macro"):
        try:
            state["global_macro"] = global_macro.suite(root, market_rows, state)
        except Exception:
            state["global_macro"] = {}
    cand_pack = _candidate_rows(root, market_rows, state, use_latest=True)
    notes = _recent_early_notes(root, limit=24)
    by_code, by_name = _market_maps(market_rows or [])
    validated = []
    for row in cand_pack.get("candidates") or []:
        code = str(row.get("代码") or "").strip()
        name = str(row.get("名称") or "").strip()
        market = by_code.get(code) if code else by_name.get(name)
        validated.append(_validate_one(row, market, state, notes, stage))
    # AI only sees compact top candidates after rule pass.
    compact = sorted(validated, key=lambda x: _num(x.get("验证评分"), 0), reverse=True)[:18]
    packet = {
        "stage": _stage_name(stage),
        "generated_at": now_iso(),
        "trade_date": today(),
        "market_metrics": state.get("market_metrics") or {},
        "theme_buckets": (state.get("theme_buckets") or [])[:8],
        "global_macro": state.get("global_macro") or {},
        "early_notes": notes[:8],
        "rule_validated_top": compact,
        "safety_cn": "只输出观察晋级，不输出买卖指令。",
    }
    ai_res = _run_ai(root, packet, use_ai)
    overrides: Dict[str, Dict[str, Any]] = {}
    if ai_res.get("ok") and isinstance((ai_res.get("parsed") or {}).get("items"), list):
        for item in (ai_res.get("parsed") or {}).get("items") or []:
            if not isinstance(item, dict):
                continue
            key = str(item.get("code") or "").strip()
            if key:
                overrides[key] = item
    for row in validated:
        ov = overrides.get(str(row.get("代码") or ""))
        if ov:
            row["早盘验证"] = str(ov.get("morning_status") or row.get("早盘验证"))[:30]
            row["AI解释"] = str(ov.get("ai_reason") or "")[:240]
            if ov.get("intraday_watch"):
                row["盘中动作"] = str(ov.get("intraday_watch"))[:240]
            if ov.get("invalidation"):
                row["证伪条件"] = str(ov.get("invalidation"))[:240]
        else:
            row["AI解释"] = "规则验证"
    def filt(key: str) -> List[Dict[str, Any]]:
        return [x for x in validated if key in str(x.get("早盘验证") or "")]
    promoted = filt("晋级")
    keep = filt("保持")
    downgrade = filt("降级")
    eliminated = [x for x in validated if "淘汰" in str(x.get("早盘验证") or "") or "暂缓" in str(x.get("早盘验证") or "")]
    manual = filt("人工")
    out = {
        "ok": True,
        "version": VERSION,
        "build": "R9_MORNING_VALIDATOR_GLOBAL_MACRO_CITI",
        "stage": str(stage),
        "stage_cn": _stage_name(stage),
        "trade_date": today(),
        "generated_at": now_iso(),
        "summary": {
            "candidates": len(validated),
            "promoted": len(promoted),
            "keep": len(keep),
            "downgrade": len(downgrade),
            "eliminated": len(eliminated),
            "manual_check": len(manual),
            "early_news": len(notes),
            "ai_ok": bool(ai_res.get("ok")),
            "global_macro_level": ((state.get("global_macro") or {}).get("summary") or {}).get("level") or "-",
            "citi_count": ((state.get("global_macro") or {}).get("summary") or {}).get("citi_count") or 0,
        },
        "promoted_rows": sorted(promoted, key=lambda x: _num(x.get("验证评分"), 0), reverse=True)[:30],
        "keep_rows": sorted(keep, key=lambda x: _num(x.get("验证评分"), 0), reverse=True)[:50],
        "downgrade_rows": sorted(downgrade, key=lambda x: _num(x.get("验证评分"), 0), reverse=True)[:50],
        "manual_rows": sorted(manual, key=lambda x: _num(x.get("验证评分"), 0), reverse=True)[:30],
        "eliminated_rows": sorted(eliminated, key=lambda x: _num(x.get("验证评分"), 0), reverse=True)[:80],
        "all_rows": sorted(validated, key=lambda x: _num(x.get("验证评分"), 0), reverse=True)[:120],
        "early_news_rows": notes,
        "ai_result": ai_res,
        "global_macro": state.get("global_macro") or {},
        "policy_cn": "R9早盘验证器：昨晚计划不等于今天可做；9:27只晋级观察，9:35再确认承接。全球宏观/花旗观点只调整门禁和观察权重，AI只解释验证，不输出买卖指令。",
        "workflow_cn": ["盘后AI过滤生成计划", "早盘新闻低成本入库", "9:27竞价验证", "9:35开盘确认", "盘中只盯晋级/保持名单"],
        "safety_cn": "不连接券商、不自动下单、不读取账户；只做观察名单晋级/降级和风控。",
    }
    save_dir = root / "data" / "morning_validation"
    _write_json(save_dir / "latest.json", out)
    _write_json(save_dir / f"{today()}_{stage}.json", out)
    # Write a markdown report into private wiki so TRW can search it after report sync / file refresh.
    try:
        base = private_wiki.wiki_root(root)
        md = [f"# {today()} {_stage_name(stage)}", "", out["policy_cn"], "", "## 晋级观察", ""]
        for i, r in enumerate(out["promoted_rows"][:20], 1):
            md.append(f"{i}. {r.get('代码')} {r.get('名称')}｜{r.get('题材')}｜评分{r.get('验证评分')}｜{r.get('市场反馈')}｜证伪：{r.get('证伪条件')}")
        md += ["", "## 降级/淘汰", ""]
        for i, r in enumerate((out["downgrade_rows"] + out["eliminated_rows"])[:30], 1):
            md.append(f"{i}. {r.get('代码')} {r.get('名称')}｜{r.get('早盘验证')}｜{r.get('风险/证伪')}｜动作：{r.get('盘中动作')}")
        report_path = base / "wiki" / "复盘" / f"{today()}_{str(stage)}_R9早盘验证.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("\n".join(md), encoding="utf-8")
        out["wiki_report"] = str(report_path.relative_to(base)).replace("\\", "/")
    except Exception:
        pass
    return out


def suite(root: Path, market_rows: List[Dict[str, Any]] | None = None, state: Dict[str, Any] | None = None) -> Dict[str, Any]:
    latest = _read_json(root / "data" / "morning_validation" / "latest.json", {})
    notes = _recent_early_notes(root, limit=24)
    if not latest.get("ok"):
        if market_rows is None:
            market_rows, _ = data_store.read_market_rows(root)
        latest = run(root, market_rows, state or {}, stage="preview", use_ai=False, crawl=False, refresh=False)
    latest = dict(latest)
    latest["early_news_rows"] = notes
    latest["task_scripts_cn"] = [
        "INSTALL_R9_MORNING_VALIDATOR_TASKS_ASCII.bat：安装工作日9:27/9:35验证任务",
        "UNINSTALL_R9_MORNING_VALIDATOR_TASKS_ASCII.bat：卸载任务",
        "RUN_R9_MORNING_VALIDATION_NOW_ASCII.bat：手动运行一次验证",
    ]
    return latest


def ingest_early_news(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(payload or {})
    payload.setdefault("source_type", "早盘资料")
    title = str(payload.get("title") or "").strip()
    if "早盘" not in title and "盘前" not in title:
        payload["title"] = (today() + " 早盘资料 " + (title or "手动输入"))[:80]
    payload.setdefault("tags", "早盘 新闻 盘前 R9早盘验证")
    res = private_wiki.ingest_note(root, payload)
    res["r9_next_action_cn"] = "已入库。可点‘早盘新闻轻过滤’或9:27竞价验证；AI只读摘要，省Token。"
    return res
