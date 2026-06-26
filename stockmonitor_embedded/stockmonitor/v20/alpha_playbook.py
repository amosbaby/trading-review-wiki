# -*- coding: utf-8 -*-
"""V20.1 trader alpha playbook, daily report and deep research workflow.

This module converts the user's accumulated trading experience into explicit,
testable, non-Level-2 workflows.  It never connects to broker accounts and never
creates automatic orders.  When data is missing it marks a section as proxy or
needs-validation rather than fabricating certainty.
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .data_store import num, pct, money, read_json, append_jsonl, today_str

VERSION = "V20.2.12"


def _safe_theme(row: Dict[str, Any]) -> str:
    return str(row.get("theme_cn") or row.get("theme") or row.get("board") or "待确认")


def _price_brief(row: Dict[str, Any], rank: int = 0) -> Dict[str, Any]:
    return {
        "排名": rank or "-",
        "代码": row.get("code") or "",
        "名称": row.get("name") or "",
        "题材": _safe_theme(row),
        "现价": row.get("price", "-"),
        "涨跌幅": pct(row.get("change_pct")),
        "成交额": money(row.get("amount")),
        "换手": f"{num(row.get('turnover_rate')):.2f}%",
        "策略": row.get("strategy_level") or "观察",
        "风险": row.get("risk_flag") or "观察",
    }


def _z_scores(values: List[float]) -> List[float]:
    if not values:
        return []
    mean = sum(values) / max(1, len(values))
    var = sum((x - mean) ** 2 for x in values) / max(1, len(values))
    sd = math.sqrt(max(1e-9, var))
    return [(x - mean) / sd for x in values]


def alpha_window_suite(buckets: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Theme alpha-window model based on relative bucket-water z-score."""
    waters = [num(b.get("水位")) for b in buckets]
    zs = _z_scores(waters)
    rows: List[Dict[str, Any]] = []
    for i, b in enumerate(buckets[:40]):
        z = zs[i] if i < len(zs) else 0.0
        if z < 0:
            stage = "Z<0｜低水位"
            action = "不急，等待资金进入"
            risk = "噪音多"
        elif z < 1.5:
            stage = "0→1.5｜萌发期"
            action = "只观察，等连续增强"
            risk = "可能是假启动"
        elif z < 2.0:
            stage = "1.5→2.0｜确认期"
            action = "阿尔法窗口：右侧核心优先"
            risk = "仍需中军/资金验证"
        elif z < 2.5:
            stage = "2.0→2.5｜加速期"
            action = "可跟踪核心，不追后排"
            risk = "分歧随时出现"
        else:
            stage = ">2.5｜过热期"
            action = "减仓/不接后排，防冲高回落"
            risk = "高位一致性风险"
        rows.append({
            "排名": i + 1,
            "题材": b.get("题材"),
            "桶位": b.get("桶位"),
            "水位": b.get("水位"),
            "Z分": round(z, 2),
            "阶段": stage,
            "动作": action,
            "风险": risk,
            "代表标的": b.get("代表标的"),
        })
    return {
        "ok": True,
        "version": VERSION,
        "rows": rows,
        "summary_cn": "把题材水位转成Z分阶段：0-1.5萌发、1.5-2.0确认、2.0-2.5加速、>2.5过热。",
        "boundary_cn": "这是相对强度窗口，不等于买点；必须叠加市场温度、资金切片、中军承接与风险闸门。",
        "best_window_count": sum(1 for r in rows if "确认期" in str(r.get("阶段"))),
        "overheat_count": sum(1 for r in rows if "过热" in str(r.get("阶段"))),
    }


