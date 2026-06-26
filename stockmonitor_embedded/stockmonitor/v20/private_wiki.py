# -*- coding: utf-8 -*-
"""Private trading-review wiki for StockMonitor V20.2.12.

A small, local-first knowledge layer inspired by trading-review-wiki ideas:
raw is immutable, wiki pages are organized by stock/theme/event, facts are
append-only temporal edges, and brain memories keep user corrections.

No external code is vendored; this module is a clean-room implementation inside
StockMonitor's Python single-user local server.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import VERSION
from . import data_store

CATEGORIES = [
    ("政策", ["政策", "国务院", "发改委", "工信部", "央行", "财政部", "监管", "新规", "规划"]),
    ("财报", ["财报", "年报", "季报", "业绩", "利润", "营收", "毛利", "订单", "合同负债", "现金流"]),
    ("题材", ["题材", "概念", "热点", "主线", "板块", "龙头", "补涨", "映射"]),
    ("产业链", ["上游", "中游", "下游", "材料", "设备", "客户", "供应商", "合作", "核心技术", "国产替代"]),
    ("技术/K线", ["K线", "中枢", "背驰", "买点", "卖点", "KDJ", "RSI", "WR", "均线", "缺口", "支撑", "压力"]),
    ("资金", ["资金", "净流入", "主力", "成交额", "放量", "缩量", "ETF", "两融", "融资"]),
    ("情绪/社区", ["股吧", "社区", "热度", "讨论", "传闻", "网传", "情绪", "一致预期"]),
    ("风险/证伪", ["减持", "解禁", "澄清", "辟谣", "否认", "监管函", "问询函", "证伪", "A杀", "退潮", "高位"]),
    ("交易纪律", ["不追", "止损", "仓位", "右侧", "打板", "一字", "尾盘", "撤单", "纪律"]),
]

DIRS = [
    "raw/日复盘", "raw/盘前", "raw/盘中", "raw/截图", "raw/网页剪藏", "raw/临时资料",
    "wiki/股票", "wiki/概念", "wiki/行业", "wiki/事件", "wiki/策略", "wiki/复盘", "wiki/证伪",
    "data/facts", "data/brain", "data/graph", "data/review_queue", "exports",
]


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def ts_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def wiki_root(root: Path) -> Path:
    p = root / "private_knowledge" / "trading_review_wiki"
    for d in DIRS:
        (p / d).mkdir(parents=True, exist_ok=True)
    return p


def safe_name(s: str, fallback: str = "未命名") -> str:
    s = str(s or "").strip() or fallback
    s = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "_", s)
    return s[:80]


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        return ""


def append_jsonl(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_jsonl(path: Path, limit: int = 200) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    try:
        if not path.exists():
            return rows
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        for line in reversed(lines):
            line=line.strip()
            if not line: continue
            try:
                obj=json.loads(line)
                if isinstance(obj, dict): rows.append(obj)
            except Exception:
                continue
            if len(rows)>=limit: break
    except Exception:
        pass
    return rows


def match_stocks(text: str, rows: List[Dict[str, Any]], hints: List[str] | None = None, limit: int = 12) -> List[Dict[str, Any]]:
    text = text or ""
    hints = hints or []
    found: Dict[str, Dict[str, Any]] = {}
    code_re = set(re.findall(r"(?<!\d)(?:[0368]\d{5})(?!\d)", text + " " + " ".join(hints)))
    by_code: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        code = str(r.get("code") or "").strip()
        if code:
            by_code[code] = r
    # 先处理明确出现的代码；即使当前行情快照没有该代码，也保留为待确认标的。
    for code in sorted(code_re):
        r = by_code.get(code, {})
        found[code] = {"代码": code, "名称": r.get("name") or "", "题材": r.get("theme_cn") or r.get("theme") or "待确认", "现价": r.get("price"), "涨跌幅": data_store.pct(r.get("change_pct")) if r else "", "评分": r.get("right_side_score") if r else None}
        if len(found) >= limit:
            return list(found.values())
    for r in rows:
        code=str(r.get("code") or "")
        name=str(r.get("name") or "")
        if not code and not name: continue
        if (code and code in code_re) or (name and name in text) or any(h and (h==code or h==name or h in name) for h in hints):
            found[code or name]={"代码":code,"名称":name,"题材":r.get("theme_cn") or r.get("theme") or "-","现价":r.get("price"),"涨跌幅":data_store.pct(r.get("change_pct")),"评分":r.get("right_side_score")}
            if len(found)>=limit: break
    return list(found.values())


def classify_text(text: str, rows: List[Dict[str, Any]] | None = None, stock_hint: str = "", theme_hint: str = "") -> Dict[str, Any]:
    rows = rows or []
    text = text or ""
    scores=[]
    for cat, kws in CATEGORIES:
        score=sum(1 for kw in kws if kw.lower() in text.lower())
        if score: scores.append({"分类":cat,"命中":score,"关键词":"、".join([kw for kw in kws if kw.lower() in text.lower()][:8])})
    if not scores:
        scores=[{"分类":"待分类","命中":0,"关键词":"-"}]
    scores=sorted(scores,key=lambda x:x["命中"],reverse=True)
    low=text.lower()
    if any(k in text for k in ["澄清", "辟谣", "否认", "不属实", "证伪"]):
        truth="可能证伪/需复核"; confidence=45
    elif any(k in text for k in ["公告", "年报", "季报", "交易所", "证监会", "官方", "合同", "订单"]):
        truth="有正式来源倾向"; confidence=70
    elif any(k in text for k in ["传闻", "网传", "股吧", "社区", "听说", "据说", "小作文"]):
        truth="传闻/社区待验证"; confidence=35
    else:
        truth="待验证"; confidence=50
    stocks = match_stocks(text, rows, hints=[stock_hint], limit=12)
    themes=[]
    if theme_hint:
        themes.append(theme_hint)
    for w in ["半导体","CPO","光模块","PCB","液冷","机器人","军工","商业航天","AI算力","电力","煤炭","有色","固态电池","低空经济","消费电子","医药"]:
        if w in text and w not in themes:
            themes.append(w)
    claims=[]
    for sent in re.split(r"[。；;\n]", text):
        s=sent.strip()
        if 10 <= len(s) <= 120 and any(k in s for k in ["受益","订单","合作","涨价","验证","证伪","风险","资金","主线","中军","龙头","客户","供应商"]):
            claims.append(s)
        if len(claims)>=10: break
    return {
        "ok": True,
        "version": VERSION,
        "categories": scores[:6],
        "primary_category": scores[0]["分类"],
        "truth_status": truth,
        "confidence": confidence,
        "matched_stocks": stocks,
        "themes": themes[:8],
        "claims": claims,
        "suggested_action_cn": "正式来源优先入事实账本；社区/传闻只入待验证；证伪信息写入反证库。",
    }


def _frontmatter(meta: Dict[str, Any]) -> str:
    lines=["---"]
    for k,v in meta.items():
        if isinstance(v,(list,dict)):
            vv=json.dumps(v,ensure_ascii=False)
        else:
            vv=str(v).replace("\n"," ")
        lines.append(f"{k}: {vv}")
    lines.append("---\n")
    return "\n".join(lines)


def append_wiki_section(path: Path, title: str, text: str, source_rel: str, analysis: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    old=read_text(path)
    if not old:
        old=_frontmatter({"title": path.stem, "type": path.parent.name, "created": now_iso(), "updated": now_iso(), "tags": []}) + f"# {path.stem}\n\n"
    section = f"\n## {today()}｜{title}\n\n- 来源：`{source_rel}`\n- 分类：{analysis.get('primary_category')}\n- 真伪状态：{analysis.get('truth_status')}｜可信度：{analysis.get('confidence')}\n\n{text.strip()}\n"
    path.write_text(old.rstrip()+"\n"+section, encoding="utf-8")


def ingest_note(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    base=wiki_root(root)
    text=str(payload.get("text") or payload.get("content") or "").strip()
    if not text:
        return {"ok": False, "version": VERSION, "error": "empty_text", "message_cn": "请先输入要沉淀到知识库的内容。"}
    title=safe_name(payload.get("title") or text[:28] or "复盘资料")
    source_type=safe_name(payload.get("source_type") or "手动输入")
    tags=[x.strip() for x in re.split(r"[,，\s]+", str(payload.get("tags") or "")) if x.strip()]
    stock_hint=str(payload.get("stock") or "").strip()
    theme_hint=str(payload.get("theme") or "").strip()
    remember=bool(payload.get("remember", True))
    rows,_=data_store.read_market_rows(root)
    analysis=classify_text(text, rows, stock_hint, theme_hint)
    sid=ts_id()+"_"+hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    raw_dir=base/"raw"/("日复盘" if "复盘" in title or "收盘" in title else "临时资料")
    raw_path=raw_dir/(sid+"_"+title+".md")
    meta={"title":title,"created":now_iso(),"source_type":source_type,"tags":tags,"primary_category":analysis.get("primary_category"),"truth_status":analysis.get("truth_status"),"confidence":analysis.get("confidence"),"immutable_raw":True}
    raw_path.write_text(_frontmatter(meta)+"# "+title+"\n\n"+text+"\n", encoding="utf-8")
    source_rel=str(raw_path.relative_to(base)).replace("\\","/")
    wiki_writes=[]
    stocks=analysis.get("matched_stocks") or []
    for s in stocks[:6]:
        name=s.get("名称") or s.get("代码") or stock_hint
        if name:
            p=base/"wiki"/"股票"/(safe_name(name)+".md")
            append_wiki_section(p,title,text,source_rel,analysis)
            wiki_writes.append(str(p.relative_to(base)).replace("\\","/"))
    for th in (analysis.get("themes") or [])[:5]:
        p=base/"wiki"/"概念"/(safe_name(th)+".md")
        append_wiki_section(p,title,text,source_rel,analysis)
        wiki_writes.append(str(p.relative_to(base)).replace("\\","/"))
    if not wiki_writes:
        p=base/"wiki"/"复盘"/(today()+"_"+title+".md")
        append_wiki_section(p,title,text,source_rel,analysis)
        wiki_writes.append(str(p.relative_to(base)).replace("\\","/"))
    fact_path=base/"data"/"facts"/"temporal_edges.jsonl"
    fact_rows=[]
    for i, claim in enumerate(analysis.get("claims") or [],1):
        subj=(stocks[0].get("名称") if stocks else ((analysis.get("themes") or ["市场"])[0]))
        status="active" if analysis.get("confidence",0)>=65 else ("invalidated_candidate" if "证伪" in str(analysis.get("truth_status")) else "pending_validation")
        fact={"id":"fact_"+hashlib.sha1((sid+str(i)+claim).encode("utf-8")).hexdigest()[:16],"ts":now_iso(),"subject":subj,"predicate":analysis.get("primary_category"),"object":claim,"status":status,"confidence":analysis.get("confidence"),"source":source_rel,"truth_status":analysis.get("truth_status")}
        append_jsonl(fact_path,fact); fact_rows.append(fact)
    if remember:
        mem={"id":"mem_"+hashlib.sha1((sid+text[:80]).encode("utf-8")).hexdigest()[:16],"ts":now_iso(),"type":"review_note","title":title,"category":analysis.get("primary_category"),"truth_status":analysis.get("truth_status"),"summary":text[:300],"source":source_rel,"status":"active"}
        append_jsonl(base/"data"/"brain"/"memory.jsonl",mem)
    # graph links
    for s in stocks[:6]:
        for th in (analysis.get("themes") or [])[:5]:
            append_jsonl(base/"data"/"graph"/"links.jsonl",{"ts":now_iso(),"from":"股票/"+(s.get("名称") or s.get("代码") or "-"),"to":"概念/"+th,"rel":"mentioned_with","source":source_rel})
    viewpoint = _viewpoint_record(sid, title, text, source_rel, analysis, stocks)
    append_jsonl(base/"data"/"review_queue"/"viewpoints.jsonl", viewpoint)
    ai_packet = {"role_cn":"观点审查员","task_cn":"请把用户资料拆成事实/假设/验证条件/证伪条件，并给出可信度与下一步验证清单。","viewpoint": viewpoint,"analysis": analysis,"safety_cn":"只做研究复盘，不给买卖指令。"}
    return {"ok": True,"version":VERSION,"message_cn":"已写入私有知识库，并进入观点验证队列：raw不可变、wiki归档、事实账本、长期记忆和验证条件已更新。","raw_file":source_rel,"wiki_writes":wiki_writes,"fact_writes":len(fact_rows),"viewpoint":viewpoint,"ai_packet":ai_packet,"analysis":analysis,"safety_cn":"知识库只做研究/复盘/证据管理；传闻和个人假设默认待验证，不作为买卖指令。"}



def _claim_kind(text: str) -> str:
    t = str(text or "")
    if any(k in t for k in ["我觉得", "我感觉", "可能", "假设", "如果", "应该", "也许", "猜", "预期", "估计"]):
        return "个人假设"
    if any(k in t for k in ["公告", "年报", "季报", "交易所", "证监会", "官方", "合同", "订单", "公司回复", "互动易"]):
        return "事实线索"
    if any(k in t for k in ["传闻", "网传", "股吧", "社区", "小作文", "听说", "据说"]):
        return "传闻线索"
    if any(k in t for k in ["止损", "仓位", "不追", "只看", "禁止", "纪律"]):
        return "交易纪律"
    return "待验证观点"


def _validation_conditions(text: str, analysis: Dict[str, Any]) -> List[str]:
    t = str(text or "")
    cond: List[str] = []
    if any(k in t for k in ["主线", "题材", "板块", "回流", "主桶"]):
        cond += ["次日题材资金切片继续保持Top10/Top5", "中军或核心股竞价/早盘不明显走弱", "后排亏钱效应不扩散"]
    if any(k in t for k in ["订单", "客户", "供应商", "合作", "合同", "产业链", "受益"]):
        cond += ["公司公告、互动平台、财报或权威报道能验证业务相关性", "收入占比/订单/产能/客户结构能支撑真受益逻辑"]
    if any(k in t for k in ["K线", "中枢", "背驰", "突破", "缺口", "支撑", "压力", "钱袋"]):
        cond += ["公开K线确认关键位不破", "放量突破或缩量回踩后重新走强", "WR/RSI/KDJ等指标不与价格结构冲突"]
    if any(k in t for k in ["资金", "净流入", "成交额", "放量", "缩量"]):
        cond += ["成交额和上涨家数同步确认", "资金流不是单一切片脉冲", "尾盘没有明显兑现"]
    if not cond:
        cond = ["次日盘面与该观点方向一致", "相关股票/题材没有被公告或资金证伪", "风险闸门没有触发禁入"]
    # unique preserve order
    out=[]
    for x in cond:
        if x not in out: out.append(x)
    return out[:8]


def _invalidation_conditions(text: str, analysis: Dict[str, Any]) -> List[str]:
    t = str(text or "")
    cond = ["中军低开低走或核心股承接失败", "题材资金切片从流入转为流出", "后排冲高回落/A杀扩散"]
    if any(k in t for k in ["公告", "财报", "订单", "合作", "受益", "产业链"]):
        cond += ["公司公告/财报无法验证该逻辑", "公司澄清、否认或主营占比过低"]
    if any(k in t for k in ["K线", "支撑", "压力", "突破", "中枢", "背驰"]):
        cond += ["跌破关键支撑或突破后放量回落", "技术结构与预期方向相反"]
    if any(k in t for k in ["打板", "一字", "尾盘", "撤单", "高标"]):
        cond += ["高标负反馈扩大", "竞价强转弱或开盘快速砸盘"]
    out=[]
    for x in cond:
        if x not in out: out.append(x)
    return out[:8]


def _viewpoint_record(sid: str, title: str, text: str, source_rel: str, analysis: Dict[str, Any], stocks: List[Dict[str, Any]]) -> Dict[str, Any]:
    themes = analysis.get("themes") or []
    primary_stock = stocks[0] if stocks else {}
    confidence = int(analysis.get("confidence") or 0)
    truth = str(analysis.get("truth_status") or "待验证")
    status = "待验证"
    if "证伪" in truth:
        status = "待证伪复核"
    elif confidence >= 70 and "正式" in truth:
        status = "待二次验证"
    kind = _claim_kind(text)
    return {
        "id": "vp_" + hashlib.sha1((sid + title + text[:120]).encode("utf-8")).hexdigest()[:16],
        "ts": now_iso(),
        "trade_date": today(),
        "title": title,
        "kind": kind,
        "status": status,
        "truth_status": truth,
        "confidence": confidence,
        "primary_category": analysis.get("primary_category"),
        "stock_code": primary_stock.get("代码") or "",
        "stock_name": primary_stock.get("名称") or "",
        "themes": themes[:5],
        "summary": re.sub(r"\s+", " ", text.strip())[:260],
        "claims": (analysis.get("claims") or [])[:6],
        "validation_conditions": _validation_conditions(text, analysis),
        "invalidation_conditions": _invalidation_conditions(text, analysis),
        "source": source_rel,
        "next_action_cn": "先列入待验证，不进入长期规则；用公告/资金/走势/财报二次确认。",
        "safety_cn": "观点验证只做研究复盘，不自动买卖。",
    }


def _latest_viewpoints(base: Path, limit: int = 500) -> List[Dict[str, Any]]:
    path = base / "data" / "review_queue" / "viewpoints.jsonl"
    rows = list(reversed(read_jsonl(path, limit=2000)))
    latest: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        vid = str(r.get("id") or "")
        if not vid:
            continue
        latest[vid] = r
    arr = sorted(latest.values(), key=lambda x: str(x.get("updated_at") or x.get("ts") or ""), reverse=True)
    return arr[:limit]


def verification_suite(root: Path) -> Dict[str, Any]:
    base = wiki_root(root)
    rows = _latest_viewpoints(base, limit=600)
    pending = [r for r in rows if str(r.get("status") or "").startswith("待") or str(r.get("status") or "") in ("个人假设", "传闻待验证")]
    verified = [r for r in rows if str(r.get("status") or "") in ("已验证", "部分验证", "高胜率经验")]
    invalidated = [r for r in rows if str(r.get("status") or "") in ("已证伪", "低胜率误区", "失效") or "证伪" in str(r.get("status") or "")]
    today_pending = [r for r in pending if str(r.get("trade_date") or "") == today()]
    high_value = [r for r in verified if int(r.get("confidence") or 0) >= 65][:50]
    low_value = [r for r in invalidated][:50]
    by_kind: Dict[str, int] = {}
    for r in rows:
        k = str(r.get("kind") or "待分类")
        by_kind[k] = by_kind.get(k, 0) + 1
    kind_rows = [{"类型": k, "数量": v, "处理": ("优先复核" if k in ("个人假设", "传闻线索") else "正常归档")} for k, v in sorted(by_kind.items(), key=lambda kv: kv[1], reverse=True)]
    return {
        "ok": True,
        "version": VERSION,
        "root": str(base),
        "summary": {
            "total": len(rows),
            "pending": len(pending),
            "today_pending": len(today_pending),
            "verified": len(verified),
            "invalidated": len(invalidated),
            "high_value": len(high_value),
            "low_value": len(low_value),
        },
        "pending_today": today_pending[:60],
        "pending": pending[:120],
        "verified": verified[:80],
        "invalidated": invalidated[:80],
        "high_value": high_value[:50],
        "low_value": low_value[:50],
        "kind_rows": kind_rows,
        "workflow_cn": [
            "写入资料/复盘 → 自动拆事实/假设/验证/证伪条件。",
            "待验证观点只参与复盘和提醒，不直接参与买卖判断。",
            "盘后或T+1/T+3/T+5可手动标记已验证、部分验证、已证伪。",
            "多次验证成功再进入长期记忆和策略权重；多次证伪进入低胜率误区。",
        ],
    }


def update_viewpoint_status(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    base = wiki_root(root)
    vid = str(payload.get("id") or "").strip()
    status = str(payload.get("status") or "").strip() or "待验证"
    note = str(payload.get("note") or "").strip()
    if not vid:
        return {"ok": False, "version": VERSION, "error": "missing_id", "message_cn": "缺少观点ID。"}
    rows = _latest_viewpoints(base, limit=2000)
    target = next((r for r in rows if str(r.get("id")) == vid), None)
    if not target:
        return {"ok": False, "version": VERSION, "error": "not_found", "id": vid, "message_cn": "没有找到该观点。"}
    new = dict(target)
    new.update({"status": status, "verify_note": note, "updated_at": now_iso(), "verify_source": "manual_user"})
    append_jsonl(base / "data" / "review_queue" / "viewpoints.jsonl", new)
    append_jsonl(base / "data" / "review_queue" / "viewpoint_updates.jsonl", {"ts": now_iso(), "id": vid, "status": status, "note": note})
    if status in ("已验证", "高胜率经验"):
        append_jsonl(base / "data" / "brain" / "memory.jsonl", {"id": "mem_" + hashlib.sha1((vid + status).encode("utf-8")).hexdigest()[:16], "ts": now_iso(), "type": "validated_viewpoint", "title": target.get("title"), "category": target.get("primary_category"), "truth_status": status, "summary": target.get("summary"), "source": target.get("source"), "status": "active"})
    if status in ("已证伪", "低胜率误区", "失效"):
        p = base / "wiki" / "证伪" / (today() + "_" + safe_name(target.get("title") or vid) + ".md")
        append_wiki_section(p, str(target.get("title") or vid), "证伪/低胜率记录：" + (note or target.get("summary") or ""), str(target.get("source") or "manual"), {"primary_category": "风险/证伪", "truth_status": status, "confidence": target.get("confidence")})
    return {"ok": True, "version": VERSION, "id": vid, "status": status, "row": new, "message_cn": "观点状态已更新，并已写入验证轨迹。"}

def recent_files(base: Path, pattern: str, limit: int = 20) -> List[Dict[str, Any]]:
    rows=[]
    try:
        files=sorted(base.glob(pattern), key=lambda p:p.stat().st_mtime, reverse=True)[:limit]
        for i,p in enumerate(files,1):
            txt=read_text(p)
            rows.append({"序号":i,"文件":p.name,"路径":str(p.relative_to(base)).replace("\\","/"),"更新时间":datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),"摘要":re.sub(r"\s+"," ",txt.replace("---",""))[:120]})
    except Exception:
        pass
    return rows


def suite(root: Path) -> Dict[str, Any]:
    base=wiki_root(root)
    raw=recent_files(base,"raw/**/*.md",20)
    wiki=recent_files(base,"wiki/**/*.md",30)
    facts=read_jsonl(base/"data"/"facts"/"temporal_edges.jsonl",50)
    brain=read_jsonl(base/"data"/"brain"/"memory.jsonl",50)
    links=read_jsonl(base/"data"/"graph"/"links.jsonl",50)
    counts=[]
    for d in ["wiki/股票","wiki/概念","wiki/行业","wiki/事件","wiki/策略","wiki/复盘","wiki/证伪","raw/日复盘","data/facts","data/brain"]:
        p=base/d
        counts.append({"目录":d,"文件/记录数":len(list(p.glob("**/*"))) if p.exists() and p.is_dir() else 0,"用途":_dir_note(d)})
    return {"ok": True,"version":VERSION,"root":str(base),"summary":{"raw_count":len(list((base/"raw").glob("**/*.md"))),"wiki_count":len(list((base/"wiki").glob("**/*.md"))),"fact_count":len(facts),"brain_count":len(brain),"link_count":len(links)},"counts":counts,"recent_raw":raw,"recent_wiki":wiki,"facts":facts[:20],"brain":brain[:20],"links":links[:20],"principles_cn":["raw原始资料不可变，只追加新资料。","正式wiki按股票/概念/行业/事件/策略归档。","事实账本记录可过期/可证伪事实，状态包括active/pending/invalidated。","长期记忆记录你的纠错、纪律、复盘经验。","AI分析只能读取证据包并输出待验证结论，不自动下单。"]}


def _dir_note(d: str) -> str:
    return {"wiki/股票":"个股归档","wiki/概念":"题材/概念归档","wiki/行业":"产业链归档","wiki/事件":"政策/公告/新闻事件","wiki/策略":"交易规则/策略沉淀","wiki/复盘":"日复盘正式页","wiki/证伪":"反证/辟谣/失败案例","raw/日复盘":"每日原始输入","data/facts":"时序事实账本","data/brain":"长期记忆/纠错"}.get(d,"知识库目录")


def search(root: Path, q: str, limit: int = 30) -> Dict[str, Any]:
    base=wiki_root(root)
    q=str(q or "").strip()
    if not q:
        return {"ok":True,"version":VERSION,"query":q,"count":0,"items":[]}
    items=[]
    for p in list((base/"wiki").glob("**/*.md"))+list((base/"raw").glob("**/*.md")):
        txt=read_text(p)
        score=0
        if q in p.name: score+=5
        if q in txt: score+=3+min(10,txt.count(q))
        if score:
            idx=txt.find(q)
            snippet=txt[max(0,idx-70):idx+160] if idx>=0 else txt[:200]
            items.append({"文件":p.name,"路径":str(p.relative_to(base)).replace("\\","/"),"分数":score,"摘要":re.sub(r"\s+"," ",snippet)})
    items=sorted(items,key=lambda x:x["分数"],reverse=True)[:limit]
    facts=[x for x in read_jsonl(base/"data"/"facts"/"temporal_edges.jsonl",200) if q in json.dumps(x,ensure_ascii=False)][:10]
    return {"ok":True,"version":VERSION,"query":q,"count":len(items),"items":items,"fact_hits":facts,"message_cn":"检索范围：wiki/raw/facts；用于复盘研究，不作为买卖建议。"}


def ask_packet(root: Path, q: str) -> Dict[str, Any]:
    sr=search(root,q,limit=12)
    base=wiki_root(root)
    brain=[x for x in read_jsonl(base/"data"/"brain"/"memory.jsonl",100) if not q or q in json.dumps(x,ensure_ascii=False)][:8]
    return {"ok":True,"version":VERSION,"query":q,"sources":{"wiki_raw":sr.get("items"),"facts":sr.get("fact_hits"),"brain":brain},"prompt":"请基于sources里的wiki/raw/facts/brain回答，必须区分事实、传闻、证伪、待验证；输出：结论、证据链、分歧/反证、后续验证、交易含义。","safety_cn":"私有知识库检索只做研究和复盘，不自动下单。"}


def doctor(root: Path) -> Dict[str, Any]:
    base=wiki_root(root)
    loose=[]
    for p in base.glob("wiki/*.md"):
        loose.append({"文件":p.name,"建议":"移动到 wiki/股票、wiki/概念、wiki/事件 或 wiki/复盘"})
    broken=[]
    for p in base.glob("wiki/**/*.md"):
        txt=read_text(p)
        for m in re.findall(r"\[\[([^\]]+)\]\]",txt):
            if "/" not in m:
                broken.append({"文件":str(p.relative_to(base)).replace("\\","/"),"链接":m,"建议":"使用 [[股票/名称]] 或 [[概念/名称]]"})
            if len(broken)>=50: break
    return {"ok":True,"version":VERSION,"root":str(base),"loose_root_pages":loose[:50],"mixed_links":broken[:50],"message_cn":"Wiki医生只做扫描建议，不自动改写。后续可增加一键备份后整理。"}

# ---- V20.2.12: Knowledge -> Observation candidates -----------------------
def _market_maps(rows: List[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    by_code: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, Dict[str, Any]] = {}
    for r in rows or []:
        code = str(r.get("code") or "").strip()
        name = str(r.get("name") or "").strip()
        if code:
            by_code[code] = r
        if name:
            by_name[name] = r
    return by_code, by_name


def _obs_grade(score: float, risk_hits: int, source_count: int) -> str:
    if risk_hits > 0 and score < 65:
        return "只做证伪观察"
    if score >= 86 and source_count >= 2:
        return "重点跟进"
    if score >= 68:
        return "观察跟进"
    return "线索池"


def _flatten_text(x: Any) -> str:
    if isinstance(x, list):
        return "；".join(str(i) for i in x if i)
    if isinstance(x, dict):
        return json.dumps(x, ensure_ascii=False)
    return str(x or "")


def observation_suite(root: Path, market_rows: List[Dict[str, Any]] | None = None, state: Dict[str, Any] | None = None, limit: int = 80) -> Dict[str, Any]:
    """Turn daily pasted reviews/wiki notes into an observation list.

    The suite is intentionally conservative: it ranks evidence and follow-up
    actions, but never emits buy/sell orders. Community reviews and rumors are
    kept as pending-validation samples until price/announcement/fund-flow data
    confirm or invalidate them.
    """
    base = wiki_root(root)
    if market_rows is None:
        market_rows, _ = data_store.read_market_rows(root)
    by_code, by_name = _market_maps(market_rows or [])
    viewpoints = _latest_viewpoints(base, limit=1200)
    facts = read_jsonl(base / "data" / "facts" / "temporal_edges.jsonl", 800)
    buckets: Dict[str, Dict[str, Any]] = {}
    unmatched: List[Dict[str, Any]] = []

    def add_stock(stock: Dict[str, Any], source: Dict[str, Any], source_kind: str) -> None:
        code = str(stock.get("代码") or stock.get("code") or "").strip()
        name = str(stock.get("名称") or stock.get("name") or "").strip()
        m = by_code.get(code) if code else by_name.get(name)
        if m:
            code = code or str(m.get("code") or "")
            name = name or str(m.get("name") or "")
        if not code and not name:
            return
        key = code or name
        b = buckets.setdefault(key, {"code": code, "name": name, "themes": [], "titles": [], "sources": [], "conditions": [], "invalids": [], "confidence_sum": 0, "confidence_count": 0, "official_hits": 0, "rumor_hits": 0, "risk_hits": 0, "source_kinds": {}, "market": m or {}})
        b["code"] = code or b.get("code") or ""
        b["name"] = name or b.get("name") or ""
        if m:
            b["market"] = m
        for th in (source.get("themes") or []):
            if th and th not in b["themes"]:
                b["themes"].append(th)
        title = str(source.get("title") or source.get("object") or source.get("summary") or "")[:120]
        if title and title not in b["titles"]:
            b["titles"].append(title)
        src = str(source.get("source") or source.get("id") or source_kind or "")
        if src and src not in b["sources"]:
            b["sources"].append(src)
        for c in source.get("validation_conditions") or []:
            if c and c not in b["conditions"]:
                b["conditions"].append(c)
        for c in source.get("invalidation_conditions") or []:
            if c and c not in b["invalids"]:
                b["invalids"].append(c)
        conf = int(source.get("confidence") or 0)
        if conf:
            b["confidence_sum"] += conf
            b["confidence_count"] += 1
        blob = json.dumps(source, ensure_ascii=False)
        if any(k in blob for k in ["公告", "财报", "交易所", "官方", "合同", "订单", "公司回复", "互动易"]):
            b["official_hits"] += 1
        if any(k in blob for k in ["传闻", "网传", "股吧", "社区", "小作文", "听说", "据说"]):
            b["rumor_hits"] += 1
        if any(k in blob for k in ["证伪", "澄清", "否认", "减持", "问询", "解禁", "退潮", "A杀"]):
            b["risk_hits"] += 1
        b["source_kinds"][source_kind] = b["source_kinds"].get(source_kind, 0) + 1

    for vp in viewpoints:
        text_blob = " ".join([str(vp.get("title") or ""), str(vp.get("summary") or ""), _flatten_text(vp.get("claims")), _flatten_text(vp.get("themes"))])
        stocks: List[Dict[str, Any]] = []
        if vp.get("stock_code") or vp.get("stock_name"):
            stocks.append({"代码": vp.get("stock_code") or "", "名称": vp.get("stock_name") or ""})
        for st in match_stocks(text_blob, market_rows or [], hints=[str(vp.get("stock_code") or ""), str(vp.get("stock_name") or "")], limit=10):
            if st not in stocks:
                stocks.append(st)
        if not stocks:
            unmatched.append({"来源": "观点", "标题": vp.get("title"), "题材": "、".join(vp.get("themes") or []), "摘要": vp.get("summary"), "处理": "未识别到明确股票，先按题材跟踪"})
        for st in stocks[:8]:
            add_stock(st, vp, "观点")

    # Facts may carry stock names as subject even if viewpoint extraction missed them.
    for fact in facts:
        subj = str(fact.get("subject") or "")
        obj = str(fact.get("object") or "")
        blob = subj + " " + obj
        stocks = match_stocks(blob, market_rows or [], hints=[subj], limit=6)
        if not stocks:
            continue
        pseudo = {
            "title": obj[:90],
            "summary": obj,
            "themes": [],
            "confidence": fact.get("confidence") or 0,
            "truth_status": fact.get("truth_status"),
            "source": fact.get("source"),
            "validation_conditions": ["用公告/财报/资金/走势二次确认该事实线索"],
            "invalidation_conditions": ["官方澄清、主营占比过低或市场资金不认可"],
        }
        for st in stocks[:4]:
            add_stock(st, pseudo, "事实账本")

    rows_out: List[Dict[str, Any]] = []
    for b in buckets.values():
        m = b.get("market") or {}
        avg_conf = (b["confidence_sum"] / b["confidence_count"]) if b["confidence_count"] else 50
        source_count = len(b.get("sources") or [])
        score = avg_conf + min(22, source_count * 5) + min(16, b["official_hits"] * 4) - min(20, b["rumor_hits"] * 4) - min(24, b["risk_hits"] * 7)
        rs = data_store.num(m.get("right_side_score"), None) if m else None
        if rs is not None:
            score += max(-8, min(10, (float(rs) - 55) / 4))
        score = round(max(0, min(100, score)), 1)
        themes = b.get("themes") or []
        if not themes and m:
            themes = [m.get("theme_cn") or m.get("theme") or "待确认"]
        reason_bits = []
        if b["official_hits"]:
            reason_bits.append(f"正式/准正式线索{b['official_hits']}条")
        if b["rumor_hits"]:
            reason_bits.append(f"传闻/社区线索{b['rumor_hits']}条")
        if source_count:
            reason_bits.append(f"资料提及{source_count}次")
        if not reason_bits:
            reason_bits.append("知识库资料提及")
        rows_out.append({
            "序号": 0,
            "代码": b.get("code") or "",
            "名称": b.get("name") or "",
            "题材": "、".join([str(x) for x in themes[:4] if x]) or "待确认",
            "观察评分": score,
            "观察等级": _obs_grade(score, b["risk_hits"], source_count),
            "资料数": source_count,
            "观点/事实": "、".join([f"{k}{v}" for k, v in (b.get("source_kinds") or {}).items()]),
            "可信度均值": round(avg_conf, 1),
            "现价": m.get("price") if m else "",
            "涨跌幅": data_store.pct(m.get("change_pct")) if m else "",
            "右侧评分": m.get("right_side_score") if m else "",
            "观察原因": "；".join(reason_bits + b.get("titles", [])[:2])[:260],
            "验证条件": "；".join(b.get("conditions", [])[:3])[:260],
            "证伪条件": "；".join(b.get("invalids", [])[:3])[:260],
            "跟进动作": "先加入观察，不追高；等主桶/中军/公告/资金确认" if score >= 60 else "仅保留线索，等待二次证据",
            "安全": "不自动买卖",
        })
    rows_out.sort(key=lambda x: (float(x.get("观察评分") or 0), int(x.get("资料数") or 0)), reverse=True)
    for i, r in enumerate(rows_out, 1):
        r["序号"] = i

    theme_counts: Dict[str, Dict[str, Any]] = {}
    for r in rows_out:
        for th in str(r.get("题材") or "").split("、"):
            th = th.strip()
            if not th or th == "待确认":
                continue
            t = theme_counts.setdefault(th, {"题材": th, "标的数": 0, "平均评分": 0.0, "代表标的": []})
            t["标的数"] += 1
            t["平均评分"] += float(r.get("观察评分") or 0)
            if len(t["代表标的"]) < 5:
                t["代表标的"].append(r.get("名称") or r.get("代码") or "-")
    theme_rows = []
    for t in theme_counts.values():
        n = max(1, int(t["标的数"]))
        theme_rows.append({"题材": t["题材"], "标的数": t["标的数"], "平均评分": round(t["平均评分"] / n, 1), "代表标的": "、".join(t["代表标的"]), "处理": "看是否成为主桶/资金持续"})
    theme_rows.sort(key=lambda x: (x["平均评分"], x["标的数"]), reverse=True)

    out = {
        "ok": True,
        "version": VERSION,
        "trade_date": today(),
        "summary": {"candidate_count": len(rows_out), "theme_count": len(theme_rows), "unmatched_count": len(unmatched), "viewpoint_count": len(viewpoints), "fact_count": len(facts)},
        "rows": rows_out[:limit],
        "theme_rows": theme_rows[:60],
        "unmatched_rows": unmatched[:80],
        "policy_cn": "AI观察池只把你发来的复盘/资料整理成待观察标的、验证条件和证伪条件；不连接券商、不自动下单、不把传闻当事实。",
        "next_actions_cn": ["先看题材是否进入主桶或连续加强", "再看个股是否有右侧结构和中军承接", "最后用公告/财报/公司回应排除伪受益", "高分也只进观察池，必须经过盘面验证"],
    }
    try:
        data_store.write_json(root / "data" / "knowledge_observation" / "latest.json", out)
    except Exception:
        pass
    return out


# ---- V20.2.17: AI + Market noise gate for Wiki -> observation pool ----------
def _safe_read_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists() and path.is_file():
            return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        return default
    return default


def _source_latest_payload(root: Path) -> Dict[str, Any]:
    """Collect local public-source/search evidence already fetched by StockMonitor.

    The system never pretends these are Level-2 or broker data.  They are public
    crawls, local snapshots, event backtest artifacts and proxy facts.  This is
    the market-search evidence pack used by the AI noise gate.
    """
    ds = root / "data_sources"
    cf_today = root / "data" / "concept_flow" / today()
    concept_latest = _safe_read_json(cf_today / "latest.json", {}) or _safe_read_json(cf_today / "1500.final.json", {}) or {}
    payload = {
        "risk_events": read_jsonl(ds / "risk_events.auto.jsonl", 300),
        "dragon_tiger": (_safe_read_json(ds / "dragon_tiger.auto.json", {}) or {}).get("items") or [],
        "etf_margin": (_safe_read_json(ds / "etf_margin.auto.json", {}) or {}).get("items") or [],
        "external_linkage": (_safe_read_json(ds / "external_linkage.auto.json", {}) or {}).get("items") or [],
        "futures_materials": (_safe_read_json(ds / "futures_materials.auto.json", {}) or {}).get("items") or [],
        "microstructure": (_safe_read_json(ds / "microstructure.auto.json", {}) or {}).get("items") or [],
        "concept_flow": concept_latest,
    }
    return payload


def _match_text_any(text: str, keys: List[str]) -> bool:
    t = str(text or "")
    return any(k and str(k) in t for k in keys)


def _theme_rank_from_state(state: Dict[str, Any] | None) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for i, b in enumerate(((state or {}).get("theme_buckets") or []), 1):
        th = str(b.get("题材") or b.get("theme") or "").strip()
        if th and th not in out:
            out[th] = i
    return out


def _concept_flow_points(theme_text: str, evidence: Dict[str, Any]) -> Tuple[int, List[str]]:
    points = 0
    notes: List[str] = []
    cf = evidence.get("concept_flow") or {}
    inflow = cf.get("top_inflow") or cf.get("rows") or []
    outflow = cf.get("top_outflow") or []
    themes = [x for x in re.split(r"[、,/，\s]+", str(theme_text or "")) if x]
    for r in inflow[:20]:
        name = str(r.get("concept") or r.get("题材") or r.get("name") or "")
        if any(th and (th in name or name in th) for th in themes):
            points += 10 if len(notes) < 1 else 4
            notes.append(f"资金流入匹配:{name}")
            break
    for r in outflow[:20]:
        name = str(r.get("concept") or r.get("题材") or r.get("name") or "")
        if any(th and (th in name or name in th) for th in themes):
            points -= 12
            notes.append(f"资金流出匹配:{name}")
            break
    return points, notes[:4]


def _market_confirm_score(candidate: Dict[str, Any], state: Dict[str, Any] | None, evidence: Dict[str, Any]) -> Dict[str, Any]:
    code = str(candidate.get("代码") or "").strip()
    name = str(candidate.get("名称") or "").strip()
    theme = str(candidate.get("题材") or "")
    keys = [x for x in [code, name] if x]
    score = 0
    notes: List[str] = []
    risks: List[str] = []
    m = candidate.get("_market") or {}
    # Theme/main bucket confirmation.
    ranks = _theme_rank_from_state(state)
    for th in [x for x in re.split(r"[、,/，\s]+", theme) if x]:
        rk = ranks.get(th)
        if rk and rk <= 3:
            score += 16; notes.append(f"主桶Top{rk}:{th}"); break
        if rk and rk <= 8:
            score += 8; notes.append(f"题材Top{rk}:{th}"); break
    cp, cn = _concept_flow_points(theme, evidence)
    score += cp; notes += cn
    # Right-side/market snapshot confirmation.
    rs = data_store.num(m.get("right_side_score"), None) if m else None
    if rs is not None:
        if rs >= 75: score += 14; notes.append("右侧评分高")
        elif rs >= 62: score += 7; notes.append("右侧结构尚可")
        elif rs < 48: score -= 8; risks.append("右侧评分偏弱")
    chg = data_store.num(m.get("change_pct"), None) if m else None
    if chg is not None:
        if chg >= 3: score += 5; notes.append("价格有主动反应")
        elif chg <= -3: score -= 8; risks.append("当日价格弱反馈")
    amt = data_store.num(m.get("amount"), None) if m else None
    if amt is not None and amt >= 1_000_000_000:
        score += 5; notes.append("成交额达到核心观察量级")
    # Public search / announcement / dragon tiger evidence.
    risk_hits = []
    for r in evidence.get("risk_events") or []:
        blob = json.dumps(r, ensure_ascii=False)
        if _match_text_any(blob, keys):
            risk_hits.append(r)
    if risk_hits:
        score -= min(28, 10 + 5 * len(risk_hits))
        risks.append("公告/监管/减持/问询风险命中" + str(len(risk_hits)))
    dt_hits = []
    for r in evidence.get("dragon_tiger") or []:
        blob = json.dumps(r, ensure_ascii=False)
        if _match_text_any(blob, keys):
            dt_hits.append(r)
    if dt_hits:
        score += 4
        notes.append("龙虎榜/异动公开数据命中")
    # Market regime.
    metrics = (state or {}).get("market_metrics") or {}
    risk_score = data_store.num(metrics.get("risk_score"), 0) or 0
    temp = data_store.num(metrics.get("temperature"), 50) or 50
    if risk_score >= 70:
        score -= 10; risks.append("市场风险分过高")
    if temp >= 65:
        score += 4; notes.append("市场温度支持观察")
    elif temp < 40:
        score -= 5; risks.append("市场温度偏低")
    return {"market_score_delta": score, "market_notes": notes[:8], "market_risks": risks[:8], "risk_event_hits": risk_hits[:5], "dragon_tiger_hits": dt_hits[:5]}


def _noise_level(final_score: float, row: Dict[str, Any], market_eval: Dict[str, Any]) -> Tuple[str, str]:
    risk_text = " ".join([str(row.get("证伪条件") or ""), str(row.get("观察原因") or ""), " ".join(market_eval.get("market_risks") or [])])
    source_count = int(row.get("资料数") or 0)
    rumor_only = ("传闻" in risk_text or "小作文" in risk_text or "股吧" in risk_text) and source_count <= 1
    if final_score >= 86 and not market_eval.get("market_risks"):
        return "S级重点观察", "进明日重点，只等盘面验证，不追高"
    if final_score >= 72:
        return "A级计划观察", "进入计划池，必须满足确认条件"
    if final_score >= 55 and not rumor_only:
        return "B级线索观察", "只留线索，等市场/公告二次确认"
    return "噪音/归档", "默认隐藏，不进盘中重点"


def _build_ai_noise_prompt(packet: Dict[str, Any]) -> str:
    data = json.dumps(packet, ensure_ascii=False, separators=(",", ":"))[:26000]
    return (
        "你是A股职业级观察池噪音过滤器。用户风格：右侧、龙头、极短，不做左侧。"
        "请基于Wiki资料、市场快照、公开搜索/公告/资金/事件回测证据，过滤噪音。"
        "不要给买卖指令，不要保证收益。只输出JSON，不要Markdown。JSON格式："
        "{\"summary_cn\":\"...\",\"items\":[{\"code\":\"000001\",\"name\":\"示例\",\"ai_level\":\"S级重点观察/A级计划观察/B级线索观察/噪音归档\",\"ai_keep\":true,\"ai_reason\":\"...\",\"ai_validation\":\"...\",\"ai_invalidation\":\"...\"}],\"hidden_noise_rule_cn\":\"...\"}。"
        "判定原则：资料提到不等于可观察；必须看主桶、成交、右侧结构、公告真伪、风险事件、同类事件回测。\n\n"
        f"证据包JSON：{data}"
    )


def _extract_json_object(text: str) -> Dict[str, Any] | None:
    if not text:
        return None
    s = text.strip()
    # remove fenced code if present
    s = re.sub(r"^```(?:json)?", "", s).strip()
    s = re.sub(r"```$", "", s).strip()
    start = s.find("{")
    end = s.rfind("}")
    if start >= 0 and end > start:
        try:
            obj = json.loads(s[start:end+1])
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
    return None


def _ai_noise_filter(root: Path, packet: Dict[str, Any], enabled: bool) -> Dict[str, Any]:
    if not enabled:
        return {"enabled": False, "ok": False, "message_cn": "未启用外部AI，已使用本地规则过滤。"}
    try:
        from .ai_review import call_external_ai
        prompt = _build_ai_noise_prompt(packet)
        res = call_external_ai(root, prompt)
        parsed = _extract_json_object(str(res.get("text") or "")) if res.get("ok") else None
        return {"enabled": True, "ok": bool(parsed), "provider": res.get("provider"), "model": res.get("model"), "parsed": parsed, "raw_text": (res.get("text") or "")[:6000], "message_cn": "AI噪音过滤完成。" if parsed else (res.get("message_cn") or "AI未返回可解析JSON，已保留本地规则结果。")}
    except Exception as exc:
        return {"enabled": True, "ok": False, "error": f"{type(exc).__name__}: {exc}", "message_cn": "AI噪音过滤失败，已使用本地规则过滤。"}


def noise_gate_suite(root: Path, market_rows: List[Dict[str, Any]] | None = None, state: Dict[str, Any] | None = None, *, use_ai: bool = False, crawl: bool = False, limit: int = 120) -> Dict[str, Any]:
    """AI + market evidence noise gate for Wiki-imported candidates.

    Pipeline:
    Wiki/raw notes -> local observation extraction -> public market search/crawl ->
    market confirmation -> optional external AI judge -> S/A/B/hidden pools.
    """
    if market_rows is None:
        market_rows, _ = data_store.read_market_rows(root)
    crawl_result = None
    if crawl:
        try:
            from . import public_crawler
            crawl_result = public_crawler.run_crawlers(root, targets=["finflow", "risk_events", "dragon_tiger", "etf_margin", "microstructure"], timeout=7.0)
        except Exception as exc:
            crawl_result = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "message_cn": "公开源采集失败，使用本地已有缓存。"}
    obs = observation_suite(root, market_rows, state or {}, limit=limit)
    by_code, by_name = _market_maps(market_rows or [])
    evidence = _source_latest_payload(root)
    enriched: List[Dict[str, Any]] = []
    for row in obs.get("rows") or []:
        code = str(row.get("代码") or "").strip()
        name = str(row.get("名称") or "").strip()
        m = by_code.get(code) if code else by_name.get(name, {})
        row2 = dict(row)
        row2["_market"] = m or {}
        me = _market_confirm_score(row2, state or {}, evidence)
        base_score = float(row2.get("观察评分") or 0)
        final_score = round(max(0, min(100, base_score + me.get("market_score_delta", 0))), 1)
        level, action = _noise_level(final_score, row2, me)
        row2.update({
            "AI过滤等级": level,
            "过滤后评分": final_score,
            "市场验证": "；".join(me.get("market_notes") or []) or "待市场确认",
            "风险扣分": "；".join(me.get("market_risks") or []) or "无明显命中",
            "过滤动作": action,
            "公开证据": f"风险公告{len(me.get('risk_event_hits') or [])}｜龙虎榜{len(me.get('dragon_tiger_hits') or [])}",
            "AI结论": "本地规则初筛",
        })
        row2.pop("_market", None)
        enriched.append(row2)
    # Optional external AI second opinion and overrides.
    packet = {
        "version": VERSION,
        "generated_at": now_iso(),
        "trade_date": today(),
        "user_style_cn": "右侧、龙头、极短；不做左侧；传闻只做线索；必须有证伪条件。",
        "market_metrics": (state or {}).get("market_metrics") or {},
        "theme_buckets": ((state or {}).get("theme_buckets") or [])[:12],
        "event_backtest_summary": ((state or {}).get("event_backtest") or {}).get("summary_rows") or [],
        "public_search_evidence_summary": {
            "risk_events_count": len(evidence.get("risk_events") or []),
            "dragon_tiger_count": len(evidence.get("dragon_tiger") or []),
            "concept_flow_source": (evidence.get("concept_flow") or {}).get("source_type") or (evidence.get("concept_flow") or {}).get("source"),
        },
        "candidates": [{k:v for k,v in r.items() if k not in ("安全",)} for r in enriched[:50]],
    }
    ai_res = _ai_noise_filter(root, packet, bool(use_ai))
    overrides: Dict[str, Dict[str, Any]] = {}
    if ai_res.get("ok") and isinstance((ai_res.get("parsed") or {}).get("items"), list):
        for item in (ai_res.get("parsed") or {}).get("items") or []:
            if not isinstance(item, dict):
                continue
            key = str(item.get("code") or item.get("name") or "").strip()
            if key:
                overrides[key] = item
    for r in enriched:
        ov = overrides.get(str(r.get("代码") or "")) or overrides.get(str(r.get("名称") or ""))
        if ov:
            lvl = str(ov.get("ai_level") or r.get("AI过滤等级") or "")
            keep = ov.get("ai_keep")
            if lvl:
                r["AI过滤等级"] = lvl
            r["AI结论"] = str(ov.get("ai_reason") or "AI二次过滤保留")[:260]
            if ov.get("ai_validation"):
                r["验证条件"] = str(ov.get("ai_validation"))[:260]
            if ov.get("ai_invalidation"):
                r["证伪条件"] = str(ov.get("ai_invalidation"))[:260]
            if keep is False or "噪音" in lvl:
                r["过滤动作"] = "AI建议隐藏归档，不进盘中重点"
            elif "S" in lvl:
                r["过滤动作"] = "AI建议进重点观察，仍需盘面触发"
            elif "A" in lvl:
                r["过滤动作"] = "AI建议进计划观察，等待确认"
    def has_level(r: Dict[str, Any], key: str) -> bool:
        return key in str(r.get("AI过滤等级") or "")
    focus = [r for r in enriched if has_level(r, "S级")]
    plan = [r for r in enriched if has_level(r, "A级")]
    clue = [r for r in enriched if has_level(r, "B级") or "线索" in str(r.get("AI过滤等级") or "")]
    hidden = [r for r in enriched if "噪音" in str(r.get("AI过滤等级") or "") or "归档" in str(r.get("AI过滤等级") or "")]
    # Keep final visible rows in a strict order.
    visible = focus + plan + clue
    out = {
        "ok": True,
        "version": VERSION,
        "trade_date": today(),
        "generated_at": now_iso(),
        "ai_enabled": bool(use_ai),
        "crawl_requested": bool(crawl),
        "crawl_result": crawl_result,
        "summary": {
            "raw_candidates": len(obs.get("rows") or []),
            "focus_count": len(focus),
            "plan_count": len(plan),
            "clue_count": len(clue),
            "hidden_noise_count": len(hidden),
            "ai_ok": bool(ai_res.get("ok")),
        },
        "focus_rows": focus[:30],
        "plan_rows": plan[:50],
        "clue_rows": clue[:80],
        "hidden_noise_rows": hidden[:80],
        "visible_rows": visible[:limit],
        "theme_rows": obs.get("theme_rows") or [],
        "unmatched_rows": obs.get("unmatched_rows") or [],
        "ai_result": ai_res,
        "policy_cn": "AI噪音过滤器会结合Wiki资料、市场快照、公开搜索/公告/资金、事件回测和你的右侧风格，只输出观察分级，不输出买卖指令。",
        "workflow_cn": ["Wiki资料入库", "本地提取标的/题材/验证条件", "公开源搜索与市场快照验证", "AI二次过滤噪音", "只把S/A/B进入明日观察，噪音默认隐藏"],
        "safety_cn": "不连接券商、不读取账户、不自动下单；公开搜索失败时会降级为本地规则过滤。",
    }
    try:
        data_store.write_json(root / "data" / "knowledge_observation" / "noise_gate_latest.json", out)
    except Exception:
        pass
    return out
