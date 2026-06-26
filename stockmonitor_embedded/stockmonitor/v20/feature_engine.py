# -*- coding: utf-8 -*-
"""V20 feature, risk and professional strategy engine."""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .data_store import money, num, pct, read_json, today_str
from .alpha_playbook import build_alpha_playbook, daily_report_suite

VERSION = "V20.2.12"


def row_brief(r: Dict[str, Any], rank: int | None = None) -> Dict[str, Any]:
    return {
        "排名": rank if rank is not None else "-",
        "代码": str(r.get("code") or ""),
        "名称": str(r.get("name") or ""),
        "题材": str(r.get("theme_cn") or r.get("theme") or "-"),
        "现价": r.get("price", "-"),
        "涨跌幅": pct(r.get("change_pct")),
        "成交额": money(r.get("amount")),
        "换手率": f"{num(r.get('turnover_rate')):.2f}%",
        "评分": round(num(r.get("right_side_score") or r.get("rank_score")), 2),
        "策略": r.get("strategy_level") or "观察",
        "风险": r.get("risk_flag") or "观察",
        "状态": "快照派生/需资金与公告确认",
    }


def market_metrics(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = max(1, len(rows))
    up = sum(1 for r in rows if num(r.get("change_pct")) > 0)
    down = sum(1 for r in rows if num(r.get("change_pct")) < 0)
    flat = len(rows) - up - down
    strong = [r for r in rows if num(r.get("change_pct")) >= 5]
    weak = [r for r in rows if num(r.get("change_pct")) <= -5]
    limit_up = [r for r in rows if num(r.get("change_pct")) >= 9.75]
    limit_down = [r for r in rows if num(r.get("change_pct")) <= -9.75]
    akill = [r for r in rows if num(r.get("change_pct")) <= -7]
    amount_total = sum(max(0, num(r.get("amount"))) for r in rows)
    amount_1e8 = amount_total / 1e8
    breadth = up / n
    limit_factor = min(18, len(limit_up) * 0.18)
    strong_factor = min(18, len(strong) * 0.04)
    weak_penalty = min(28, len(weak) * 0.055 + len(akill) * 0.22 + len(limit_down) * 0.5)
    volume_factor = max(-8, min(12, (amount_1e8 - 7000) / 500))
    temperature = int(max(0, min(100, 20 + breadth * 58 + limit_factor + strong_factor + volume_factor - weak_penalty)))
    risk = int(max(0, min(100, (1 - breadth) * 42 + len(akill) * 0.65 + len(limit_down) * 1.5 + max(0, 45 - temperature) * 0.45)))
    if temperature >= 75 and risk < 55:
        regime = "主线发酵/强势"
        stance = "右侧核心观察，后排谨慎"
        position_cap = "40%-60%观察仓上限"
    elif temperature >= 55:
        regime = "结构性轮动"
        stance = "只做确认，不追高"
        position_cap = "25%-40%观察仓上限"
    elif temperature >= 35:
        regime = "弱修复/混沌"
        stance = "降低频率，等待主桶确认"
        position_cap = "10%-25%观察仓上限"
    else:
        regime = "退潮/防守"
        stance = "防守优先，禁止追高"
        position_cap = "0%-15%观察仓上限"
    return {
        "version": VERSION,
        "count": len(rows),
        "up": up,
        "down": down,
        "flat": flat,
        "breadth": round(breadth, 4),
        "breadth_text": f"{breadth*100:.1f}%",
        "strong_count": len(strong),
        "weak_count": len(weak),
        "limit_up_est": len(limit_up),
        "limit_down_est": len(limit_down),
        "akill_count": len(akill),
        "amount_total": amount_total,
        "amount_total_text": money(amount_total),
        "temperature": temperature,
        "risk_score": risk,
        "regime_cn": regime,
        "stance_cn": stance,
        "position_cap_cn": position_cap,
    }


def theme_buckets(rows: List[Dict[str, Any]], limit: int = 30) -> List[Dict[str, Any]]:
    groups: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"rows": [], "amount": 0.0, "score_sum": 0.0, "up": 0, "strong": 0, "weak": 0, "limit_up": 0})
    for r in rows:
        th = str(r.get("theme_cn") or r.get("theme") or r.get("board") or "待确认")
        g = groups[th]
        g["rows"].append(r)
        amt = max(0, num(r.get("amount")))
        p = num(r.get("change_pct"))
        g["amount"] += amt
        g["score_sum"] += p + min(10, amt / 1e9)
        g["up"] += 1 if p > 0 else 0
        g["strong"] += 1 if p >= 5 else 0
        g["weak"] += 1 if p <= -5 else 0
        g["limit_up"] += 1 if p >= 9.75 else 0
    out: List[Dict[str, Any]] = []
    for th, g in groups.items():
        sample = len(g["rows"])
        if sample <= 0:
            continue
        avg_pct = sum(num(r.get("change_pct")) for r in g["rows"]) / sample
        breadth = g["up"] / max(1, sample)
        concentration = min(100, g["amount"] / 1e8 / max(1, sample))
        water = int(max(0, min(100, 28 + avg_pct * 4.5 + breadth * 26 + min(20, g["strong"] * 1.1) + min(18, g["limit_up"] * 2.0) + min(12, concentration / 3) - min(20, g["weak"] * 1.2))))
        if water >= 75:
            bucket = "主桶"
        elif water >= 60:
            bucket = "副桶"
        elif water >= 48:
            bucket = "脉冲桶"
        elif water >= 35:
            bucket = "潜伏桶"
        else:
            bucket = "退潮桶"
        leader_rows = sorted(g["rows"], key=lambda r: (num(r.get("change_pct")), num(r.get("amount"))), reverse=True)[:5]
        out.append({
            "题材": th,
            "桶位": bucket,
            "水位": water,
            "样本数": sample,
            "上涨数": g["up"],
            "强势数": g["strong"],
            "弱势数": g["weak"],
            "涨停估算": g["limit_up"],
            "平均涨跌": f"{avg_pct:.2f}%",
            "成交额": money(g["amount"]),
            "扩散率": f"{breadth*100:.1f}%",
            "代表标的": "、".join(str(x.get("name")) for x in leader_rows[:3]),
            "处理": "核心右侧观察" if bucket == "主桶" else ("等待确认" if bucket in ("副桶", "脉冲桶") else "降低权重"),
            "is_proxy": True,
        })
    out.sort(key=lambda x: (int(x.get("水位") or 0), int(x.get("样本数") or 0)), reverse=True)
    for i, x in enumerate(out[:limit], 1):
        x["排名"] = i
    return out[:limit]


def read_jsonl(path: Path, limit: int = 300) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        if not path.exists():
            return out
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    out.append(obj)
            except Exception:
                continue
            if len(out) >= limit:
                break
    except Exception:
        pass
    return out