def overnight_intraday_scatter(rows: List[Dict[str, Any]], limit: int = 80) -> Dict[str, Any]:
    """Build overnight vs intraday proxy points from open/preclose/current."""
    pts: List[Dict[str, Any]] = []
    for r in rows:
        pre = num(r.get("pre_close"))
        op = num(r.get("open"))
        price = num(r.get("price"))
        if pre <= 0 or op <= 0 or price <= 0:
            continue
        overnight = (op / pre - 1) * 100
        intraday = (price / op - 1) * 100
        if abs(overnight) > 40 or abs(intraday) > 60:
            continue
        pts.append({
            "代码": r.get("code"),
            "名称": r.get("name"),
            "题材": _safe_theme(r),
            "隔夜%": round(overnight, 2),
            "日内%": round(intraday, 2),
            "涨跌幅": pct(r.get("change_pct")),
            "成交额": money(r.get("amount")),
            "风格": "高开承接" if overnight > 1 and intraday > 0.5 else ("低开修复" if overnight < -1 and intraday > 1 else ("高开回落" if overnight > 1 and intraday < -1 else "普通")),
        })
    pts.sort(key=lambda x: (num(x.get("日内%")) + num(x.get("隔夜%"))), reverse=True)
    return {
        "ok": True,
        "version": VERSION,
        "count": len(pts),
        "points": pts[:limit],
        "summary_cn": "用开盘/昨收/当前价构建隔夜 vs 日内代理散点，辅助观察资金承接风格。",
        "boundary_cn": "不是Level-2逐笔；只反映公开快照下的位置风格。",
    }


def money_bag_suite(rows: List[Dict[str, Any]], limit: int = 60) -> Dict[str, Any]:
    """Proxy for the user's '钱袋子' bottom-pocket style pattern.

    We cannot read the proprietary indicator in the screenshot.  This uses public
    OHLC proxies: long lower shadow, rebound from low, not over-extended, and
    volume/amount above a minimum threshold.
    """
    out: List[Dict[str, Any]] = []
    for r in rows:
        op, hi, lo, px, pre = [num(r.get(k)) for k in ("open", "high", "low", "price", "pre_close")]
        if min(op, hi, lo, px, pre) <= 0 or hi <= lo:
            continue
        rng = hi - lo
        close_pos = (px - lo) / max(1e-9, rng)
        lower_shadow = (min(op, px) - lo) / max(1e-9, rng)
        chg = num(r.get("change_pct"))
        amt = num(r.get("amount"))
        turnover = num(r.get("turnover_rate"))
        score = close_pos * 35 + lower_shadow * 30 + min(20, amt / 8e8) + min(10, turnover / 2) - max(0, chg - 7) * 2
        if close_pos >= 0.55 and lower_shadow >= 0.28 and -4.5 <= chg <= 7.5 and amt >= 1e8:
            out.append({
                "排名": 0,
                "代码": r.get("code"),
                "名称": r.get("name"),
                "题材": _safe_theme(r),
                "现价": r.get("price"),
                "涨跌幅": pct(chg),
                "下影占比": f"{lower_shadow*100:.1f}%",
                "收盘位置": f"{close_pos*100:.1f}%",
                "成交额": money(amt),
                "换手率": f"{turnover:.2f}%",
                "钱袋评分": round(max(0, min(100, score)), 2),
                "验证条件": "次日不破低点 + 主桶水位不降 + 成交不缩到失真",
                "边界": "钱袋子代理形态；非原指标，需历史K线复核",
            })
    out.sort(key=lambda x: num(x.get("钱袋评分")), reverse=True)
    for i, x in enumerate(out[:limit], 1):
        x["排名"] = i
    return {
        "ok": True,
        "version": VERSION,
        "count": len(out),
        "rows": out[:limit],
        "summary_cn": "已吸收“钱袋子”经验，转为公开OHLC可检测的下影修复/收盘位置代理模型。",
        "boundary_cn": "不能等同截图里的专有公式；这里只做可回测、可验证的形态代理。",
    }


def auction_trap_suite(root: Path, rows: List[Dict[str, Any]], limit: int = 60) -> Dict[str, Any]:
    """游资打板/竞价撤单陷阱 checklist.

    Without Level-2 we only use optional imported auction/microstructure JSON and
    quote proxies.  The module is still valuable because it formalizes hard rules.
    """
    ds = root / "data_sources"
    auction = read_json(ds / "auction.auto.json", {}) or read_json(ds / "auction.json", {}) or {}
    micro = read_json(ds / "microstructure.auto.json", {}) or read_json(ds / "microstructure.json", {}) or {}
    auction_rows: List[Dict[str, Any]] = []
    for obj in (auction, micro):
        if isinstance(obj, dict):
            for k in ("auction", "items", "rows", "data"):
                v = obj.get(k)
                if isinstance(v, list):
                    auction_rows.extend([x for x in v if isinstance(x, dict)])
    hot = sorted([r for r in rows if num(r.get("change_pct")) >= 7.5], key=lambda r: (num(r.get("change_pct")), num(r.get("amount"))), reverse=True)[:limit]
    proxy_rows = []
    for i, r in enumerate(hot, 1):
        chg = num(r.get("change_pct"))
        amt = num(r.get("amount"))
        warn = []
        if chg >= 9.5:
            warn.append("接近涨停/一致性强")
        if amt < 2e8:
            warn.append("成交额不足/封单真实性需验")
        if num(r.get("turnover_rate")) > 18:
            warn.append("高换手，防炸板回落")
        proxy_rows.append(_price_brief(r, i) | {
            "陷阱等级": "黄" if warn else "绿",
            "识别点": "；".join(warn) or "等待竞价/封单数据",
            "处理": "2板/3板一字或9:19:50撤单需直接回避；无数据时只作观察",
        })
    rules = [
        {"规则": "首板尾盘偷袭", "识别": "尾盘一拉八九个点/封死不开", "风险": "次日承接未知，容易高开低走", "动作": "不因尾盘强拉直接加入主攻；等竞价与早盘承接"},
        {"规则": "二板竞价大单封死一字", "识别": "竞价阶段高度一致，买不到或大单顶死", "风险": "真实筹码交换不足，容易成为接盘局", "动作": "基本不用追；只观察同题材换手核心"},
        {"规则": "三板继续天量一字", "识别": "连续一字且封单异常大", "风险": "打开后承接差，回撤大", "动作": "回避；等待分歧后再看换手承接"},
        {"规则": "9:19:50前后撤单", "识别": "9:19:50前天量封，最后几秒大撤", "风险": "典型诱多/接盘陷阱", "动作": "出现则直接剔除，不赌反包"},
        {"规则": "高位满仓无防护", "识别": "BULL后段/高位一致性", "风险": "BULL→BEAR时止损才发生，已深亏", "动作": "高位减仓机制优先"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "has_real_auction_data": bool(auction_rows),
        "auction_rows": auction_rows[:limit],
        "proxy_watch": proxy_rows,
        "hard_rules": rules,
        "summary_cn": "已吸收游资打板撤单经验。无Level-2时作为竞价/封单纪律清单；有auction.json时优先用真实导入数据。",
        "boundary_cn": "系统不使用Level-2，不能实时识别所有撤单；必须用公开/导入竞价数据验证。",
    }


def v29_v34_regime_suite(metrics: Dict[str, Any], resonance: Dict[str, Any], buckets: List[Dict[str, Any]]) -> Dict[str, Any]:
    temp = int(metrics.get("temperature") or 0)
    risk = int(metrics.get("risk_score") or 0)
    res = int(resonance.get("score") or 0)
    top_water = int((buckets[0].get("水位") if buckets else 0) or 0)
    health = int(max(0, min(100, temp * 0.42 + res * 0.34 + top_water * 0.24 - max(0, risk - 45) * 0.35)))
    if health >= 78 and risk < 55:
        regime = "BULL"
        position = "40%-60%观察仓上限，核心右侧优先"
        action = "可参与主桶核心，但高位需逐步降仓"
    elif health >= 50:
        regime = "NEUTRAL"
        position = "15%-35%观察仓上限，最多2只核心"
        action = "等确认，不追后排；做盘前/午盘验证"
    else:
        regime = "BEAR"
        position = "0%-15%，反弹只允许1仓试探"
        action = "防守；超跌反弹必须小仓且有止损"
    phases = [
        {"阶段": "BULL", "优点": "趋势捕获能力强", "缺陷": "转BEAR时容易高位满仓", "修复": "连续60日强势或权益新高后逐步降仓"},
        {"阶段": "NEUTRAL", "优点": "适合右侧确认和主桶观察", "缺陷": "追后排胜率低", "修复": "只做评分最高1-2只，等竞价确认"},
        {"阶段": "BEAR", "优点": "及时空仓", "缺陷": "容易错过超跌反弹", "修复": "允许1仓试探，但不得加仓摊平"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "regime": regime,
        "health": health,
        "position_cap": position,
        "action_cn": action,
        "inputs": {"market_temperature": temp, "risk_score": risk, "resonance": res, "top_bucket_water": top_water},
        "phases": phases,
        "summary_cn": "吸收V29e/V34经验：框架有效，但必须加高位减仓、BEAR小仓反弹、ATR动态止损。",
    }


def custom_indicator_model(rows: List[Dict[str, Any]], limit: int = 80) -> Dict[str, Any]:
    """User's preferred KDJ(40,20,2), RSI(14), WR(21,42) rules as proxy model."""
    out: List[Dict[str, Any]] = []
    for r in rows:
        op, hi, lo, px = [num(r.get(k)) for k in ("open", "high", "low", "price")]
        if min(op, hi, lo, px) <= 0 or hi <= lo:
            continue
        close_pos = (px - lo) / max(1e-9, hi - lo)
        chg = num(r.get("change_pct"))
        # Proxy scales: WR is usually 0-100 in user language, where 80/90 means oversold attention.
        wr21 = max(0, min(100, (1 - close_pos) * 100 + max(0, -chg) * 1.2))
        wr42 = max(0, min(100, wr21 * 0.82 + max(0, -chg) * 3.0))
        rsi14 = max(0, min(100, 50 + chg * 4 + (close_pos - 0.5) * 25))
        k = max(0, min(100, close_pos * 65 + max(0, chg) * 4))
        d = max(0, min(100, 45 + chg * 2 + close_pos * 25))
        j = max(0, min(120, 3 * k - 2 * d))
        if wr21 >= 90 and wr42 >= 90:
            signal = "深水关注"
            action = "只关注，等RSI/KDJ拐头"
        elif wr21 >= 80 and wr42 >= 80 and rsi14 > 35:
            signal = "启动观察"
            action = "若主桶水位确认，可进入候选"
        elif 15 <= wr21 <= 20:
            signal = "高位卖出警戒"
            action = "减仓/不追"
        elif k > d and rsi14 >= 50 and chg > 0:
            signal = "KDJ金叉代理"
            action = "右侧观察"
        else:
            signal = "中性"
            action = "等待确认"
        score = (100 - wr21) * 0.25 + rsi14 * 0.35 + k * 0.25 + min(15, num(r.get("amount")) / 1e9)
        out.append(_price_brief(r) | {
            "KDJ参数": "40,20,2代理",
            "K": round(k, 1), "D": round(d, 1), "J": round(j, 1),
            "RSI14": round(rsi14, 1),
            "WR21": round(wr21, 1), "WR42": round(wr42, 1),
            "信号": signal,
            "动作": action,
            "模型分": round(max(0, min(100, score)), 2),
            "边界": "快照代理；历史指标需K线重算",
        })
    out.sort(key=lambda x: num(x.get("模型分")), reverse=True)
    for i, x in enumerate(out[:limit], 1):
        x["排名"] = i
    return {
        "ok": True,
        "version": VERSION,
        "rows": out[:limit],
        "rules": [
            {"指标": "KDJ(40,20,2)", "买入观察": "金叉且主桶/中军确认", "卖出/警戒": "死叉或过热背离"},
            {"指标": "RSI(14)", "买入观察": "极值后开始向上", "卖出/警戒": "高位转弱或与价格背离"},
            {"指标": "WR(21,42)", "买入观察": "双90关注、双80启动观察", "卖出/警戒": "WR21到15-20高位警戒"},
        ],
        "summary_cn": "已把你的KDJ/RSI/WR偏好转成可审计规则；首屏为代理，历史指标需K线重算。",
    }


def deep_research_templates() -> Dict[str, Any]:
    templates = [
        ("个股基础面深挖", "请对【股票名称】做系统性分析，不要只停留在概念层面。请从公司主营业务、收入结构、利润来源、核心产品、核心客户、竞争格局、行业地位、增长驱动因素、主要风险、财务质量、估值水平几个维度展开，并说明这家公司真正的核心投资逻辑是什么。"),
        ("产业链穿透", "请围绕【股票名称】所在行业做产业链穿透分析，说明其上游原材料/设备/技术来源，中游制造或服务环节，下游客户和终端应用场景，并判断公司在产业链中的位置、议价能力、盈利弹性和景气传导顺序。"),
        ("参股/控股/隐藏资产", "请帮我梳理【股票名称】的控股子公司、参股公司、联营企业、合资公司、产业基金布局和历史投资项目，并分析哪些资产能真实贡献利润、哪些资产可能带来估值重估、哪些只是概念映射。"),
        ("关联股挖掘", "请以【股票名称】为核心，梳理A股中与其存在供应链关系、客户关系、技术合作关系、参股关系、同一实控人关系、同一主题映射关系的上市公司，并按关联强弱分层，区分核心受益、弹性标的和情绪跟风标的。"),
        ("真伪概念识别", "市场把【股票名称】归为【某概念】受益股，请判断这个逻辑是真受益还是蹭概念。请结合公司公告、主营构成、收入占比、利润贡献、历史表述、项目进展、订单情况来验证，并明确哪些是事实，哪些只是市场想象。"),
        ("财报验证", "请结合【股票名称】近三年年报和最近四个季度财报，分析收入增速、毛利率、净利率、费用率、经营现金流、应收账款、存货、合同负债、资本开支、研发投入等指标，判断基本面是否真实改善。"),
        ("估值与可比公司", "请将【股票名称】与同行可比公司进行对比，比较业务模式、行业地位、成长性、盈利能力、估值水平、市场关注度和资金偏好，并判断当前估值反映的是现实业绩、未来成长，还是情绪溢价。"),
        ("预期差挖掘", "请分析【股票名称】当前市场一致预期是什么，主要分歧点在哪里，未来可能触发股价重估的预期差来自哪些方面。"),
        ("龙头与补涨", "如果【某赛道/某主题】继续走强，请梳理A股中龙头、核心受益、补涨、低位映射几个层级的公司，并说明各自逻辑差异、弹性大小、业绩支撑强弱。"),
        ("事件驱动", "针对【事件/政策/涨价/行业变化】，请分析A股哪些公司会受益，并按直接受益、间接受益、情绪映射划分，说明受益路径、业绩兑现方式、持续性。"),
        ("股权穿透", "请穿透分析【股票名称】的股权结构，包括控股股东、实际控制人、一致行动人、重要参股平台、国资背景、历史资本运作路径，并判断对融资能力、资源获取、资产注入预期和估值体系的影响。"),
        ("短中线交易逻辑", "请从题材强度、基本面支撑、业绩兑现节奏、市场关注度、成交结构、历史股性、可持续催化等维度判断【股票名称】更适合短线情绪博弈、波段交易还是中线逻辑持有。"),
    ]
    combos = [
        {"名称": "看透一只票", "问法": "请对【股票名称】做穿透式分析，重点回答公司靠什么赚钱、景气如何传导、产业链位置、隐藏资产、财务验证、估值、预期差、最大风险。"},
        {"名称": "找关联机会", "问法": "以【股票名/题材】为核心，梳理供应商、客户、参股对象、合作方、同赛道对标、同主题映射，区分核心联动、补涨、跟风。"},
        {"名称": "板块全景图", "问法": "围绕【行业/主题】梳理A股完整受益图谱，包括上游、中游、下游、设备、材料、应用、运营、参股映射，并筛选龙头、核心受益、弹性标的和低位预期差。"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "templates": [{"编号": i + 1, "模板": name, "内容": text} for i, (name, text) in enumerate(templates)],
        "combos": combos,
        "followups": [
            "这家公司最核心的利润来源到底是哪一块？",
            "这个逻辑要兑现到报表上，最先体现在哪个财务指标？",
            "如果这个逻辑被证伪，最先会从哪里看出来？",
            "和它最强关联的三只A股是谁？关联是业务还是资金情绪？",
            "市场现在交易的是现实，还是预期？预期是否打满？",
        ],
        "source_watchlist": official_source_watchlist()["sources"],
    }


def official_source_watchlist() -> Dict[str, Any]:
    src = [
        {"类别": "官方政策", "来源": "新华社/人民日报/央视新闻/经济日报", "用途": "政策主线、官方定调、重大事件", "权重": "高"},
        {"类别": "监管/产业", "来源": "国家互联网信息办公室/国家市场监督管理总局/外交部", "用途": "监管风险、产业政策、外部冲突", "权重": "高"},
        {"类别": "公告", "来源": "巨潮资讯/上交所/深交所", "用途": "公告证伪、减持、解禁、业绩、合作", "权重": "最高"},
        {"类别": "社区讨论", "来源": "股吧/互动易/公司回应/社交媒体", "用途": "情绪热度和线索发现", "权重": "低到中，必须证伪"},
        {"类别": "舆论人物", "来源": "陶然笔记/市说新语/任平/钟华论/国平/辛识平/朝阳少侠/侠客岛/玉渊谭天", "用途": "政策语境和热点方向观察", "权重": "中，需结合官方正文"},
    ]
    return {"ok": True, "version": VERSION, "sources": src, "summary_cn": "官方源和公告源用于证据链；社区源只做情绪线索，不单独参与买卖判断。"}


def daily_report_suite(root: Path, rows: List[Dict[str, Any]], wb: Dict[str, Any]) -> Dict[str, Any]:
    metrics = wb.get("market_metrics") or {}
    resonance = wb.get("resonance") or {}
    buckets = wb.get("theme_buckets") or []
    alpha = wb.get("alpha_window") or {}
    regime = wb.get("v29_v34_regime") or {}
    candidates = wb.get("top_candidates") or []
    report_cards = [
        {"时间": "09:10", "报告": "盘前计划", "内容": "宏观/外盘/公告/题材/产业/风险闸门/候选池/竞价验证条件", "发送": "本地生成；配置TG/Webhook后可推送"},
        {"时间": "15:10", "报告": "收盘复盘", "内容": "主桶水位变化、资金流、强弱题材、策略信号、失败归因、明日计划", "发送": "本地生成；配置TG/Webhook后可推送"},
        {"时间": "盘中", "报告": "风险快报", "内容": "A杀扩散、炸板/撤单陷阱、主桶退潮、外部冲击", "发送": "只提醒，不下单"},
    ]
    sections = [
        {"板块": "市场状态", "结论": f"{metrics.get('regime_cn','-')}｜温度{metrics.get('temperature','-')}｜风险{metrics.get('risk_score','-')}｜共振{resonance.get('score','-')}"},
        {"板块": "主桶水位", "结论": "；".join([f"{b.get('题材')} {b.get('桶位')} 水位{b.get('水位')}" for b in buckets[:3]]) or "待确认"},
        {"板块": "Alpha窗口", "结论": "；".join([f"{r.get('题材')} {r.get('阶段')}" for r in (alpha.get('rows') or [])[:3]]) or "待确认"},
        {"板块": "仓位纪律", "结论": f"{regime.get('regime','-')}｜{regime.get('position_cap','-')}"},
        {"板块": "候选池", "结论": "；".join([f"{c.get('名称')}({c.get('代码')}) {c.get('策略')}" for c in candidates[:5]]) or "无"},
        {"板块": "硬边界", "结论": "不使用Level-2，不连券商，不自动下单；代理数据必须二次验证。"},
    ]
    return {
        "ok": True,
        "version": VERSION,
        "schedule": report_cards,
        "sections": sections,
        "latest_report_path": str((root / "reports" / "daily").resolve()),
        "push_boundary_cn": "系统可本地生成报告；若需自动发到手机，需你配置 Telegram Bot 或 Webhook，并保持软件运行或安装Windows计划任务。",
    }


def _report_markdown(kind: str, wb: Dict[str, Any]) -> str:
    metrics = wb.get("market_metrics") or {}
    resonance = wb.get("resonance") or {}
    buckets = wb.get("theme_buckets") or []
    alpha = wb.get("alpha_window") or {}
    regime = wb.get("v29_v34_regime") or {}
    flow = wb.get("concept_flow") or {}
    quant = wb.get("quant_exit") or {}
    tech = wb.get("custom_indicator_model") or {}
    candidates = wb.get("top_candidates") or []
    title = "盘前计划" if kind == "morning" else ("收盘复盘" if kind == "close" else "盘中快报")
    lines = [
        f"# StockMonitor V20.2.12 {title}",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 1. 市场状态",
        f"- 市场：{metrics.get('regime_cn','-')}｜温度 {metrics.get('temperature','-')}｜风险 {metrics.get('risk_score','-')}｜共振 {resonance.get('score','-')}",
        f"- V29/V34：{regime.get('regime','-')}｜健康度 {regime.get('health','-')}｜仓位：{regime.get('position_cap','-')}",
        "",
        "## 2. 主桶与Alpha窗口",
    ]
    for b in buckets[:8]:
        lines.append(f"- {b.get('题材')}：{b.get('桶位')}｜水位 {b.get('水位')}｜代表 {b.get('代表标的')}")
    lines.append("")
    lines.append("## 3. Alpha确认/过热")
    for r in (alpha.get("rows") or [])[:8]:
        lines.append(f"- {r.get('题材')}：Z={r.get('Z分')}｜{r.get('阶段')}｜{r.get('动作')}")
    lines += ["", "## 4. 资金/题材与风险", f"- 资金源：{flow.get('source_type','-')}｜说明：{flow.get('note_cn','-')}", f"- 量化撤退：{quant.get('exit_level','-')}｜{quant.get('action_cn','-')}", ""]
    lines.append("## 5. 右侧候选与技术规则")
    for c in candidates[:10]:
        lines.append(f"- {c.get('名称')}({c.get('代码')})｜{c.get('题材')}｜{c.get('涨跌幅')}｜{c.get('策略')}｜风险:{c.get('风险')}")
    lines.append("")
    lines.append("## 6. KDJ/RSI/WR代理信号")
    for r in (tech.get("rows") or [])[:10]:
        lines.append(f"- {r.get('名称')}({r.get('代码')})｜KDJ {r.get('K')}/{r.get('D')}/{r.get('J')}｜RSI {r.get('RSI14')}｜WR {r.get('WR21')}/{r.get('WR42')}｜{r.get('信号')}")
    lines += ["", "## 7. 操作纪律", "- 不在计划外、不在主线外、不满足右侧确认时追高。", "- 首板尾盘偷袭、二板/三板一字、9:19:50撤单陷阱必须回避或等换手承接。", "- 代理数据只用于观察，真实公告/资金/产业证据优先。", "- 不连接券商、不自动下单。"]
    return "\n".join(lines)


def generate_daily_report(root: Path, kind: str, wb: Dict[str, Any]) -> Dict[str, Any]:
    kind = kind if kind in ("morning", "close", "intraday") else "morning"
    text = _report_markdown(kind, wb)
    out_dir = root / "reports" / "daily"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{today_str()}_{kind}_v20_2_7.md"
    path.write_text(text, encoding="utf-8")
    log = {"ts": datetime.now().isoformat(timespec="seconds"), "kind": kind, "path": str(path), "version": VERSION, "push_status": "not_configured"}
    append_jsonl(root / "reports" / "daily" / "report_generation_log.jsonl", log)
    return {"ok": True, "version": VERSION, "kind": kind, "path": str(path), "markdown": text, "push_status": "not_configured", "message_cn": "已生成本地报告；如需手机推送，请配置TG/Webhook并保持软件或计划任务运行。"}


def build_alpha_playbook(root: Path, rows: List[Dict[str, Any]], metrics: Dict[str, Any], buckets: List[Dict[str, Any]], src: Dict[str, Any], resonance: Dict[str, Any]) -> Dict[str, Any]:
    # Speed guard: heavy alpha pattern scans run on a representative liquid/active subset.
    # Full universe metrics and buckets are still computed by the core engine.
    active_rows = sorted(rows, key=lambda r: (abs(num(r.get("change_pct"))), num(r.get("amount"))), reverse=True)[:1200]
    alpha = alpha_window_suite(buckets)
    scatter = overnight_intraday_scatter(active_rows)
    money_bag = money_bag_suite(active_rows)
    auction = auction_trap_suite(root, active_rows)
    regime = v29_v34_regime_suite(metrics, resonance, buckets)
    indicators = custom_indicator_model(active_rows)
    research = deep_research_templates()
    news = official_source_watchlist()
    return {
        "ok": True,
        "version": VERSION,
        "alpha_window": alpha,
        "overnight_intraday": scatter,
        "money_bag": money_bag,
        "auction_trap": auction,
        "v29_v34_regime": regime,
        "custom_indicator_model": indicators,
        "deep_research_templates": research,
        "news_watchlist": news,
        "summary_cn": "已融合：Z-score阿尔法窗口、钱袋子代理、游资撤单陷阱、V29/V34仓位纪律、KDJ/RSI/WR偏好、深研模板与日报流程。",
    }