def items(obj: Any) -> List[Dict[str, Any]]:
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in ("items", "rows", "data", "list", "top_inflow", "top_outflow"):
            v = obj.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def latest_finflow(root: Path) -> Dict[str, Any]:
    base = root / "data" / "concept_flow"
    files: List[Path] = []
    if base.exists():
        for pat in ("*/1500.final.json", "*/latest.json", "*/latest.public_auto.json", "*.json"):
            files.extend(base.glob(pat))
    files = sorted(set(files), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    if not files:
        return {"ok": False, "source_type": "missing", "path": "", "top_inflow": [], "top_outflow": []}
    obj = read_json(files[0], {}) or {}
    if not isinstance(obj, dict):
        obj = {}
    inflow: List[Dict[str, Any]] = []
    outflow: List[Dict[str, Any]] = []
    for k in ("top_inflow", "inflow", "净流入Top", "topInflow"):
        if isinstance(obj.get(k), list):
            inflow = [x for x in obj.get(k) if isinstance(x, dict)]
            break
    for k in ("top_outflow", "outflow", "净流出Top", "topOutflow"):
        if isinstance(obj.get(k), list):
            outflow = [x for x in obj.get(k) if isinstance(x, dict)]
            break
    obj.update({"ok": bool(inflow or outflow), "path": str(files[0]), "top_inflow": inflow, "top_outflow": outflow})
    return obj


def source_data(root: Path) -> Dict[str, Any]:
    ds = root / "data_sources"
    return {
        "finflow": latest_finflow(root),
        "risk_events": read_jsonl(ds / "risk_events.auto.jsonl", 200) + read_jsonl(ds / "risk_events.jsonl", 200),
        "dragon_tiger": read_json(ds / "dragon_tiger.auto.json", {}) or read_json(ds / "dragon_tiger.json", {}) or {},
        "etf_margin": read_json(ds / "etf_margin.auto.json", {}) or read_json(ds / "etf_margin.json", {}) or {},
        "external_linkage": read_json(ds / "external_linkage.auto.json", {}) or read_json(ds / "external_linkage.json", {}) or {},
        "futures_materials": read_json(ds / "futures_materials.auto.json", {}) or read_json(ds / "futures_materials.json", {}) or {},
        "microstructure": read_json(ds / "microstructure.auto.json", {}) or read_json(ds / "microstructure.json", {}) or {},
    }


def source_health(root: Path) -> Dict[str, Any]:
    data = source_data(root)
    rows = []
    mapping = [
        ("finflow", "概念/行业资金流", data.get("finflow"), len((data.get("finflow") or {}).get("top_inflow") or []) + len((data.get("finflow") or {}).get("top_outflow") or []), "data/concept_flow/YYYY-MM-DD/latest.json"),
        ("risk_events", "公告/减持/解禁/监管", data.get("risk_events"), len(data.get("risk_events") or []), "data_sources/risk_events.auto.jsonl"),
        ("dragon_tiger", "龙虎榜/席位", data.get("dragon_tiger"), len(items(data.get("dragon_tiger"))), "data_sources/dragon_tiger.auto.json"),
        ("etf_margin", "ETF/两融/宽基", data.get("etf_margin"), len(items(data.get("etf_margin"))), "data_sources/etf_margin.auto.json"),
        ("external_linkage", "A50/港股/汇率/外盘", data.get("external_linkage"), len(items(data.get("external_linkage"))), "data_sources/external_linkage.auto.json"),
        ("futures_materials", "期货/材料/产业链", data.get("futures_materials"), len(items(data.get("futures_materials"))), "data_sources/futures_materials.auto.json"),
        ("microstructure", "非Level2微结构代理", data.get("microstructure"), len(items(data.get("microstructure"))), "data_sources/microstructure.auto.json"),
    ]
    for key, name, obj, cnt, path in mapping:
        rows.append({
            "key": key,
            "数据源": name,
            "状态": "真实/公开源已接入" if cnt > 0 else "待采集/待验证",
            "数量": cnt,
            "路径": path,
            "是否Level2": "否",
            "参与决策": "是，带新鲜度权重" if cnt > 0 else "否，仅显示待采集",
            "说明": "失败不阻塞首页；代理数据必须明确标注" if cnt == 0 else "使用本地最新公开采集文件",
        })
    return {"version": VERSION, "rows": rows, "all_counts": {r["key"]: r["数量"] for r in rows}, "no_level2": True, "no_broker": True}


def concept_flow(root: Path, rows: List[Dict[str, Any]], buckets: List[Dict[str, Any]]) -> Dict[str, Any]:
    fin = latest_finflow(root)
    if fin.get("ok"):
        inflow = []
        outflow = []
        for i, x in enumerate(fin.get("top_inflow") or [], 1):
            inflow.append({"排名": i, "概念": x.get("concept") or x.get("题材") or x.get("name") or x.get("concept_code") or "-", "净流入": x.get("net_inflow_text") or money(x.get("net_inflow")), "涨跌幅": pct(x.get("change_pct")), "来源": fin.get("source") or "public_auto", "状态": "真实公开资金流"})
        for i, x in enumerate(fin.get("top_outflow") or [], 1):
            outflow.append({"排名": i, "概念": x.get("concept") or x.get("题材") or x.get("name") or x.get("concept_code") or "-", "净流出": x.get("net_inflow_text") or money(x.get("net_inflow")), "涨跌幅": pct(x.get("change_pct")), "来源": fin.get("source") or "public_auto", "状态": "真实公开资金流"})
        source_type = "public_auto_finflow"
        note = "已读取公开概念/行业资金流切片。"
    else:
        inflow = [{"排名": i, "概念": b.get("题材"), "净流入": "快照代理", "涨跌幅": b.get("平均涨跌"), "来源": "沪深A快照代理", "状态": "非真实资金流"} for i, b in enumerate(buckets[:10], 1)]
        outflow = [{"排名": i, "概念": b.get("题材"), "净流出": "快照代理", "涨跌幅": b.get("平均涨跌"), "来源": "沪深A快照代理", "状态": "非真实资金流"} for i, b in enumerate(list(reversed(buckets[-10:])), 1)]
        source_type = "snapshot_proxy"
        note = "未找到真实FinFlow切片，使用快照代理；不可当作主力净流入。"
    return {
        "version": VERSION,
        "source_type": source_type,
        "note_cn": note,
        "top_inflow": inflow,
        "top_outflow": outflow,
        "flow_rows": [{"题材": x.get("概念"), "资金状态": x.get("状态"), "解读": "连续切片优先；单次快照只做观察", "次日验证": "竞价/中军/扩散/公告"} for x in inflow[:20]],
    }


def risk_gates(metrics: Dict[str, Any], buckets: List[Dict[str, Any]], src: Dict[str, Any]) -> List[Dict[str, Any]]:
    risk_events_count = len(src.get("risk_events") or [])
    dt_count = len(items(src.get("dragon_tiger")))
    ext_count = len(items(src.get("external_linkage")))
    fut_count = len(items(src.get("futures_materials")))
    top_water = int((buckets[0].get("水位") if buckets else 0) or 0)
    gates = [
        {"闸门": "市场温度", "状态": metrics.get("regime_cn"), "分数": metrics.get("temperature"), "结论": metrics.get("stance_cn")},
        {"闸门": "亏钱效应", "状态": "高" if metrics.get("akill_count", 0) > 80 else "可控", "分数": metrics.get("risk_score"), "结论": "A杀样本多则减仓/不追高"},
        {"闸门": "主桶水位", "状态": "强" if top_water >= 75 else ("中" if top_water >= 55 else "弱"), "分数": top_water, "结论": "主桶强才允许右侧核心观察"},
        {"闸门": "公告风险", "状态": "有公开事件" if risk_events_count else "待采集", "分数": risk_events_count, "结论": "减持/解禁/监管/澄清优先降权"},
        {"闸门": "龙虎榜/席位", "状态": "有公开席位" if dt_count else "待采集", "分数": dt_count, "结论": "席位只做证据，不单独作为买点"},
        {"闸门": "外盘/汇率/A50", "状态": "已接入" if ext_count else "待采集", "分数": ext_count, "结论": "盘前过滤风险偏好"},
        {"闸门": "材料/期货", "状态": "已接入" if fut_count else "待采集", "分数": fut_count, "结论": "产业链价格验证周期方向"},
    ]
    return gates


def resonance_score(metrics: Dict[str, Any], buckets: List[Dict[str, Any]], src: Dict[str, Any]) -> Dict[str, Any]:
    macro = 5  # placeholder unless external macro sources are added
    external = min(10, len(items(src.get("external_linkage"))) * 2)
    volume = max(0, min(15, (num(metrics.get("amount_total")) / 1e8 - 6000) / 250))
    sentiment = max(0, min(15, num(metrics.get("temperature")) * 0.15))
    main_bucket = max(0, min(20, (num(buckets[0].get("水位")) if buckets else 0) * 0.20))
    industry = min(10, len(items(src.get("futures_materials"))) * 1.2)
    evidence = min(10, len(src.get("risk_events") or []) * 0.25 + len(items(src.get("dragon_tiger"))) * 0.1 + len(items(src.get("etf_margin"))) * 0.1)
    risk_penalty = min(35, num(metrics.get("risk_score")) * 0.28 + max(0, num(metrics.get("akill_count")) - 60) * 0.04)
    total = int(max(0, min(100, macro + external + volume + sentiment + main_bucket + industry + evidence + 30 - risk_penalty)))
    if total >= 80:
        regime = "强共振"
        action = "只看核心右侧，严禁后排追涨"
    elif total >= 65:
        regime = "中强共振"
        action = "小仓试错/等待二次确认"
    elif total >= 50:
        regime = "轮动共振"
        action = "快进快出，只做确认"
    elif total >= 35:
        regime = "弱共振"
        action = "降低频率，等待主桶"
    else:
        regime = "风险/退潮"
        action = "防守或空仓观察"
    return {
        "score": total,
        "regime_cn": regime,
        "action_cn": action,
        "components": [
            {"维度": "宏观流动性", "分数": round(macro, 2), "说明": "未接宏观源时为保守底分"},
            {"维度": "外盘/汇率/A50", "分数": round(external, 2), "说明": "公开外盘联动源数量"},
            {"维度": "A股量能", "分数": round(volume, 2), "说明": metrics.get("amount_total_text")},
            {"维度": "市场情绪", "分数": round(sentiment, 2), "说明": metrics.get("regime_cn")},
            {"维度": "主桶水位", "分数": round(main_bucket, 2), "说明": buckets[0].get("题材") if buckets else "待确认"},
            {"维度": "产业链/材料", "分数": round(industry, 2), "说明": "材料/期货公开源"},
            {"维度": "证据链", "分数": round(evidence, 2), "说明": "公告/龙虎榜/ETF两融"},
            {"维度": "风险惩罚", "分数": -round(risk_penalty, 2), "说明": "A杀/弱势/市场风险"},
        ],
    }


def industry_chain_suite(rows: List[Dict[str, Any]], src: Dict[str, Any], buckets: List[Dict[str, Any]]) -> Dict[str, Any]:
    chain_keywords = [
        ("AI算力", ["通信", "光模块", "服务器", "半导体", "软件"]),
        ("半导体国产替代", ["半导体", "芯片", "电子", "设备", "材料"]),
        ("机器人/智能制造", ["机械", "机器人", "自动化", "电机"]),
        ("新能源车链", ["汽车", "电池", "锂", "光伏", "储能"]),
        ("周期资源", ["煤炭", "有色", "钢铁", "化工", "石油"]),
        ("消费医药", ["食品", "医药", "医疗", "消费", "农业"]),
    ]
    out = []
    for name, kws in chain_keywords:
        matched = [r for r in rows if any(k in str(r.get("theme_cn") or r.get("name") or "") for k in kws)]
        if not matched:
            continue
        avg = sum(num(r.get("change_pct")) for r in matched) / max(1, len(matched))
        amt = sum(max(0, num(r.get("amount"))) for r in matched)
        strong = sum(1 for r in matched if num(r.get("change_pct")) >= 5)
        sample = sorted(matched, key=lambda r: (num(r.get("change_pct")), num(r.get("amount"))), reverse=True)[:5]
        score = int(max(0, min(100, 42 + avg * 6 + min(20, strong * 1.5) + min(18, amt / 1e10))))
        out.append({
            "产业链": name,
            "真实受益验证": "需公告/订单/产品收入占比确认",
            "样本数": len(matched),
            "平均涨跌": f"{avg:.2f}%",
            "强势样本": strong,
            "成交额": money(amt),
            "产业强度": score,
            "代表公司": "、".join(str(x.get("name")) for x in sample[:3]),
            "风险": "防蹭概念；公告证据不足则降权",
        })
    out.sort(key=lambda x: x.get("产业强度", 0), reverse=True)
    return {"rows": out, "futures_materials": items(src.get("futures_materials"))[:30], "note_cn": "产业链图谱为快照+公开材料源共振，真实受益度需要公告证据确认。"}


def strategy_suite(rows: List[Dict[str, Any]], metrics: Dict[str, Any], buckets: List[Dict[str, Any]], resonance: Dict[str, Any]) -> Dict[str, Any]:
    top = sorted(rows, key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)[:80]
    risk_rows = sorted(rows, key=lambda r: num(r.get("change_pct")))[:40]
    strategies = [
        {"策略": "市场状态过滤器", "状态": metrics.get("regime_cn"), "胜率提升逻辑": "只在温度/主桶/量能允许时出手", "当前动作": metrics.get("stance_cn"), "仓位上限": metrics.get("position_cap_cn")},
        {"策略": "主桶持续策略", "状态": buckets[0].get("题材") if buckets else "待确认", "胜率提升逻辑": "题材水位连续上升+中军确认", "当前动作": "看Top主桶与代表标的", "仓位上限": metrics.get("position_cap_cn")},
        {"策略": "题材轮动策略", "状态": "轮动监控", "胜率提升逻辑": "老主线退潮，新主线水位连续上升", "当前动作": "等待连续切片", "仓位上限": "小仓试错"},
        {"策略": "高位撤退策略", "状态": "风险分 " + str(metrics.get("risk_score")), "胜率提升逻辑": "高标负反馈/A杀扩散时自动降仓", "当前动作": "风险升高时只看不做", "仓位上限": "降至0%-20%"},
        {"策略": "公告证伪策略", "状态": "接入后启用", "胜率提升逻辑": "减持/解禁/监管/澄清优先级高于题材热度", "当前动作": "有风险公告则降权", "仓位上限": "风险票禁止主攻"},
        {"策略": "产业链价格映射", "状态": "接入材料源后启用", "胜率提升逻辑": "价格/库存/订单验证周期弹性", "当前动作": "只做证据增强", "仓位上限": "随共振分变化"},
        {"策略": "外盘A50汇率过滤", "状态": "盘前过滤", "胜率提升逻辑": "风险偏好不配合时降低追涨概率", "当前动作": "开盘前刷新外部联动", "仓位上限": "外部弱则降档"},
    ]
    return {
        "version": VERSION,
        "strategies": strategies,
        "right_side_candidates": [row_brief(r, i) for i, r in enumerate(top, 1)],
        "risk_samples": [row_brief(r, i) for i, r in enumerate(risk_rows, 1)],
        "gates": [
            {"闸门": "共振分", "阈值": ">=65", "当前": resonance.get("score"), "是否通过": resonance.get("score", 0) >= 65},
            {"闸门": "市场温度", "阈值": "40-80", "当前": metrics.get("temperature"), "是否通过": 40 <= metrics.get("temperature", 0) <= 80},
            {"闸门": "风险分", "阈值": "<=55", "当前": metrics.get("risk_score"), "是否通过": metrics.get("risk_score", 100) <= 55},
            {"闸门": "主桶水位", "阈值": ">=60", "当前": buckets[0].get("水位") if buckets else 0, "是否通过": bool(buckets and buckets[0].get("水位", 0) >= 60)},
            {"闸门": "量能", "阈值": "两市成交额代理>=7000亿", "当前": metrics.get("amount_total_text"), "是否通过": num(metrics.get("amount_total")) >= 7000e8},
            {"闸门": "A杀风险", "阈值": "<=80", "当前": metrics.get("akill_count"), "是否通过": metrics.get("akill_count", 0) <= 80},
        ],
        "backtest_status_cn": "当前包已建立信号/标签框架；历史切片不足时不伪造胜率。",
    }


def stock_pool_policy(rows: List[Dict[str, Any]], cache_meta: Dict[str, Any]) -> Dict[str, Any]:
    raw = int(cache_meta.get("raw_count") or len(rows) or 0)
    final = len(rows)
    removed = max(0, raw - final)
    boards: Dict[str, int] = defaultdict(int)
    for r in rows:
        boards[str(r.get("board") or "未知")] += 1
    return {
        "ok": True,
        "version": VERSION,
        "口径": "沪深A观察池：剔除ST/退市/北交所/异常代码，保留主板/创业板/科创板。",
        "原始行数": raw,
        "最终观察池": final,
        "剔除估算": removed,
        "唯一代码数": cache_meta.get("unique_code_count") or final,
        "缓存路径": cache_meta.get("path") or "",
        "缓存模式": cache_meta.get("cache_mode") or "known_path_no_recursive_scan",
        "分板块": [{"板块": k, "数量": v} for k, v in sorted(boards.items(), key=lambda x: x[1], reverse=True)],
        "说明": "不同版本股票数差异通常来自过滤口径；职业观察池宁可少纳入异常标的，也不把风险股混入策略判断。",
    }


def _file_age(path: Path) -> Dict[str, Any]:
    try:
        if path.exists() and path.is_file():
            age = max(0, int((datetime.now().timestamp() - path.stat().st_mtime)))
            return {"exists": True, "age_seconds": age, "mtime": datetime.fromtimestamp(path.stat().st_mtime).replace(microsecond=0).isoformat(), "size_kb": round(path.stat().st_size / 1024, 1), "path": str(path)}
    except Exception:
        pass
    return {"exists": False, "age_seconds": None, "mtime": "", "size_kb": 0, "path": str(path)}


def data_freshness(root: Path, cache_meta: Dict[str, Any], src: Dict[str, Any]) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    def add(name: str, kind: str, path: Any, count: int, real: bool, decision: bool, note: str) -> None:
        info = _file_age(Path(str(path))) if path else {"exists": False, "age_seconds": None, "mtime": "", "size_kb": 0, "path": ""}
        age = info.get("age_seconds")
        if not info.get("exists"):
            status = "待采集"
        elif age is not None and age <= 1800:
            status = "新鲜"
        elif age is not None and age <= 86400:
            status = "当日/近24小时"
        else:
            status = "较旧"
        rows.append({"数据": name, "类别": kind, "状态": status, "数量": count, "真实/代理": "真实公开源" if real else "快照代理/待验证", "参与决策": "是" if decision else "否", "更新时间": info.get("mtime") or "", "年龄秒": age if age is not None else "-", "路径": info.get("path") or "", "说明": note})
    add("沪深A快照", "行情", cache_meta.get("path"), int(cache_meta.get("unique_code_count") or 0), True, True, "首屏和策略基础数据；非Level-2。")
    fin = src.get("finflow") or {}
    add("概念/行业资金流", "资金", fin.get("path"), len((fin.get("top_inflow") or [])) + len((fin.get("top_outflow") or [])), bool(fin.get("ok")), bool(fin.get("ok")), "真实FinFlow/公开板块资金优先；缺失时仅快照代理。")
    ds = root / "data_sources"
    add("公告/风险事件", "证据", ds / "risk_events.auto.jsonl", len(src.get("risk_events") or []), bool(src.get("risk_events")), bool(src.get("risk_events")), "减持/解禁/监管/澄清/业绩雷。")
    add("龙虎榜/席位", "交易行为", ds / "dragon_tiger.auto.json", len(items(src.get("dragon_tiger"))), bool(items(src.get("dragon_tiger"))), True, "公开龙虎榜，只做证据增强。")
    add("ETF/两融/宽基", "机构/杠杆", ds / "etf_margin.auto.json", len(items(src.get("etf_margin"))), bool(items(src.get("etf_margin"))), True, "ETF和两融用于风格确认。")
    add("A50/港股/汇率/外盘", "外部联动", ds / "external_linkage.auto.json", len(items(src.get("external_linkage"))), bool(items(src.get("external_linkage"))), True, "盘前风险偏好过滤。")
    add("期货/材料/产业链", "产业验证", ds / "futures_materials.auto.json", len(items(src.get("futures_materials"))), bool(items(src.get("futures_materials"))), True, "材料价格和产业链逻辑验证。")
    return {"ok": True, "version": VERSION, "rows": rows, "real_source_count": sum(1 for r in rows if r.get("真实/代理") == "真实公开源" and r.get("数量", 0) not in (0, "0")), "decision_source_count": sum(1 for r in rows if r.get("参与决策") == "是"), "note_cn": "真实公开源优先；代理数据只参与观察，不单独触发买卖判断。"}


def proxy_real_matrix(flow: Dict[str, Any], src: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {"模块": "沪深A行情", "当前口径": "真实公开快照", "是否代理": "否", "动作": "可驱动驾驶舱/策略观察"},
        {"模块": "概念资金流", "当前口径": "真实切片" if flow.get("source_type") != "snapshot_proxy" else "快照代理", "是否代理": "否" if flow.get("source_type") != "snapshot_proxy" else "是", "动作": "代理时不得当作主力净流入"},
        {"模块": "公告证伪", "当前口径": "真实公开源" if src.get("risk_events") else "待采集", "是否代理": "否" if src.get("risk_events") else "是", "动作": "有风险公告优先降权"},
        {"模块": "龙虎榜", "当前口径": "真实公开源" if items(src.get("dragon_tiger")) else "待采集", "是否代理": "否" if items(src.get("dragon_tiger")) else "是", "动作": "只做证据增强"},
        {"模块": "ETF/两融", "当前口径": "真实公开源" if items(src.get("etf_margin")) else "待采集", "是否代理": "否" if items(src.get("etf_margin")) else "是", "动作": "用于机构/杠杆确认"},
        {"模块": "外盘/汇率", "当前口径": "真实公开源" if items(src.get("external_linkage")) else "待采集", "是否代理": "否" if items(src.get("external_linkage")) else "是", "动作": "盘前过滤"},
        {"模块": "期货材料", "当前口径": "真实公开源" if items(src.get("futures_materials")) else "待采集", "是否代理": "否" if items(src.get("futures_materials")) else "是", "动作": "产业逻辑验证"},
    ]


def battle_flow(metrics: Dict[str, Any], buckets: List[Dict[str, Any]], resonance: Dict[str, Any]) -> List[Dict[str, Any]]:
    main = buckets[0] if buckets else {}
    return [
        {"阶段": "盘前", "目标": "定方向/过滤风险", "系统看点": "外盘、汇率、公告、主桶延续", "当前建议": resonance.get("action_cn") or "等待数据"},
        {"阶段": "竞价", "目标": "验主线真伪", "系统看点": "核心股高开质量、昨日强势溢价", "当前建议": "不做一字后排，等承接"},
        {"阶段": "早盘", "目标": "确认主桶", "系统看点": str(main.get("题材") or "待确认") + " / 水位 " + str(main.get("水位") or 0), "当前建议": metrics.get("stance_cn")},
        {"阶段": "午盘", "目标": "复核扩散", "系统看点": "主桶扩散率、A杀数量、成交额", "当前建议": "扩散不足则降频"},
        {"阶段": "尾盘", "目标": "看回流/兑现", "系统看点": "资金回流、风险闸门", "当前建议": "高风险不隔夜"},
        {"阶段": "盘后", "目标": "归因与标签", "系统看点": "信号登记、1/3/5日回测标签", "当前建议": "登记信号，不用感觉复盘"},
    ]




def signal_history_summary(root: Path) -> Dict[str, Any]:
    path = root / "data" / "strategy" / "signals_v20.jsonl"
    rows = read_jsonl(path, 1000)
    recent = rows[-20:] if rows else []
    by_type: Dict[str, int] = defaultdict(int)
    pending = 0
    for r in rows:
        by_type[str(r.get("signal_type") or "unknown")] += 1
        if str(r.get("label_status") or "").startswith("pending"):
            pending += 1
    return {
        "version": VERSION,
        "path": str(path),
        "total_signals": len(rows),
        "pending_labels": pending,
        "labeled_signals": max(0, len(rows) - pending),
        "by_type": [{"信号类型": k, "数量": v} for k, v in sorted(by_type.items())],
        "recent": recent,
        "note_cn": "信号历史用于1/3/5日收益、最大回撤和失败原因回填；样本不足时不伪造胜率。",
    }


def crawler_success_summary(root: Path, sh: Dict[str, Any]) -> Dict[str, Any]:
    rows = sh.get("rows") or []
    total = len(rows)
    ready = sum(1 for r in rows if int(r.get("数量") or 0) > 0)
    return {
        "version": VERSION,
        "source_total": total,
        "ready_count": ready,
        "success_rate": round(ready / max(1, total) * 100, 2),
        "rows": [{"源": r.get("数据源"), "状态": r.get("状态"), "数量": r.get("数量"), "参与决策": r.get("参与决策")} for r in rows],
    }


def _percentile_rank(sorted_values: List[float], value: float) -> float:
    if not sorted_values:
        return 0.0
    lo, hi = 0, len(sorted_values)
    while lo < hi:
        mid = (lo + hi) // 2
        if sorted_values[mid] <= value:
            lo = mid + 1
        else:
            hi = mid
    return lo / max(1, len(sorted_values))


def kline_pro_suite(rows: List[Dict[str, Any]], limit: int = 100) -> Dict[str, Any]:
    """Professional K-line table restored as a first-class V20 module.

    It is based on public quote OHLC fields in the full-market snapshot.  Historical
    public K-lines are fetched only on demand through /api/kline-history, so the
    first screen stays fast.
    """
    amounts = sorted(max(0, num(r.get("amount"))) for r in rows)
    candidates: List[Dict[str, Any]] = []
    for r in rows:
        price = num(r.get("price"))
        op = num(r.get("open"))
        hi = num(r.get("high"))
        lo = num(r.get("low"))
        pre = num(r.get("pre_close"))
        pct_chg = num(r.get("change_pct"))
        amt = max(0, num(r.get("amount")))
        turnover = num(r.get("turnover_rate"))
        if price <= 0 and pre <= 0:
            continue
        base = pre if pre > 0 else price
        amp = (hi - lo) / max(0.0001, base) * 100 if hi > lo else 0.0
        loc = (price - lo) / max(0.0001, hi - lo) if hi > lo else 0.5
        loc = max(0.0, min(1.0, loc))
        gap = (op - base) / max(0.0001, base) * 100 if op > 0 else 0.0
        wr_proxy = -100.0 * (hi - price) / max(0.0001, hi - lo) if hi > lo else -50.0
        rsi_proxy = max(0.0, min(100.0, 50 + pct_chg * 3.2 + (loc - 0.5) * 24))
        typical = (hi + lo + base) / 3 if hi and lo and base else price
        cci_proxy = max(-300.0, min(300.0, (price - typical) / max(0.01, (hi - lo) / 2 if hi > lo else max(0.01, base * 0.01)) * 100))
        vol_pct = _percentile_rank(amounts, amt)
        vol_grade = "极强" if vol_pct >= 0.9 else ("强" if vol_pct >= 0.75 else ("中" if vol_pct >= 0.45 else "弱"))
        if pct_chg >= 9.5:
            structure = "涨停/过热"
            action = "不追后排，等分歧承接"
            risk = "过热"
        elif pct_chg <= -7:
            structure = "破位/A杀风险"
            action = "风险过滤"
            risk = "高"
        elif price >= hi * 0.985 and pct_chg > 0 and loc >= 0.75:
            structure = "近高收盘/右侧强"
            action = "右侧观察，次日看承接"
            risk = "中"
        elif pct_chg > 0 and loc <= 0.35 and amp >= 4:
            structure = "冲高回落"
            action = "等待再确认"
            risk = "中高"
        elif abs(pct_chg) <= 1.2 and amp <= 3 and vol_pct >= 0.55:
            structure = "窄幅放量蓄势"
            action = "观察突破方向"
            risk = "中"
        elif pct_chg > 0 and vol_pct >= 0.75:
            structure = "放量上行"
            action = "只看核心右侧"
            risk = "中"
        elif pct_chg < 0 and loc <= 0.35:
            structure = "低收偏弱"
            action = "降低权重"
            risk = "中高"
        else:
            structure = "震荡确认"
            action = "等待主桶/量能共振"
            risk = "中"
        score = max(0.0, min(100.0, num(r.get("right_side_score")) + (loc - 0.5) * 12 + (vol_pct - 0.5) * 10 - (12 if pct_chg >= 9.5 else 0) - (16 if pct_chg <= -7 else 0)))
        candidates.append({
            "排名": 0,
            "代码": str(r.get("code") or ""),
            "名称": str(r.get("name") or ""),
            "题材": str(r.get("theme_cn") or r.get("theme") or "-"),
            "现价": price,
            "涨跌幅": pct(pct_chg),
            "开盘": op,
            "最高": hi,
            "最低": lo,
            "昨收": pre,
            "振幅": f"{amp:.2f}%",
            "收盘位置": f"{loc*100:.1f}%",
            "缺口": f"{gap:.2f}%",
            "成交额": money(amt),
            "换手率": f"{turnover:.2f}%",
            "量能等级": vol_grade,
            "K线结构": structure,
            "K线评分": round(score, 2),
            "WR代理": f"{wr_proxy:.1f}",
            "RSI代理": f"{rsi_proxy:.1f}",
            "CCI代理": f"{cci_proxy:.1f}",
            "风险": risk,
            "操作纪律": action,
            "数据口径": "快照OHLC/非完整历史K线",
        })
    candidates.sort(key=lambda x: (float(x.get("K线评分") or 0), num(str(x.get("成交额") or "0").replace("亿", "00000000").replace("万", "0000"))), reverse=True)
    for i, x in enumerate(candidates[:limit], 1):
        x["排名"] = i
    strong = sum(1 for x in candidates if str(x.get("K线结构")) in ("近高收盘/右侧强", "放量上行", "窄幅放量蓄势"))
    hot = sum(1 for x in candidates if str(x.get("K线结构")) == "涨停/过热")
    weak = sum(1 for x in candidates if str(x.get("K线结构")) in ("破位/A杀风险", "低收偏弱"))
    gates = [
        {"闸门": "价格位置", "当前": f"右侧/蓄势样本 {strong}", "是否通过": "是" if strong >= 30 else "观察", "说明": "近高收盘、放量上行、窄幅蓄势越多，右侧环境越好。"},
        {"闸门": "过热过滤", "当前": f"过热样本 {hot}", "是否通过": "否" if hot >= 80 else "是", "说明": "涨停/过热过多时，后排追高胜率下降。"},
        {"闸门": "弱势扩散", "当前": f"弱势样本 {weak}", "是否通过": "否" if weak >= 160 else "是", "说明": "A杀和低收扩散时应降仓。"},
        {"闸门": "量价共振", "当前": "看量能等级+收盘位置", "是否通过": "观察", "说明": "快照只能判断当日量价，完整历史量能需点击拉取公开K线。"},
        {"闸门": "指标边界", "当前": "WR/RSI/CCI为快照代理", "是否通过": "观察", "说明": "代理指标不等于完整历史指标，不能单独做买卖依据。"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "source_type": "snapshot_ohlc_proxy_plus_on_demand_public_kline",
        "count": len(candidates),
        "right_side_count": strong,
        "overheat_count": hot,
        "weak_count": weak,
        "summary_cn": "专业K线表已恢复。首屏使用沪深A快照OHLC做轻量择时表；单只历史K线按需通过公开K线接口拉取，非Level-2。",
        "indicator_boundary_cn": "WR/RSI/CCI为快照代理指标；完整历史指标需以/api/kline-history返回的OHLC重新计算后确认。",
        "gates": gates,
        "candidates": candidates[:limit],
        "no_level2": True,
    }


def kline_timing_suite(rows: List[Dict[str, Any]], kline: Dict[str, Any], buckets: List[Dict[str, Any]], metrics: Dict[str, Any]) -> Dict[str, Any]:
    """Independent K-line timing page restored from the old professional workflow.

    The first-screen candidates are snapshot-OHLC derived.  It is intentionally
    separate from the professional K-line table so users can focus on timing
    gates rather than a wide quote table.
    """
    candidates = []
    for c in (kline.get("candidates") or []):
        try:
            score = num(c.get("K线评分"))
            risk = str(c.get("风险") or "")
            structure = str(c.get("K线结构") or "")
            if risk == "高" or "过热" in structure:
                continue
            timing_score = max(0, min(100, score + (8 if "右侧" in structure else 0) + (5 if "蓄势" in structure else 0)))
            candidates.append({
                "排名": 0,
                "代码": c.get("代码"),
                "名称": c.get("名称"),
                "题材": c.get("题材"),
                "择时结构": structure,
                "择时分": round(timing_score, 2),
                "收盘位置": c.get("收盘位置"),
                "量能等级": c.get("量能等级"),
                "WR代理": c.get("WR代理"),
                "RSI代理": c.get("RSI代理"),
                "CCI代理": c.get("CCI代理"),
                "验证条件": "次日竞价不弱 + 中军承接 + 主桶水位不下降",
                "纪律": c.get("操作纪律") or "只做右侧确认",
                "数据口径": "快照OHLC择时代理/需历史K线确认",
            })
        except Exception:
            continue
    candidates.sort(key=lambda x: num(x.get("择时分")), reverse=True)
    for i, x in enumerate(candidates[:80], 1):
        x["排名"] = i
    top_water = int((buckets[0].get("水位") if buckets else 0) or 0)
    gates = [
        {"闸门": "市场温度", "当前": metrics.get("temperature"), "是否通过": "是" if 40 <= int(metrics.get("temperature") or 0) <= 80 else "否", "说明": "温度过低不做，过热不追后排。"},
        {"闸门": "主桶水位", "当前": top_water, "是否通过": "是" if top_water >= 60 else "观察", "说明": "择时必须服从主桶，单股K线不能脱离题材水位。"},
        {"闸门": "右侧结构", "当前": len(candidates), "是否通过": "是" if len(candidates) >= 20 else "观察", "说明": "近高收盘/放量上行/蓄势样本越多，市场右侧质量越高。"},
        {"闸门": "过热过滤", "当前": kline.get("overheat_count"), "是否通过": "否" if int(kline.get("overheat_count") or 0) >= 80 else "是", "说明": "过热样本过多时只看核心，不接后排。"},
        {"闸门": "弱势扩散", "当前": kline.get("weak_count"), "是否通过": "否" if int(kline.get("weak_count") or 0) >= 160 else "是", "说明": "低收/A杀扩散时择时信号降权。"},
        {"闸门": "指标边界", "当前": "代理", "是否通过": "观察", "说明": "WR/RSI/CCI为快照代理，完整买卖点需拉取公开历史K线重算。"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "count": len(candidates),
        "gates": gates,
        "candidates": candidates[:80],
        "summary_cn": "K线择时已作为独立页面恢复；用于右侧结构初筛，不单独产生买卖指令。",
        "no_level2": True,
    }


def event_chan_suite(root: Path, rows: List[Dict[str, Any]], buckets: List[Dict[str, Any]], src: Dict[str, Any], kline: Dict[str, Any]) -> Dict[str, Any]:
    """Event-driven Chan-theory style intelligence page.

    Without full historical bars this module does not claim to compute strict
    Chan strokes/segments.  It restores the old page as a professional evidence
    and terminology workflow, and marks all structure signals as proxy until
    /api/kline-history is used for a specific stock.
    """
    risk_events = src.get("risk_events") or []
    terms = [
        {"术语": "笔", "解释": "相邻分型之间的最小趋势单元。", "系统口径": "首屏不直接计算；需历史K线确认。"},
        {"术语": "线段", "解释": "由若干笔构成的更高一级结构。", "系统口径": "用于复盘框架，不作实时买点。"},
        {"术语": "中枢", "解释": "价格重叠震荡区间，用于判断背驰/离开。", "系统口径": "需完整历史K线，快照只给收盘位置代理。"},
        {"术语": "一买/二买/三买", "解释": "不同级别确认后的右侧或左侧位置。", "系统口径": "本系统偏右侧，只使用二买/三买确认思想。"},
        {"术语": "背驰", "解释": "价格新高/新低但动能不足。", "系统口径": "需历史指标与成交量序列确认。"},
        {"术语": "事件锚", "解释": "公告、政策、产业价格、龙虎榜等触发点。", "系统口径": "事件必须有公开源证据。"},
        {"术语": "题材证伪", "解释": "公告澄清/减持/解禁/监管导致逻辑降权。", "系统口径": "风险公告优先级高于K线。"},
        {"术语": "右侧确认", "解释": "方向确认后再参与，避免左侧猜底。", "系统口径": "符合你的偏好，作为默认纪律。"},
    ]
    event_dims = [
        {"事件维度": "政策/新闻催化", "当前状态": "待公开源/本地事件库", "权重": "中高", "验证": "是否推动主桶水位连续上升"},
        {"事件维度": "公告证据", "当前状态": "有事件" if risk_events else "待采集", "权重": "高", "验证": "减持/解禁/监管/澄清优先降权"},
        {"事件维度": "龙虎榜/席位", "当前状态": "已接入" if len(items(src.get("dragon_tiger"))) else "待采集", "权重": "中", "验证": "席位只做证据，不单独构成买点"},
        {"事件维度": "产业链/材料", "当前状态": "已接入" if len(items(src.get("futures_materials"))) else "待采集", "权重": "中高", "验证": "材料价格/订单/产能是否支持题材"},
        {"事件维度": "外盘/A50/汇率", "当前状态": "已接入" if len(items(src.get("external_linkage"))) else "待采集", "权重": "中", "验证": "盘前风险偏好是否配合"},
    ]
    candidates = []
    source = (kline.get("candidates") or [])[:60]
    main_themes = {str(b.get("题材")) for b in buckets[:5]}
    for c in source:
        th = str(c.get("题材") or "")
        score = num(c.get("K线评分")) + (8 if th in main_themes else 0)
        candidates.append({
            "排名": 0,
            "代码": c.get("代码"),
            "名称": c.get("名称"),
            "题材": th,
            "事件锚": "主桶/产业/公告待验证" if th in main_themes else "题材待确认",
            "缠论结构代理": c.get("K线结构"),
            "结构分": round(max(0, min(100, score)), 2),
            "收盘位置": c.get("收盘位置"),
            "风险": c.get("风险"),
            "盘前计划": "只做右侧确认；若公告证伪/主桶退潮则剔除",
            "数据口径": "事件+快照结构代理；非严格缠论画笔",
        })
    candidates.sort(key=lambda x: num(x.get("结构分")), reverse=True)
    for i, x in enumerate(candidates[:80], 1):
        x["排名"] = i
    plans = [
        {"环节": "盘前", "动作": "查看外盘/A50/汇率、公告风险、主桶水位", "通过条件": "无重大证伪，主桶水位不降"},
        {"环节": "竞价", "动作": "观察核心股是否高开承接", "通过条件": "核心不弱，后排不大面积核按钮"},
        {"环节": "早盘", "动作": "确认题材扩散和中军承接", "通过条件": "主桶扩散率上升，风险闸门未红"},
        {"环节": "午盘", "动作": "复核是否从主桶切换到新桶", "通过条件": "老桶不退潮或新桶连续增强"},
        {"环节": "尾盘", "动作": "看回流/兑现方向", "通过条件": "尾盘不放量砸核心"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "term_count": len(terms),
        "event_dim_count": len(event_dims),
        "candidate_count": len(candidates),
        "terms": terms,
        "event_dimensions": event_dims,
        "candidates": candidates[:80],
        "premarket_plan": plans,
        "summary_cn": "事件缠论已恢复为独立页面；严格缠论结构需历史K线确认，首屏只做事件+快照结构代理。",
        "no_level2": True,
    }


def quant_exit_suite(rows: List[Dict[str, Any]], metrics: Dict[str, Any], buckets: List[Dict[str, Any]], src: Dict[str, Any]) -> Dict[str, Any]:
    risk_rows = sorted(rows, key=lambda r: (num(r.get("change_pct")), -num(r.get("amount"))))[:80]
    hot_rows = sorted(rows, key=lambda r: (-num(r.get("change_pct")), -num(r.get("amount"))))[:80]
    top_water = int((buckets[0].get("水位") if buckets else 0) or 0)
    ak = int(metrics.get("akill_count") or 0)
    temp = int(metrics.get("temperature") or 0)
    risk = int(metrics.get("risk_score") or 0)
    gates = [
        {"闸门": "A杀扩散", "当前": ak, "状态": "红" if ak > 120 else ("黄" if ak > 70 else "绿"), "动作": "红灯时禁止追高，降低总仓位"},
        {"闸门": "市场风险分", "当前": risk, "状态": "红" if risk >= 70 else ("黄" if risk >= 50 else "绿"), "动作": "风险分抬升时撤退优先"},
        {"闸门": "市场温度过热", "当前": temp, "状态": "红" if temp >= 85 else ("黄" if temp >= 78 else "绿"), "动作": "高潮期只看核心，防后排兑现"},
        {"闸门": "主桶退潮", "当前": top_water, "状态": "红" if top_water < 45 else ("黄" if top_water < 60 else "绿"), "动作": "主桶水位低于60时策略降档"},
        {"闸门": "公告/监管风险", "当前": len(src.get("risk_events") or []), "状态": "黄" if src.get("risk_events") else "绿", "动作": "减持/解禁/监管/澄清优先剔除"},
        {"闸门": "高位一致性", "当前": len([r for r in hot_rows if num(r.get("change_pct")) >= 9.5]), "状态": "黄", "动作": "涨停过多时防次日分歧"},
    ]
    samples = [row_brief(r, i) | {"撤退原因": "跌幅/A杀/低收扩散", "处理": "观察或剔除，不做左侧抄底"} for i, r in enumerate(risk_rows[:40], 1)]
    hot_samples = [row_brief(r, i) | {"过热原因": "涨幅过高/一致性强", "处理": "不追后排，等分歧承接"} for i, r in enumerate(hot_rows[:40], 1)]
    if risk >= 70 or ak > 120 or top_water < 45:
        level, action = "强撤退", "仓位降至0%-15%，仅保留复盘观察"
    elif risk >= 50 or ak > 70 or temp >= 82:
        level, action = "防守", "仓位上限15%-30%，只看核心右侧"
    else:
        level, action = "可控", "按主桶和共振分控制仓位，不追后排"
    return {
        "ok": True,
        "version": VERSION,
        "exit_level": level,
        "action_cn": action,
        "gates": gates,
        "risk_samples": samples,
        "overheat_samples": hot_samples,
        "summary_cn": "量化撤退已作为独立页面恢复；用于风险把控和仓位降档，不输出自动交易指令。",
        "no_level2": True,
    }


def technical_indicator_suite(rows: List[Dict[str, Any]], kline: Dict[str, Any], limit: int = 120) -> Dict[str, Any]:
    indicators: List[Dict[str, Any]] = []
    for c in (kline.get("candidates") or [])[:limit]:
        wr = num(c.get("WR代理"), -50)
        rsi = num(c.get("RSI代理"), 50)
        cci = num(c.get("CCI代理"), 0)
        score = num(c.get("K线评分"))
        # Snapshot proxies.  They are deliberately labelled and not treated as historical indicators.
        k_proxy = max(0.0, min(100.0, rsi * 0.55 + (100 + wr) * 0.35 + max(0, min(100, (cci + 200) / 4)) * 0.10))
        d_proxy = max(0.0, min(100.0, 50 + (rsi - 50) * 0.35 + (score - 50) * 0.25))
        j_proxy = max(0.0, min(120.0, 3 * k_proxy - 2 * d_proxy))
        bias_proxy = max(-20.0, min(20.0, (rsi - 50) / 2.8))
        atr_proxy = c.get("振幅")
        if rsi >= 78 or wr >= -12:
            signal = "过热/等待分歧"
        elif rsi <= 28 or wr <= -88:
            signal = "弱势/不左侧"
        elif score >= 78 and 45 <= rsi <= 75:
            signal = "右侧观察"
        else:
            signal = "中性观察"
        indicators.append({
            "排名": len(indicators) + 1,
            "代码": c.get("代码"),
            "名称": c.get("名称"),
            "题材": c.get("题材"),
            "WR(代理)": f"{wr:.1f}",
            "RSI(代理)": f"{rsi:.1f}",
            "CCI(代理)": f"{cci:.1f}",
            "KDJ-K(代理)": f"{k_proxy:.1f}",
            "KDJ-D(代理)": f"{d_proxy:.1f}",
            "KDJ-J(代理)": f"{j_proxy:.1f}",
            "BIAS(代理)": f"{bias_proxy:.2f}%",
            "ATR/振幅(代理)": atr_proxy,
            "综合信号": signal,
            "边界": "快照代理；完整指标需历史K线重算",
        })
    overview = [
        {"指标": "WR", "当前口径": "用当日高低收代理", "用途": "观察超买/超卖", "边界": "非10日/6日历史WR"},
        {"指标": "RSI", "当前口径": "涨跌幅+收盘位置代理", "用途": "动能观察", "边界": "非14日历史RSI"},
        {"指标": "CCI", "当前口径": "典型价偏离代理", "用途": "偏离度观察", "边界": "非N日历史CCI"},
        {"指标": "KDJ", "当前口径": "WR/RSI/K线评分合成代理", "用途": "择时辅助", "边界": "非历史 RSV 平滑"},
        {"指标": "BIAS", "当前口径": "RSI派生代理", "用途": "过热/弱势辅助", "边界": "非均线乖离"},
        {"指标": "ATR", "当前口径": "当日振幅代理", "用途": "波动风险", "边界": "非真实ATR"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "count": len(indicators),
        "overview": overview,
        "rows": indicators,
        "summary_cn": "技术指标表已独立恢复。首屏显示代理指标，完整历史指标需拉取公开K线后重算。",
        "no_level2": True,
    }

def build_workbench(root: Path, rows: List[Dict[str, Any]], cache_meta: Dict[str, Any], limit: int = 120) -> Dict[str, Any]:
    metrics = market_metrics(rows)
    buckets = theme_buckets(rows)
    src = source_data(root)
    flow = concept_flow(root, rows, buckets)
    resonance = resonance_score(metrics, buckets, src)
    risk = risk_gates(metrics, buckets, src)
    industry = industry_chain_suite(rows, src, buckets)
    strategy = strategy_suite(rows, metrics, buckets, resonance)
    sh = source_health(root)
    pool_policy = stock_pool_policy(rows, cache_meta)
    freshness = data_freshness(root, cache_meta, src)
    signals = signal_history_summary(root)
    crawler_summary = crawler_success_summary(root, sh)
    proxy_matrix = proxy_real_matrix(flow, src)
    battle = battle_flow(metrics, buckets, resonance)
    kline = kline_pro_suite(rows, limit=min(120, max(60, limit)))
    kline_timing = kline_timing_suite(rows, kline, buckets, metrics)
    event_chan = event_chan_suite(root, rows, buckets, src, kline)
    quant_exit = quant_exit_suite(rows, metrics, buckets, src)
    technical_indicators = technical_indicator_suite(rows, kline, limit=min(120, max(60, limit)))
    alpha_playbook = build_alpha_playbook(root, rows, metrics, buckets, src, resonance)
    daily_reports = daily_report_suite(root, rows, {"market_metrics": metrics, "resonance": resonance, "theme_buckets": buckets, "concept_flow": flow, "quant_exit": quant_exit, "top_candidates": [row_brief(r, i) for i, r in enumerate(sorted(rows, key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)[:limit], 1)], "alpha_window": alpha_playbook.get("alpha_window"), "v29_v34_regime": alpha_playbook.get("v29_v34_regime"), "custom_indicator_model": alpha_playbook.get("custom_indicator_model")})
    top_rows = sorted(rows, key=lambda r: (num(r.get("right_side_score")), num(r.get("amount"))), reverse=True)[:limit]
    weak_rows = sorted(rows, key=lambda r: num(r.get("change_pct")))[:min(limit, 60)]
    return {
        "ok": True,
        "version": VERSION,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        "display_tagline": "顶部菜单｜旧资产精选迁移｜性能索引｜口径透明｜无Level-2｜V20.2.12",
        "lite_cache_mode": cache_meta.get("cache_mode") or "known_path_no_recursive_scan",
        "full_market_count": len(rows),
        "cache_meta": cache_meta,
        "cache_contract": {"can_drive_dashboard": len(rows) >= 3500, "unique_code_count": len(rows), "source": cache_meta.get("source"), "path": cache_meta.get("path")},
        "market_metrics": metrics,
        "resonance": resonance,
        "theme_buckets": buckets,
        "concept_flow": flow,
        "risk_gates": risk,
        "industry_chain": industry,
        "strategy_suite": strategy,
        "kline_pro": kline,
        "kline_timing": kline_timing,
        "event_chan": event_chan,
        "quant_exit": quant_exit,
        "technical_indicators": technical_indicators,
        "alpha_playbook": alpha_playbook,
        "alpha_window": alpha_playbook.get("alpha_window"),
        "overnight_intraday": alpha_playbook.get("overnight_intraday"),
        "money_bag": alpha_playbook.get("money_bag"),
        "auction_trap": alpha_playbook.get("auction_trap"),
        "v29_v34_regime": alpha_playbook.get("v29_v34_regime"),
        "custom_indicator_model": alpha_playbook.get("custom_indicator_model"),
        "deep_research_templates": alpha_playbook.get("deep_research_templates"),
        "news_watchlist": alpha_playbook.get("news_watchlist"),
        "daily_reports": daily_reports,
        "source_health": sh,
        "stock_pool_policy": pool_policy,
        "data_freshness": freshness,
        "signal_history": signals,
        "crawler_success": crawler_summary,
        "proxy_real_matrix": proxy_matrix,
        "battle_flow": battle,
        "top_nav_enabled": True,
        "performance_contract": {"workbench_lite_target_ms": 500, "search_target_ms": 200, "cache_mode": cache_meta.get("cache_mode") or "known_path_no_recursive_scan"},
        "top_candidates": [row_brief(r, i) for i, r in enumerate(top_rows, 1)],
        "weak_samples": [row_brief(r, i) for i, r in enumerate(weak_rows, 1)],
        "full_market_sample": [row_brief(r, i) for i, r in enumerate(rows[:min(limit, len(rows))], 1)],
        "safety_cn": "不连接券商、不下单、不使用Level-2；代理数据必须标注，真实数据优先。",
        "removed_duplicate_features_cn": [
            "删除旧版多重工作台入口，保留职业作战流。",
            "合并实时指挥/全市场预判/今日作战台为职业驾驶舱。",
            "合并概念资金流与资金解释器为主桶资金模块。",
            "V20.2.12已恢复专业K线表、K线择时、事件缠论、量化撤退、技术指标表五个独立入口。",
            "旧版报告/私有知识/规则模板已精选迁移为个人档案、规则库、复盘计划和旧资产页。",
            "V20.2.12将左侧菜单切换为顶部横向菜单，减少盘中横向占用。",
            "新增股票池口径、数据新鲜度、真实源/代理源、信号历史和旧资产迁移透明面板。",
        ],
    }
