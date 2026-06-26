# -*- coding: utf-8 -*-
"""StockMonitor V20 professional core server.

Clean entry point.  No inheritance from V19 UI/server layers.
"""
from __future__ import annotations

import json
import os
import socket
import urllib.parse
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict

from . import BUILD_VERSION, VERSION
from . import data_store
from .feature_engine import build_workbench, source_health
from . import public_crawler
from .strategy_lab import register_current_signals, strategy_lab_suite, run_backtest
from .event_backtester import event_backtest_suite, archive_current_snapshot, auto_event_backtest
from .legacy_assets import legacy_assets_suite, personal_workbench, rule_library_suite, report_templates_suite, theme_dictionary_suite
from .alpha_playbook import generate_daily_report, deep_research_templates, official_source_watchlist
from .closed_loop import closed_loop_suite, personal_portfolio_suite, update_signal_labels, signal_scorecard, live_week_plan, append_journal
from .concept_replay import capture_concept_flow_slice, replay_suite as concept_replay_suite, append_concept_flow_signals, start_background_capture, stop_background_capture, capture_status, probe_finflow
from .ai_review import ai_review_center, build_ai_packet, generate_ai_review, commit_ai_review_signals, test_external_ai
from . import settings
from . import private_wiki
from . import snapshot_archiver
from . import personal_editor
from . import trw_bridge
from .visual_report import visual_report_suite, generate_visual_report, safe_report_path
from . import market_calendar
from . import global_macro
from . import morning_validator

DISPLAY_TAGLINE = "R9全球宏观七日雷达｜花旗观点权重｜早盘验证｜V20.2.18"
DEFAULT_PORT = 8186


def dumps(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")


def root_dir() -> Path:
    return Path(os.environ.get("SM_ROOT") or os.getcwd()).resolve()


def read_jsonl_file(path: Path, limit: int = 200) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        if not path.exists():
            return rows
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        for line in reversed(lines):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    rows.append(obj)
            except Exception:
                continue
            if len(rows) >= limit:
                break
    except Exception:
        return rows
    return rows


def build_state(root: Path, limit: int = 80) -> Dict[str, Any]:
    rows, meta = data_store.read_market_rows(root)
    state = build_workbench(root, rows, meta, limit=limit)
    state["version"] = VERSION
    state["build_version"] = BUILD_VERSION
    state["display_tagline"] = DISPLAY_TAGLINE
    state["root"] = str(root)
    # V20.2.13: selected migration of valuable V19 assets.
    # This is config/template-only; no old server modules are imported.
    state["legacy_assets"] = legacy_assets_suite(root)
    state["personal_workbench"] = personal_workbench(root)
    state["personal_editor"] = personal_editor.suite(root)
    state["rule_library"] = rule_library_suite(root)
    state["report_templates"] = report_templates_suite(root)
    state["theme_dictionary"] = theme_dictionary_suite(root)
    # V20.2.13: closed-loop layer. Personal watchlist/positions/plans are linked
    # to the current market snapshot, risk gates and signal labels.
    state["portfolio_suite"] = personal_portfolio_suite(root, rows, state)
    state["closed_loop"] = closed_loop_suite(root, rows, state)
    state["signal_scorecard"] = state["closed_loop"].get("scorecard") or {}
    state["live_week_plan"] = state["closed_loop"].get("pilot") or {}
    # V20.2.13: concept-flow replay, AI review center and private RAG wiki.
    state["concept_replay"] = concept_replay_suite(root, rows, state, auto_virtual=True)
    state["ai_review_center"] = ai_review_center(root, rows, state)
    state["event_backtest"] = event_backtest_suite(root, rows, state)
    state["auto_snapshot"] = snapshot_archiver.snapshot_suite(root)
    state["settings_suite"] = settings.settings_suite(root)
    state["private_wiki"] = private_wiki.suite(root)
    state["knowledge_observation"] = private_wiki.observation_suite(root, rows, state)
    state["knowledge_noise_gate"] = private_wiki.noise_gate_suite(root, rows, state, use_ai=False, crawl=False)
    state["global_macro"] = global_macro.suite(root, rows, state)
    state["morning_validator"] = morning_validator.suite(root, rows, state)
    state["viewpoint_verification"] = private_wiki.verification_suite(root)
    state["visual_report"] = visual_report_suite(root)
    state["market_derivatives"] = market_calendar.suite(root, rows, state)
    return state


HTML = r'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>StockMonitor V20 职业核心版</title>
<style>
:root{--bg:#07111f;--panel:#0e1b2f;--panel2:#101f36;--line:#203755;--text:#eaf2ff;--muted:#8fa5bf;--cyan:#48d7ff;--green:#48e08f;--yellow:#ffd166;--red:#ff6b6b;--blue:#7aa2ff}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(180deg,#081326,#050b15);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",Arial,sans-serif;font-size:14px}
.top{position:sticky;top:0;z-index:6;background:rgba(7,17,31,.97);border-bottom:1px solid var(--line);padding:10px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}.brand{font-weight:800;color:#fff;font-size:17px}.pill{border:1px solid var(--line);background:#0b172a;border-radius:999px;padding:6px 10px;color:var(--muted)}.pill.green{color:var(--green);border-color:#1c7f54}.pill.warn{color:var(--yellow);border-color:#83651e}.pill.red{color:var(--red);border-color:#8b3333}.spacer{flex:1}.search{display:flex;gap:6px}.search input{width:240px;background:#07111f;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px}
button{background:#173154;color:#eaf2ff;border:1px solid #2b4a70;border-radius:8px;padding:8px 10px;cursor:pointer}button.primary{background:#0b6b8d;border-color:#20b8e7}button.good{background:#0d7049;border-color:#24c783}button.danger{background:#74303b;border-color:#d45565}button:hover{filter:brightness(1.14)}
.navrow{position:sticky;top:58px;z-index:5;width:100%;background:rgba(8,22,41,.98);border-bottom:1px solid var(--line);padding:8px 14px;display:flex;gap:8px;overflow-x:auto;overflow-y:hidden;white-space:nowrap}.navrow button{flex:0 0 auto;background:#0c1a2e;padding:8px 12px}.navrow button.active{background:#123a61;border-color:#3fb8ff;color:#fff;box-shadow:0 0 0 1px rgba(72,215,255,.18) inset}.navrow::-webkit-scrollbar{height:6px}.navrow::-webkit-scrollbar-thumb{background:#244463;border-radius:999px}
.statebar{position:sticky;top:108px;z-index:4;background:rgba(5,11,21,.94);border-bottom:1px solid #162a43;color:var(--muted);padding:7px 14px;display:flex;gap:8px;flex-wrap:wrap}.statebar span{border:1px solid #1c3555;background:#081629;border-radius:999px;padding:4px 8px}
.main{padding:16px;overflow:hidden;max-width:1920px;margin:0 auto}.hero{display:grid;grid-template-columns:repeat(6,minmax(120px,1fr));gap:10px;margin-bottom:12px}.card{background:linear-gradient(180deg,#10233d,#0b172a);border:1px solid var(--line);border-radius:12px;padding:12px;min-height:74px}.card b{display:block;color:var(--muted);font-size:12px;font-weight:500}.card .v{font-size:22px;font-weight:800;margin-top:8px}.green{color:var(--green)}.yellow{color:var(--yellow)}.red{color:var(--red)}.cyan{color:var(--cyan)}.blue{color:var(--blue)}.panel{background:rgba(14,27,47,.96);border:1px solid var(--line);border-radius:14px;padding:14px;margin-bottom:14px}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.title{display:flex;align-items:flex-end;gap:12px;margin-bottom:12px}.title h2{margin:0;font-size:22px}.muted{color:var(--muted)}.scroll{overflow:auto;max-height:560px}table{width:100%;border-collapse:collapse;min-width:760px}th,td{border-bottom:1px solid #1b314c;padding:8px 9px;text-align:left;white-space:nowrap}th{color:#9eb7d6;background:#0a1728;position:sticky;top:0}tr:hover{background:#10213a}.bar{height:10px;background:#0b172a;border:1px solid var(--line);border-radius:999px;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,#2dd4bf,#60a5fa)}.warnbox{background:#332515;border:1px solid #8a671b;color:#ffe0a3;border-radius:10px;padding:10px;margin:8px 0}.okbox{background:#102d23;border:1px solid #1a8a5a;color:#bdf7d7;border-radius:10px;padding:10px;margin:8px 0}.errbox{background:#34171b;border:1px solid #8b3333;color:#ffb4b4;border-radius:10px;padding:10px;margin:8px 0}pre{white-space:pre-wrap;word-break:break-all;background:#07111f;border:1px solid var(--line);border-radius:12px;padding:10px;max-height:500px;overflow:auto}.chartTip{position:fixed;display:none;z-index:9999;pointer-events:none;background:rgba(7,17,31,.96);border:1px solid #3fb8ff;border-radius:10px;padding:10px 12px;color:#eaf2ff;box-shadow:0 8px 28px rgba(0,0,0,.38);font-size:12px;line-height:1.55;white-space:pre;max-width:330px}.chartHint{color:#9eb7d6;font-size:12px;margin:6px 0 10px 0}.toast{position:fixed;right:16px;bottom:16px;background:#10233d;border:1px solid #2b4a70;border-radius:10px;padding:12px 14px;color:#fff;z-index:9;display:none}
.editgrid{display:grid;grid-template-columns:repeat(4,minmax(140px,1fr));gap:8px}.editgrid input,.editgrid select,.editgrid textarea{width:100%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px}.editgrid textarea{grid-column:span 2;min-height:38px}.opbtn{padding:5px 8px;margin-right:6px}.tiny{font-size:12px;color:#8fa5bf}
@media(max-width:1000px){.top{position:static}.navrow{position:static}.statebar{position:static}.brand{width:100%}.hero{grid-template-columns:repeat(2,1fr)}.grid2,.grid3{grid-template-columns:1fr}.search input{width:160px}.card .v{font-size:18px}}
</style></head><body>
<div class="top"><div class="brand">StockMonitor V20</div><span id="ver" class="pill">启动中</span><span id="status" class="pill warn">等待数据</span><span id="cur" class="pill">--</span><div class="spacer"></div><div class="search"><input id="q" placeholder="代码/名称/题材，如 昊华能源"><button onclick="doSearch()">搜索</button></div><button class="primary" onclick="refreshMarket()">刷新沪深A</button><button onclick="crawlAll()">采集公开源</button><button onclick="toggleAuto()" id="autoBtn">智能刷新:关</button></div>
<nav class="navrow" id="nav"></nav><div class="statebar" id="statebar"><span>状态加载中</span></div><main class="main" id="view"></main><div class="toast" id="toast"></div>
<script>
let state=null, lastGoodState=null, active=localStorage.getItem('SM20_PAGE')||'cockpit', autoTimer=null, autoOn=localStorage.getItem('SM20_AUTO')==='1', autoBusy=false, showAdvanced=localStorage.getItem('SM20_ADVANCED')==='1', smFetchSeq=0;
// V20.2.16: 常用风控聚合到一页；打板风控加入常用菜单；其他研究页收进“高级研究”。
const corePages=[['cockpit','职业驾驶舱'],['live_buy','现买盯盘'],['risk_hub','常用风控'],['market_derivatives','市场日历'],['global_macro','全球宏观'],['auction','打板风控'],['nextday_review','明日观察'],['noise_gate','AI过滤器'],['morning_validator','早盘验证'],['manual','手动记录'],['kline','专业图表'],['knowledge','知识入库'],['event_backtest','事件回测'],['visual_report','视觉报告'],['close_review','收盘复盘'],['settings','设置']];
const advancedPages=[['dashboard','旧盘中全景'],['morning','旧盘前'],['portfolio','自选持仓明细'],['knowledge_observation','AI观察池明细'],['concept_replay','资金回放'],['ai_review','AI复盘'],['viewpoints','观点验证'],['closed_loop','闭环'],['resonance','多维共振'],['bucket','主桶水位'],['alpha','Alpha窗口'],['playbook','操盘手模型'],['moneybag','钱袋/形态'],['daily','日报中心'],['research','深研模板'],['news','新闻源'],['timing','K线择时'],['event_chan','事件缠论'],['quant_exit','量化撤退'],['indicators','技术指标'],['flow','资金/题材'],['risk','风险闸门'],['strategy','量化策略'],['week_pilot','一周实盘'],['personal','个人档案'],['rules','规则库'],['review','复盘/计划'],['legacy','旧资产'],['industry','产业链'],['quality','质量/口径'],['sources','数据源'],['crawler','公开爬虫'],['signals','信号记录'],['stock','搜索结果'],['diagnostics','诊断']];
const allowedPages=corePages.concat(advancedPages).map(x=>x[0]);
if(['dashboard','morning','portfolio','knowledge_observation'].includes(active)) active='cockpit';
if(!allowedPages.includes(active)) active='cockpit';
function pages(){return showAdvanced?corePages.concat(advancedPages):corePages;}
function esc(x){return String(x==null?'':x).replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));}
function toast(msg){const t=document.getElementById('toast');t.textContent=msg;t.style.display='block';setTimeout(()=>t.style.display='none',2600)}
function isAbortLike(e){return e && (e.name==='AbortError' || String(e).includes('AbortError') || String(e).includes('signal is aborted'))}
async function fetchJson(url,ms=30000,opts={}){const ctrl=new AbortController();const id=setTimeout(()=>ctrl.abort('timeout'),ms);try{const r=await fetch(url,{signal:ctrl.signal,cache:'no-store'});const text=await r.text();let data={};try{data=text?JSON.parse(text):{}}catch(_){data={ok:false,error:text}}if(!r.ok)throw new Error(data.error||('HTTP '+r.status));return data}catch(e){if(isAbortLike(e)&&opts.silentAbort){return {ok:false,aborted:true,error:'request_aborted',message_cn:'请求已被新刷新替换，已保留上一份可用数据。'}}throw e}finally{clearTimeout(id)}}
async function postJson(url,payload,ms=30000,opts={}){const ctrl=new AbortController();const id=setTimeout(()=>ctrl.abort('timeout'),ms);try{const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload||{}),signal:ctrl.signal,cache:'no-store'});const text=await r.text();let data={};try{data=text?JSON.parse(text):{}}catch(_){data={ok:false,error:text}}if(!r.ok)throw new Error(data.error||('HTTP '+r.status));return data}catch(e){if(isAbortLike(e)&&opts.silentAbort){return {ok:false,aborted:true,error:'request_aborted',message_cn:'请求已被新刷新替换。'}}throw e}finally{clearTimeout(id)}}
function val(id){return (document.getElementById(id)?.value||'').trim()}
function setVal(id,v){let el=document.getElementById(id);if(el)el.value=(v==null?'':v)}
let personalEditIndex={watchlist:-1,positions:-1,plans:-1,trades:-1};
function card(k,v,c=''){return `<div class="card"><b>${esc(k)}</b><div class="v ${c}">${esc(v)}</div></div>`}
function cards(arr){return `<div class="hero">${arr.map(x=>card(x[0],x[1],x[2]||'')).join('')}</div>`}
function title(h,sub=''){return `<div class="title"><h2>${esc(h)}</h2><span class="muted">${esc(sub)}</span></div>`}
function table(name,rows,cols){rows=rows||[];if(!cols){cols=[];rows.slice(0,20).forEach(r=>Object.keys(r||{}).forEach(k=>{if(!cols.includes(k)&&cols.length<12)cols.push(k)}))}return `<div class="panel"><h3>${esc(name)} <span class="muted">${rows.length}</span></h3><div class="scroll"><table><thead><tr>${cols.map(c=>`<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${cols.map(c=>`<td>${esc(r&&r[c])}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="${cols.length||1}" class="muted">暂无数据；请刷新或采集公开源</td></tr>`}</tbody></table></div></div>`}
function pctNum(x){let v=parseFloat(String(x??'').replace('%','').replace(',',''));return isFinite(v)?v:0}
function topRows(rows,n=10){return (rows||[]).slice(0,n)}
function gateSummary(){let m=state.market_metrics||{}, b=state.theme_buckets||[], r=state.resonance||{};let risk=pctNum(m.risk_score), temp=pctNum(m.temperature), score=pctNum(r.score);let main=b[0]?.题材||'待确认';let txt='只观察';let cls='yellow';let reason=[];if(risk>=70){txt='禁止追高';cls='red';reason.push('风险分过高')}else if(risk>=58){txt='只许计划内试错';cls='yellow';reason.push('风险偏高')}else if((temp>=55||score>=60)&&main!=='待确认'){txt='允许计划内现买';cls='green';reason.push('市场/共振通过','主桶可识别')}else{txt='等待确认';cls='yellow';reason.push('温度或主桶不足')}return {txt,cls,main,risk,temp,score,reason:reason.join('；')||'等待快照'} }
function miniActionPanel(){let g=gateSummary();return `<div class="panel"><h3>现买门禁</h3><div class="${g.cls==='green'?'okbox':(g.cls==='red'?'errbox':'warnbox')}"><b>${esc(g.txt)}</b>｜主桶：${esc(g.main)}｜原因：${esc(g.reason)}</div><button class="primary" onclick="setPage('live_buy')">去现买盯盘</button> <button onclick="setPage('nextday_review')">看明日观察</button> <button onclick="setPage('kline')">专业图表确认</button> <button onclick="setPage('manual')">记录交易</button></div>`}

function riskHubRows(){let r=state.resonance||{},m=state.market_metrics||{},a=state.alpha_window||{},p=state.v29_v34_regime||{},cm=state.custom_indicator_model||{},q=state.quant_exit||{},au=state.auction_trap||{},md=state.market_derivatives||{},ms=md.summary||{};return [
 {'模块':'市场日历/衍生品','核心':ms.level||'-','状态':'7日事件'+(ms.event_7d||0)+'｜期货'+(ms.futures_pressure||'-')+'｜期权'+(ms.option_heat||'-'),'动作':ms.action_cn||'只作风控辅助','边界':'日历/期货/期权不是个股买点，只决定是否降级'},
 {'模块':'全球宏观/花旗','核心':((state.global_macro||{}).summary||{}).level||'-','状态':'7日事件'+(((state.global_macro||{}).summary||{}).event_7d||0)+'｜花旗'+(((state.global_macro||{}).summary||{}).citi_count||0),'动作':(((state.global_macro||{}).summary||{}).action_cn)||'只作宏观门禁辅助','边界':'FOMC/点阵图/CPI/PCE/非农/花旗观点只调权重，不直接做买点'},
 {'模块':'多维共振','核心':(r.score||0),'状态':r.regime_cn||'-','动作':r.action_cn||'-','边界':'决定今天能否进攻，不替代个股买点'},
 {'模块':'Alpha窗口','核心':'确认'+(a.best_window_count||0)+' / 过热'+(a.overheat_count||0),'状态':'题材水位Z分','动作':'右侧核心优先','边界':a.boundary_cn||'非买点，必须叠加主桶/资金/风控'},
 {'模块':'操盘手模型','核心':p.regime||'-','状态':'健康度 '+(p.health||0),'动作':p.position_cap||'-','边界':'仓位纪律和回测信号，禁止自动下单'},
 {'模块':'量化撤退','核心':q.exit_level||'-','状态':'风险样本 '+((q.risk_samples||[]).length),'动作':q.action_cn||'-','边界':'用于降仓/停手，不做左侧抄底'},
 {'模块':'风险闸门','核心':m.risk_score||0,'状态':m.regime_cn||'-','动作':m.stance_cn||'-','边界':'坏环境先过滤，个股强也降权'},
 {'模块':'打板风控','核心':au.has_real_auction_data?'竞价已接入':'无真实竞价','状态':'硬规则 '+((au.hard_rules||[]).length),'动作':'竞价先看陷阱','边界':au.boundary_cn||'无Level-2时只能做纪律清单和导入验证'}
]}
function renderRiskHub(){let r=state.resonance||{},m=state.market_metrics||{},a=state.alpha_window||{},p=state.v29_v34_regime||{},q=state.quant_exit||{},au=state.auction_trap||{};let g=gateSummary();let html=title('常用风控总览｜一页看完','把市场日历、股指期货、期权情绪、多维共振、打板风控合并展示；盘中不用一页页点');html+=cards([['交易门禁',g.txt,g.cls],['共振分',r.score||0,(r.score||0)>=65?'green':'yellow'],['Alpha窗口',(a.best_window_count||0)+' / 过热'+(a.overheat_count||0),'cyan'],['市场阶段',p.regime||'-',(p.regime==='BULL')?'green':(p.regime==='BEAR'?'red':'yellow')],['风险分',m.risk_score||0,(m.risk_score||0)>60?'red':'yellow'],['撤退级别',q.exit_level||'-',(q.exit_level==='强撤退')?'red':'yellow']]);let md=state.market_derivatives||{},ms=md.summary||{};html+=cards([['日历/衍生品',ms.level||'-',(ms.level==='红灯')?'red':(ms.level==='黄灯'?'yellow':'green')],['7日事件',ms.event_7d||0,'cyan'],['期货压力',ms.futures_pressure||'-','yellow'],['期权热度',ms.option_heat||'-',(ms.option_heat==='过热')?'red':'cyan'],['衍生风险分',ms.risk_score||0,(ms.risk_score||0)>=70?'red':'yellow'],['处理',ms.action_cn||'-','yellow']]);let gm=state.global_macro||{},gms=gm.summary||{};html+=cards([['全球宏观',gms.level||'-',(gms.level==='红灯')?'red':(gms.level==='黄灯'?'yellow':'green')],['宏观风险分',gms.risk_score||0,(gms.risk_score||0)>=70?'red':'yellow'],['全球7日事件',gms.event_7d||0,'cyan'],['花旗观点',gms.citi_count||0,'cyan'],['美股快照',gms.us_snapshot_ok?'已导入':'待导入',gms.us_snapshot_ok?'green':'yellow'],['宏观处理',gms.action_cn||'-','yellow']]);html+=`<div class="panel"><div class="${g.cls==='green'?'okbox':(g.cls==='red'?'errbox':'warnbox')}"><b>${esc(g.txt)}</b>｜主桶：${esc(g.main)}｜${esc(g.reason)}。盘中先看这页，再去现买盯盘和专业图表确认。</div><button class="primary" onclick="setPage('live_buy')">去现买盯盘</button> <button onclick="setPage('market_derivatives')">市场日历/衍生品</button> <button onclick="setPage('global_macro')">全球宏观/花旗</button> <button onclick="setPage('auction')">竞价/打板风控</button> <button onclick="setPage('kline')">专业图表确认</button> <button onclick="setPage('manual')">记录交易</button> <button onclick="refreshMarket()">刷新沪深A</button></div>`;html+=table('一页风控结论',riskHubRows(),['模块','核心','状态','动作','边界']);html+=table('未来30天风险日历',topRows(((state.market_derivatives||{}).calendar||{}).next_30d||[],12),['日期','剩余','事件','类型','星级','风险级别','影响','处理','来源']);html+=table('股指期货/机构对冲风向',(((state.market_derivatives||{}).futures_position||{}).rows)||[],['品种','净空','净多','较昨净空','状态','解读']);html+=table('期权情绪/宽基情绪探针',topRows((((state.market_derivatives||{}).option_sentiment||{}).rows)||[],10),['排名','名称','代码','最新价','涨跌幅','方向','热度','处理']);html+=table('打板/竞价硬规则',topRows(au.hard_rules||[],8),['规则','识别','风险','动作']);html+=table('竞价/高位陷阱观察',topRows(au.proxy_watch||[],10),['排名','代码','名称','题材','涨跌幅','成交额','陷阱等级','识别点','处理']);html+=table('风险闸门',topRows(state.risk_gates||[],8),['闸门','状态','分数','结论']);html+=table('量化撤退闸门',topRows(q.gates||[],8),['闸门','当前','状态','动作']);html+=table('Alpha题材窗口',topRows(a.rows||[],10),['排名','题材','桶位','水位','Z分','阶段','动作','风险','代表标的']);document.getElementById('view').innerHTML=html}


function renderGlobalMacro(){let gm=state.global_macro||{},s=gm.summary||{},cal=gm.calendar||{},us=gm.us_snapshot||{},br=gm.broker_views||{};let html=title('全球宏观七日雷达 / 花旗观点','FOMC、点阵图、CPI/PCE、非农、美股科技财报、美元美债和花旗/Citi观点；只调整门禁和观察权重，不给买卖指令')+cards([['综合级别',s.level||'-',(s.level==='红灯')?'red':(s.level==='黄灯'?'yellow':'green')],['宏观风险分',s.risk_score||0,(s.risk_score||0)>=70?'red':'yellow'],['未来7天事件',s.event_7d||0,'cyan'],['未来30天事件',s.event_30d||0,'cyan'],['花旗观点',s.citi_count||0,'cyan'],['美股快照',s.us_snapshot_ok?'已导入':'待导入',s.us_snapshot_ok?'green':'yellow']]);html+=`<div class="panel"><div class="${s.level==='红灯'?'errbox':(s.level==='黄灯'?'warnbox':'okbox')}"><b>${esc(s.level||'待确认')}</b>｜${esc(s.action_cn||'全球宏观只作市场环境辅助。')}</div><div class="warnbox">${esc(gm.policy_cn||'宏观和机构观点只做风险/观察权重，不替代A股主桶、竞价和右侧确认。')}</div><button class="primary" onclick="setPage('morning_validator')">去早盘验证</button> <button onclick="setPage('risk_hub')">回常用风控</button> <button onclick="setPage('market_derivatives')">A股市场日历</button> <button onclick="window.open('/api/global-macro-suite','_blank')">查看JSON</button></div>`;html+=table('三块总览',gm.rows||[],['模块','核心','状态','动作','边界']);html+=table('未来7天全球宏观/美股高相关事件',cal.next_7d||[],['日期','北京时间','剩余','事件','类型','星级','宏观风险','影响A股','影响题材','盘中门禁','来源']);html+=table('未来30天全球宏观/美股事件',cal.next_30d||[],['日期','北京时间','剩余','事件','类型','星级','宏观风险','影响A股','影响题材','盘中门禁','来源']);html+=table('花旗/Citi高权重观点',br.citi_rows||[],['日期','机构','标题','方向','置信度','权重','影响题材','A股处理','边界']);html+=table('机构观点合并池',topRows(br.rows||[],40),['日期','机构','标题','方向','置信度','权重','影响题材','A股处理','边界']);html+=table('美股/美元/美债快照',us.rows||[],['指标','数值','解读']);html+=table('如果没有导入日历，至少每日核对这些',cal.default_watchlist||[],['观察项','重要级别','影响链条','A股处理','需要导入']);html+=`<div class="panel"><h3>数据导入口径</h3><pre>${esc('全球宏观日历: stockmonitor_embedded/data_sources/global_macro_calendar.json 或 global_macro_calendar.auto.json\n花旗观点: data_sources/citi_views.json 或 broker_views.auto.json\n美股快照: data_sources/us_market_snapshot.json\n说明: 未导入时只显示待确认清单，不会冒充真实财经日历。')}</pre></div>`;document.getElementById('view').innerHTML=html}

function renderMarketDerivatives(){let md=state.market_derivatives||{},ms=md.summary||{},cal=md.calendar||{},fut=md.futures_position||{},opt=md.option_sentiment||{};let html=title('市场日历 / 衍生品风向','风险日历、股指期货净多净空、期权情绪只做环境确认，不作为个股买点')+cards([['综合级别',ms.level||'-',(ms.level==='红灯')?'red':(ms.level==='黄灯'?'yellow':'green')],['综合风险分',ms.risk_score||0,(ms.risk_score||0)>=70?'red':'yellow'],['未来7天事件',ms.event_7d||0,'cyan'],['未来30天事件',ms.event_30d||0,'cyan'],['期货压力',ms.futures_pressure||'-','yellow'],['期权热度',ms.option_heat||'-',(ms.option_heat==='过热')?'red':'green']]);html+=`<div class="panel"><div class="${ms.level==='红灯'?'errbox':(ms.level==='黄灯'?'warnbox':'okbox')}"><b>${esc(ms.level||'待确认')}</b>｜${esc(ms.action_cn||'只作市场环境辅助，不替代主桶和个股结构。')}</div><div class="warnbox">${esc(md.policy_cn||'本模块只做市场环境、波动窗口和衍生品情绪风控，不生成买卖指令。')}</div><button class="primary" onclick="crawlAll()">采集公开源</button> <button onclick="refreshMarket()">刷新沪深A</button> <button onclick="setPage('risk_hub')">回常用风控</button> <button onclick="setPage('global_macro')">全球宏观/花旗</button> <button onclick="window.open('/api/market-derivatives-suite','_blank')">查看JSON</button></div>`;html+=table('三块总览',md.rows||[],['模块','核心','状态','动作','边界']);html+=table('未来7天高相关事件',cal.next_7d||[],['日期','剩余','事件','类型','星级','风险级别','影响','处理','来源']);html+=table('未来30天市场日历',cal.next_30d||[],['日期','剩余','事件','类型','星级','风险级别','影响','处理','来源']);html+=table('股指期货/机构对冲风向',fut.rows||[],['品种','净空','净多','较昨净空','状态','解读']);html+=table('期权情绪/宽基情绪探针',opt.rows||[],['排名','名称','代码','最新价','涨跌幅','方向','热度','处理']);html+=`<div class="panel"><h3>数据导入口径</h3><pre>${esc('市场日历: stockmonitor_embedded/data_sources/market_calendar.json 或 market_calendar.auto.json\n股指期货持仓: data_sources/index_futures_position.auto.json 或 derivative_position.auto.json\n期权情绪: data_sources/option_sentiment.auto.json\n说明: 未导入时使用规则估算/待确认，不会冒充真实交易所数据。')}</pre></div>`;document.getElementById('view').innerHTML=html}

function compactPlanRows(){let p=state.portfolio_suite||{}, pe=state.personal_editor||{};let a=[];(p.linked_rows||[]).slice(0,12).forEach((r,i)=>a.push({'序号':i+1,'来源':r['在持仓']?'持仓':(r['在自选']?'自选':'计划'),'代码':r['代码'],'名称':r['名称'],'题材':r['题材'],'现价':r['现价'],'涨跌幅':r['涨跌幅'],'评分':r['评分'],'风险':r['风险']}));(pe.today_trades||[]).slice(0,4).forEach((r,i)=>a.push({'序号':'T'+(i+1),'来源':'今日交易','代码':r['代码'],'名称':r['名称'],'题材':'-','现价':r['成交价'],'涨跌幅':r['方向'],'评分':r['标签'],'风险':r['理由']}));return a}
function mergedWatchRows(){let ng=(state.knowledge_noise_gate||{}).visible_rows||[], obs=(state.knowledge_observation||{}).rows||[], top=state.top_candidates||[], ev=(state.event_backtest||{}).event_rows||[];let out=[];let sourceRows=ng.length?ng:obs;sourceRows.slice(0,12).forEach((r,i)=>out.push({'序号':i+1,'来源':ng.length?(r['AI过滤等级']||'AI过滤'):'AI观察','代码':r['代码'],'名称':r['名称'],'题材':r['题材'],'评分':r['过滤后评分']||r['观察评分'],'原因':r['AI结论']||r['观察原因'],'验证':r['验证条件'],'证伪':r['证伪条件']}));top.slice(0,8).forEach((r,i)=>out.push({'序号':'R'+(i+1),'来源':'右侧候选','代码':r['代码'],'名称':r['名称'],'题材':r['题材'],'评分':r['评分'],'原因':r['策略'],'验证':'主桶延续+放量承接','证伪':r['风险']}));ev.slice(0,8).forEach((r,i)=>out.push({'序号':'E'+(i+1),'来源':r['事件类型']||'事件','代码':r['代码'],'名称':r['名称'],'题材':r['题材'],'评分':r['score'],'原因':r['事件摘要'],'验证':r['门禁'],'证伪':'T+1/T+3回填'}));return out}

function nav(){let html=pages().map(p=>`<button class="${active===p[0]?'active':''}" onclick="setPage('${p[0]}')">${p[1]}</button>`).join('');html+=`<button onclick="toggleAdvanced()" class="${showAdvanced?'active':''}">${showAdvanced?'收起高级':'高级研究'}</button>`;html+=`<button onclick="setPage('cockpit')" title="回到最简作战页">一页模式</button>`;document.getElementById('nav').innerHTML=html}
function toggleAdvanced(){showAdvanced=!showAdvanced;localStorage.setItem('SM20_ADVANCED',showAdvanced?'1':'0');nav();toast(showAdvanced?'已展开高级研究菜单':'已收起高级研究菜单')}
function setPage(p){active=p;localStorage.setItem('SM20_PAGE',p);nav();render();}
const protectedPages=['kline','manual','knowledge','knowledge_observation','noise_gate','viewpoints','settings','ai_review','close_review','visual_report'];
function isEditingNow(){let el=document.activeElement;return !!(el&&['INPUT','TEXTAREA','SELECT'].includes(el.tagName));}
function protectCurrentView(){return protectedPages.includes(active)||isEditingNow();}
function getAutoMs(){let x=parseInt(localStorage.getItem('SM20_AUTO_MS')||'30000',10);return isFinite(x)&&x>=10000?x:30000}
function updateAutoButton(){let b=document.getElementById('autoBtn');if(b)b.textContent='智能刷新:'+(autoOn?('开 '+Math.round(getAutoMs()/1000)+'s'):'关')}
function updateTop(){if(!state)return;document.getElementById('ver').textContent=(state.version||'V20')+' '+(state.display_tagline||'');let cnt=state.full_market_count||0;let ok=(state.cache_contract||{}).can_drive_dashboard;let s=document.getElementById('status');s.textContent=ok?`快照可用 ${cnt}只`:`等待快照 ${cnt}只`;s.className='pill '+(ok?'green':'warn');document.getElementById('cur').textContent=`共振 ${((state.resonance||{}).score)||0}｜风险 ${((state.market_metrics||{}).risk_score)||0}`;let f=state.data_freshness||{},p=state.stock_pool_profile||{},c=state.crawler_success||{};let sb=document.getElementById('statebar');if(sb){sb.innerHTML=`<span>股票池:${p.final_count||cnt}只</span><span>口径:${esc(p.policy_cn||'沪深A过滤')}</span><span>真实源:${f.real_count||0}</span><span>待采集/代理:${f.proxy_or_missing_count||0}</span><span>爬虫源:${c.ready_count||0}/${c.source_total||0}</span><span>缓存:${esc((state.cache_meta||{}).memory_cache_hit?'内存命中':'固定路径')}</span><span>刷新:${autoOn?('智能静默'+Math.round(getAutoMs()/1000)+'秒'):'手动'}</span><span>${protectCurrentView()?'当前页保护:不重绘':'当前页可重绘'}</span>`}}
async function loadState(opts={}){let shouldRender=opts.render!==false;const seq=++smFetchSeq;try{const data=await fetchJson('/api/workbench-lite?limit=80',45000,{silentAbort:true});if(seq!==smFetchSeq&&data.aborted){return}if(data.aborted){if(lastGoodState){state=lastGoodState;document.getElementById('status').textContent='保留上一快照';document.getElementById('status').className='pill warn';if(shouldRender)render();return}throw new Error(data.message_cn||'request_aborted')}state=data;lastGoodState=data;updateTop();if(shouldRender)render();}catch(e){if(isAbortLike(e)&&lastGoodState){state=lastGoodState;document.getElementById('status').textContent='请求已取消，保留上一快照';document.getElementById('status').className='pill warn';if(shouldRender)render();return}state=lastGoodState||{ok:false,error:String(e),full_market_count:0,market_metrics:{},theme_buckets:[],resonance:{},source_health:{rows:[]}};document.getElementById('status').textContent=lastGoodState?'保留上一快照':'接口暂未返回';document.getElementById('status').className=lastGoodState?'pill warn':'pill red';if(shouldRender)render();}}
async function refreshMarket(){toast('已启动沪深A后台刷新');await fetchJson('/api/realtime-refresh-start',5000).catch(()=>{});let n=0;const tick=async()=>{n++;let st=await fetchJson('/api/refresh-status',5000).catch(e=>({running:false,message_cn:String(e)}));toast(st.message_cn||'刷新中');if(st.running&&n<40)setTimeout(tick,1500);else{let keep=protectCurrentView();await loadState({render:!keep});toast(keep?'刷新完成：已静默更新顶部状态，当前页面未重绘':'刷新完成')}};setTimeout(tick,1000)}
async function crawlAll(){toast('已启动公开源采集');await fetchJson('/api/crawl-start?targets=all',5000).catch(()=>{});setTimeout(()=>loadState({render:!protectCurrentView()}),2500)}
function startSmartAuto(){if(autoTimer)clearInterval(autoTimer);autoTimer=setInterval(async()=>{if(autoBusy)return;autoBusy=true;let keep=protectCurrentView();await loadState({render:!keep}).catch(()=>{});autoBusy=false;},getAutoMs())}
function toggleAuto(){autoOn=!autoOn;localStorage.setItem('SM20_AUTO',autoOn?'1':'0');updateAutoButton();if(autoTimer){clearInterval(autoTimer);autoTimer=null}if(autoOn)startSmartAuto();toast(autoOn?'智能刷新已开启：默认30秒只查本地状态；专业图表/知识库/手动记录不会被重绘打断':'智能刷新已关闭')}
async function doSearch(){let q=document.getElementById('q').value.trim();if(!q){toast('请输入代码/名称/题材');return}let j=await fetchJson('/api/search?q='+encodeURIComponent(q),6000).catch(e=>({items:[],error:String(e)}));state.search_result=j;setPage('stock')}


function editorTable(kind,name,rows,cols){rows=rows||[];return `<div class="panel"><h3>${esc(name)} <span class="muted">${rows.length}</span></h3><div class="scroll"><table><thead><tr>${cols.map(c=>`<th>${esc(c)}</th>`).join('')}<th>操作</th></tr></thead><tbody>${rows.map((r,idx)=>{let ix=Number(r._index??idx);return `<tr>${cols.map(c=>`<td>${esc(r&&r[c])}</td>`).join('')}<td><button class="opbtn" onclick="loadPersonalRecord('${kind}',${ix})">编辑</button><button class="opbtn danger" onclick="deletePersonalRecord('${kind}',${ix})">删除</button></td></tr>`}).join('')||`<tr><td colspan="${cols.length+1}" class="muted">暂无记录，可在上方表单新增</td></tr>`}</tbody></table></div></div>`}
function fillWatch(r){setVal('w_code',r?.代码||'');setVal('w_name',r?.名称||'');setVal('w_group',r?.分组||'');setVal('w_plan',r?.计划||'');setVal('w_note',r?.备注||'')}
function fillPosition(r){setVal('p_code',r?.代码||'');setVal('p_name',r?.名称||'');setVal('p_shares',r?.数量||'');setVal('p_cost',r?.成本||'');setVal('p_note',r?.备注||'')}
function fillPlan(r){setVal('pl_code',r?.代码||'');setVal('pl_name',r?.名称||'');setVal('pl_direction',r?.方向||'观察');setVal('pl_condition',r?.条件||'');setVal('pl_invalid',r?.失效||'');setVal('pl_note',r?.备注||'')}
function fillTrade(r){setVal('t_time',r?.时间||'');setVal('t_code',r?.代码||'');setVal('t_name',r?.名称||'');setVal('t_action',r?.方向||'买入');setVal('t_shares',r?.数量||'');setVal('t_price',r?.成交价||'');setVal('t_reason',r?.理由||'');setVal('t_result',r?.['结果/复盘']||'');setVal('t_tag',r?.标签||'manual')}
function clearPersonalForm(kind){personalEditIndex[kind]=-1;if(kind==='watchlist')fillWatch({});if(kind==='positions')fillPosition({});if(kind==='plans')fillPlan({});if(kind==='trades')fillTrade({});toast('已切换为新增模式')}
function loadPersonalRecord(kind,idx){let pe=state.personal_editor||{};let rows=kind==='trades'?(pe.today_trades||[]):(pe[kind]||[]);let r=rows.find(x=>Number(x._index)===Number(idx))||rows[idx];personalEditIndex[kind]=Number(idx);if(kind==='watchlist')fillWatch(r);if(kind==='positions')fillPosition(r);if(kind==='plans')fillPlan(r);if(kind==='trades')fillTrade(r);toast('已载入表单，可修改后保存')}
async function savePersonalRecord(kind){let item={};if(kind==='watchlist'){item={code:val('w_code'),name:val('w_name'),group:val('w_group'),plan:val('w_plan'),note:val('w_note')}}if(kind==='positions'){item={code:val('p_code'),name:val('p_name'),shares:val('p_shares'),cost:val('p_cost'),note:val('p_note')}}if(kind==='plans'){item={code:val('pl_code'),name:val('pl_name'),direction:val('pl_direction'),condition:val('pl_condition'),invalid:val('pl_invalid'),note:val('pl_note')}}if(kind==='trades'){item={time:val('t_time'),code:val('t_code'),name:val('t_name'),action:val('t_action'),shares:val('t_shares'),price:val('t_price'),reason:val('t_reason'),result:val('t_result'),tag:val('t_tag')}}if(!item.code&&!item.name){toast('至少填写代码或名称');return}let j=await postJson('/api/personal-editor/save',{collection:kind,index:personalEditIndex[kind]??-1,item:item},12000).catch(e=>({ok:false,error:String(e)}));toast(j.message_cn||j.error||'已处理');if(j.ok){personalEditIndex[kind]=-1;await loadState();setPage('manual')}}
async function deletePersonalRecord(kind,idx){if(!confirm('确认删除这条记录？'))return;let j=await postJson('/api/personal-editor/delete',{collection:kind,index:idx},12000).catch(e=>({ok:false,error:String(e)}));toast(j.message_cn||j.error||'已处理');await loadState();setPage('manual')}

async function quickPersonal(kind){let text=val('quickRecord');if(!text){toast('先粘贴一行或多行快捷记录');return}let out=document.getElementById('quickOut');if(out)out.textContent='正在识别并保存...';let j=await postJson('/api/personal-editor/quick-add',{collection:kind,text:text},15000).catch(e=>({ok:false,error:String(e)}));if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'快捷录入已处理');if(j.ok){setVal('quickRecord','');await loadState();setPage('manual')}}
function renderManualRecords(){let pe=state.personal_editor||{}, s=pe.summary||{};let html=title('手动记录｜自选/持仓/计划/今日交易','直接在页面增删改；保存到本地JSON，自动联动行情、复盘和后续回测')+cards([['自选',s.watchlist_count||0,'cyan'],['持仓',s.positions_count||0,'yellow'],['计划',s.plans_count||0,'cyan'],['今日交易',s.today_trades_count||0,'green'],['日期',pe.trade_date||'-','cyan'],['安全','不连接券商','green']]);html+=`<div class="okbox">${esc(pe.message_cn||'页面可直接编辑，不用再进文件夹改JSON。')}</div><div class="warnbox">这些记录是你的个人复盘样本，不读取账户、不连接券商、不自动下单；真实成交仍以券商成交回报为准。</div>`;
html+=`<div class="panel"><h3>快捷录入｜一行搞定持仓/交易</h3><div class="okbox">支持输入代码或名称，系统会用当前沪深A快照自动匹配。示例：<b>买 中际旭创 100股 120.5 龙头回封 计划内</b>；<b>持仓 昊华能源 200股 成本8.61 煤炭右侧</b>；<b>计划 工业富联 右侧确认 放量突破 回踩破位失效</b>。</div><textarea id="quickRecord" placeholder="一行一条，可批量粘贴：\n买 中际旭创 100股 120.5 龙头回封 计划内\n卖 昊华能源 200股 8.95 止盈减仓\n计划 工业富联 右侧确认 放量突破 回踩破位失效" style="width:100%;min-height:96px;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:10px"></textarea><div style="margin-top:8px"><button class="good" onclick="quickPersonal('trades')">识别为今日交易</button> <button onclick="quickPersonal('positions')">识别为持仓</button> <button onclick="quickPersonal('plans')">识别为交易计划</button> <button onclick="quickPersonal('watchlist')">识别为自选</button></div><pre id="quickOut">快捷录入不会连接券商，只写入本地复盘文件；真实成交仍以券商记录为准。</pre></div>`;
html+=`<div class="grid2"><div class="panel"><h3>新增/编辑自选</h3><div class="editgrid"><input id="w_code" placeholder="代码 例如 600000"><input id="w_name" placeholder="名称"><input id="w_group" placeholder="分组/题材"><input id="w_plan" placeholder="计划/观察条件"><textarea id="w_note" placeholder="备注"></textarea></div><div style="margin-top:8px"><button class="good" onclick="savePersonalRecord('watchlist')">保存自选</button> <button onclick="clearPersonalForm('watchlist')">清空/新增</button></div></div><div class="panel"><h3>新增/编辑持仓</h3><div class="editgrid"><input id="p_code" placeholder="代码"><input id="p_name" placeholder="名称"><input id="p_shares" placeholder="数量"><input id="p_cost" placeholder="成本价"><textarea id="p_note" placeholder="持仓理由/风控备注"></textarea></div><div style="margin-top:8px"><button class="good" onclick="savePersonalRecord('positions')">保存持仓</button> <button onclick="clearPersonalForm('positions')">清空/新增</button></div></div></div>`;
html+=`<div class="grid2"><div class="panel"><h3>新增/编辑交易计划</h3><div class="editgrid"><input id="pl_code" placeholder="代码"><input id="pl_name" placeholder="名称"><select id="pl_direction"><option>观察</option><option>试错</option><option>右侧确认</option><option>减仓</option><option>清仓</option></select><input id="pl_condition" placeholder="触发条件"><input id="pl_invalid" placeholder="失效条件"><textarea id="pl_note" placeholder="备注"></textarea></div><div style="margin-top:8px"><button class="good" onclick="savePersonalRecord('plans')">保存计划</button> <button onclick="clearPersonalForm('plans')">清空/新增</button></div></div><div class="panel"><h3>新增/编辑今日交易记录</h3><div class="editgrid"><input id="t_time" placeholder="时间，可空"><input id="t_code" placeholder="代码"><input id="t_name" placeholder="名称"><select id="t_action"><option>买入</option><option>卖出</option><option>加仓</option><option>减仓</option><option>清仓</option><option>撤单</option><option>观察未买</option></select><input id="t_shares" placeholder="数量"><input id="t_price" placeholder="成交价"><input id="t_tag" placeholder="标签，如 龙头/右侧/计划外"><textarea id="t_reason" placeholder="买卖理由：主桶/右侧/龙头/风控"></textarea><textarea id="t_result" placeholder="结果/复盘：是否计划内、是否执行纪律"></textarea></div><div style="margin-top:8px"><button class="good" onclick="savePersonalRecord('trades')">保存今日交易</button> <button onclick="clearPersonalForm('trades')">清空/新增</button></div></div></div>`;
html+=editorTable('watchlist','自选记录',pe.watchlist||[],['序号','代码','名称','分组','计划','备注']);html+=editorTable('positions','个人持仓记录',pe.positions||[],['序号','代码','名称','数量','成本','备注']);html+=editorTable('plans','交易计划记录',pe.plans||[],['序号','代码','名称','方向','条件','失效','备注']);html+=editorTable('trades','今日交易记录',pe.today_trades||[],['序号','时间','代码','名称','方向','数量','成交价','金额','理由','结果/复盘','标签']);document.getElementById('view').innerHTML=html}


async function generateVisualReport(kind){
  let out=document.getElementById('visualReportOut');
  if(out)out.innerHTML='<div class="panel">正在生成美化报告...</div>';
  let res=await fetchJson('/api/visual-report-generate?kind='+encodeURIComponent(kind||'close'),15000).catch(e=>({ok:false,error:String(e)}));
  if(out){
    if(res.ok){out.innerHTML=`<div class="okbox">${esc(res.message_cn||'已生成')}</div><div class="panel"><button class="primary" onclick="window.open('${esc(res.url)}','_blank')">打开美化报告</button> <button onclick="window.open('/api/visual-report-suite','_blank')">查看报告列表JSON</button><pre>${esc(JSON.stringify({path:res.path,url:res.url,kind:res.kind},null,2))}</pre></div>`}
    else{out.innerHTML=`<div class="errbox">${esc(res.error||'生成失败')}</div>`}
  }
  toast(res.ok?'美化报告已生成':'美化报告生成失败')
  if(res.ok&&res.url){window.open(res.url,'_blank')}
}
function renderVisualReport(){let v=state.visual_report||{};let html=title('视觉报告｜卡片式日报','把复盘压缩成一张适合阅读、打印、另存PDF的美化报告；灵感来自财经市场Wrap，但内容按A股职业复盘重构')+cards([['已生成',v.count||0,'cyan'],['最新',v.latest?.文件||'暂无','yellow'],['目录','reports/daily_visual','green'],['用途','复盘/分享/打印','cyan'],['安全','不下单','green'],['数据','本地快照','yellow']]);html+=`<div class="panel"><button class="primary" onclick="generateVisualReport('close')">生成收盘美化报告</button> <button onclick="generateVisualReport('morning')">生成盘前美化报告</button> <button onclick="generateVisualReport('intraday')">生成盘中快报</button> ${v.latest?`<button class="good" onclick="window.open('${esc(v.latest.打开)}','_blank')">打开最新报告</button>`:''}<pre id="visualReportOut">报告保存位置：reports/daily_visual/。打开后可以用浏览器打印或另存PDF。</pre></div>`;html+=table('历史美化报告',v.rows||[],['文件','大小KB','打开','路径']);html+=`<div class="warnbox">美化报告不追求把所有数据塞进去，只显示：核心门禁、主桶看点、观察/持仓、明日跟踪、事件验证和交易纪律。复杂数据继续放后台和高级研究页。</div>`;document.getElementById('view').innerHTML=html}

function renderMorning(){let a=state.ai_review_center||{}, m=state.market_metrics||{}, b=state.theme_buckets||[], p=state.portfolio_suite||{};let html=title('盘前计划｜9:10','只保留盘前需要看的信息：市场状态、主桶、风险、自选持仓、竞价验证')+cards([['市场状态',m.regime_cn||'-','cyan'],['仓位上限',m.position_cap_cn||'-','yellow'],['主桶',b[0]?.题材||'-','green'],['风险分',m.risk_score||0,(m.risk_score||0)>60?'red':'yellow'],['自选',(p.summary||{}).watchlist_count||0,'cyan'],['AI',a.external_ai?.configured?'已配置':'未配置','yellow']]);html+=`<div class="panel"><button class="primary" onclick="generateAI('morning',true)">生成9:10盘前AI计划</button> <button onclick="generateAI('morning',false)">只生成本地计划</button> <button onclick="refreshMarket()">刷新沪深A</button> <button onclick="crawlAll()">采集公开源</button> <button onclick="setPage('settings')">配置AI/自动任务</button><pre id="aiOut">盘前优先看：外盘/A50/汇率、昨日主桶、风险闸门、自选持仓、竞价验证条件。</pre></div>`;html+=table('主桶水位Top',b,['排名','题材','桶位','水位','样本数','平均涨跌','成交额','扩散率','代表标的','处理']);html+=table('自选/持仓风险联动',(p.linked_rows||[]),['序号','代码','名称','在自选','在持仓','题材','现价','涨跌幅','评分','风险']);html+=table('盘前风险闸门',state.risk_gates||[],['闸门','状态','分数','结论']);document.getElementById('view').innerHTML=html}
function renderCloseReview(){let a=state.ai_review_center||{}, r=state.concept_replay||{}, m=state.market_metrics||{}, sc=state.signal_scorecard||{};let html=title('收盘复盘｜15:10','锁定final切片、生成AI复盘、信号入库、等待T+1/T+3/T+5回填')+cards([['市场温度',m.temperature||0,'green'],['风险分',m.risk_score||0,(m.risk_score||0)>60?'red':'yellow'],['切片数',r.frame_count||0,'cyan'],['AI报告',(a.reports||[]).length,'green'],['记分卡',(sc.rows||[]).length,'cyan'],['Final',(r.final_frame||{}).final_locked?'已锁定':'待锁定','yellow']]);html+=`<div class="panel"><button class="good" onclick="captureConceptSlice(true)">锁定15:00 Final</button> <button class="primary" onclick="generateAI('close',true)">生成收盘AI复盘</button> <button onclick="generateAI('close',false)">只生成本地复盘</button> <button onclick="commitConceptSignals()">资金流信号入库</button> <button onclick="commitAIReviewSignals()">AI复盘信号入库</button> <button onclick="updateSignalLabels()">更新标签</button> <button class="good" onclick="generateVisualReport('close')">生成美化报告</button><pre id="replayOut">收盘动作：final定格 → AI复盘 → 信号入库 → 后续回填收益/回撤/失败原因。</pre><pre id="aiOut" style="display:none"></pre></div>`;html+=table('日内资金迁移',((r.migration||{}).main_path)||[],['时间','主流入','来源','是否代理']);html+=table('持续题材',((r.migration||{}).persistence)||[],['题材','首次进入','最后出现','Top10次数','最佳排名','持续性','次日验证']);html+=table('策略记分卡',sc.rows||[],['策略','信号数','胜率','平均收益','最大回撤','动作']);document.getElementById('view').innerHTML=html}

function renderEventBacktest(){let e=state.event_backtest||{};let html=title('\u4e8b\u4ef6\u56de\u6d4b\uff5c\u81ea\u52a8\u590d\u76d8','\u5c06\u5f53\u5929/\u8fd1\u671f\u53d1\u751f\u7684\u4e8b\u4ef6\u8f6c\u6210\u6837\u672c\uff0c\u81ea\u52a8T+1/T+3/T+5\u56de\u586b\u9a8c\u8bc1')+cards([['\u4e8b\u4ef6\u6570',e.event_count||0,'cyan'],['\u5386\u53f2\u5207\u7247',e.history_snapshot_count||0,(e.history_snapshot_count||0)>=3?'green':'yellow'],['\u5df2\u6807\u7b7e',e.labeled_count||0,'green'],['\u5f85\u56de\u586b',e.pending_count||0,'yellow'],['\u6700\u8fd1\u8fd0\u884c',e.last_auto_run||'-','cyan'],['\u5b89\u5168','\u4e0d\u4e0b\u5355','green']]);html+=`<div class="panel"><button class="primary" onclick="runEventBacktest(false)">\u81ea\u52a8\u91c7\u96c6+\u5f52\u6863+\u56de\u6d4b</button> <button onclick="runEventBacktest(true)">\u5148\u5237\u65b0\u884c\u60c5\u518d\u56de\u6d4b</button> <button onclick="archiveEventSnapshot()">\u53ea\u5f52\u6863\u5f53\u524d\u5feb\u7167</button> <button onclick="window.open('/api/event-backtest-suite','_blank')">\u67e5\u770bJSON</button><pre id="eventBacktestOut">${esc(e.status_cn||'\u70b9\u51fb\u540e\u4f1a\u8fd0\u884c\uff1a\u516c\u5f00\u6e90\u91c7\u96c6 -> \u5feb\u7167\u5f52\u6863 -> \u4e8b\u4ef6\u62bd\u53d6 -> T+1/T+3/T+5\u56de\u586b -> \u590d\u76d8\u62a5\u544a\u3002')}</pre></div>`;html+=`<div class="warnbox">${esc(e.safety_cn||'\u53ea\u505a\u7814\u7a76\u56de\u6d4b\uff0c\u4e0d\u8fde\u63a5\u5238\u5546\uff0c\u4e0d\u81ea\u52a8\u4e0b\u5355\u3002')}</div>`;html+=table('\u4e8b\u4ef6\u7c7b\u578b\u8bb0\u5206\u5361',e.summary_rows||[],['\u4e8b\u4ef6\u7c7b\u578b','\u6837\u672c\u6570','\u80dc\u7387','\u5e73\u5747T+1','\u5e73\u5747T+3','\u5e73\u5747T+5','\u4fdd\u7559\u52a8\u4f5c']);html+=table('\u6700\u8fd1\u4e8b\u4ef6\u6837\u672c',e.event_rows||[],['\u4e8b\u4ef6\u65e5\u671f','\u4e8b\u4ef6\u7c7b\u578b','\u4ee3\u7801','\u540d\u79f0','\u9898\u6750','\u65b9\u5411','\u4e8b\u4ef6\u6458\u8981','\u6765\u6e90','score','\u95e8\u7981']);html+=table('\u56de\u6d4b\u9a8c\u8bc1\u7ed3\u679c',e.result_rows||[],['\u4e8b\u4ef6\u65e5\u671f','\u4e8b\u4ef6\u7c7b\u578b','\u4ee3\u7801','\u540d\u79f0','\u9898\u6750','\u65b9\u5411','\u95e8\u7981','\u5165\u573a\u4ef7','\u5f53\u524d\u4ef7','\u5f53\u524d\u6536\u76ca','T+1','T+3','T+5','\u6700\u5927\u56de\u64a4','\u7ed3\u8bba','\u8bc1\u4f2a\u539f\u56e0']);html+=table('\u4e0b\u4e00\u6b65', (e.next_actions_cn||[]).map((x,i)=>({'\u5e8f\u53f7':i+1,'\u52a8\u4f5c':x})),['\u5e8f\u53f7','\u52a8\u4f5c']);document.getElementById('view').innerHTML=html}
async function runEventBacktest(withRefresh){let out=document.getElementById('eventBacktestOut');if(out)out.textContent='\u6b63\u5728\u8fd0\u884c\u4e8b\u4ef6\u56de\u6d4b\uff0c\u53ef\u80fd\u9700\u898110-60\u79d2...';let url='/api/event-backtest/auto-run?crawl=1&archive=1&refresh='+(withRefresh?'1':'0');let j=await fetchJson(url,90000).catch(e=>({ok:false,error:String(e)}));if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'event backtest done');await loadState();setPage('event_backtest')}
async function archiveEventSnapshot(){let out=document.getElementById('eventBacktestOut');let j=await fetchJson('/api/event-backtest/archive-snapshot',15000).catch(e=>({ok:false,error:String(e)}));if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'snapshot archived');await loadState();setPage('event_backtest')}

function renderSnapshot(){let a=state.auto_snapshot||{},l=a.latest||{};let html=title('\u81ea\u52a8\u5feb\u7167\uff5c\u5e02\u573a\u6570\u636e\u751f\u547d\u7ebf','\u76d8\u4e2d\u5173\u952e\u8282\u70b9\u81ea\u52a8\u4fdd\u5b58\uff0c\u652f\u6301\u4e8b\u4ef6\u56de\u6d4b\u548cT+1/T+3/T+5\u56de\u586b')+cards([['\u6700\u8fd1\u8282\u70b9',a.last_label||'-','cyan'],['\u6700\u8fd1\u65f6\u95f4',a.last_run_at||'-','cyan'],['\u6700\u8fd1\u6570\u91cf',a.last_count||0,(a.last_count||0)>=3500?'green':'yellow'],['\u65e5\u7ebf\u5207\u7247',a.history_snapshot_count||0,'green'],['\u4eca\u65e5\u76d8\u4e2d',a.today_intraday_count||0,'cyan'],['\u5b89\u5168','\u4e0d\u4e0b\u5355','green']]);html+=`<div class="panel"><button class="primary" onclick="runAutoSnapshot('manual',true,false,false)">\u7acb\u5373\u5237\u65b0+\u5f52\u6863</button> <button onclick="runAutoSnapshot('manual_no_refresh',false,false,false)">\u53ea\u5f52\u6863\u5f53\u524d\u5feb\u7167</button> <button class="good" onclick="runAutoSnapshot('manual_event_backtest',true,true,true)">\u5f52\u6863+\u4e8b\u4ef6\u56de\u6d4b</button> <button onclick="window.open('/api/auto-snapshot-suite','_blank')">\u67e5\u770bJSON</button><pre id="snapshotOut">${esc(a.status_cn||'\u5df2\u63a5\u5165\u81ea\u52a8\u5feb\u7167\u5f15\u64ce\u3002\u8981\u771f\u6b63\u81ea\u52a8\uff0c\u5728Windows\u4e0a\u8fd0\u884c INSTALL_V20_2_12_WINDOWS_AUTO_SNAPSHOT_TASKS_ASCII.bat')}</pre></div>`;html+=`<div class="okbox">${esc(a.safety_cn||'')}</div>`;html+=table('\u81ea\u52a8\u8282\u70b9\u8ba1\u5212',a.plan_rows||[],['time','label','role_cn','refresh','event_backtest','task_name']);html+=table('\u6700\u8fd1\u8fd0\u884c\u65e5\u5fd7',a.log_rows||[],['generated_at','label','ok','count','refresh_requested','refresh_ok','event_backtest_requested','message_cn']);html+=`<div class="panel"><h3>\u8def\u5f84</h3><pre>${esc(JSON.stringify(a.paths||{},null,2))}</pre></div>`;document.getElementById('view').innerHTML=html}
async function runAutoSnapshot(label,refresh,crawl,eventBacktest){let out=document.getElementById('snapshotOut');if(out)out.textContent='\u6b63\u5728\u8fd0\u884c\u5feb\u7167\u5f52\u6863...';let url='/api/auto-snapshot/run?label='+encodeURIComponent(label)+'&refresh='+(refresh?'1':'0')+'&crawl='+(crawl?'1':'0')+'&event_backtest='+(eventBacktest?'1':'0');let j=await fetchJson(url,90000).catch(e=>({ok:false,error:String(e)}));if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'snapshot done');await loadState();setPage('auto_snapshot')}

function renderSettings(){let s=(state.settings_suite||{}),ai=s.ai||{},au=s.automation||{},fin=s.finflow||{},ux=s.ux||{};let prov=ai.provider_effective||ai.provider||'openai_responses';let html=title('设置｜AI Token / 自动任务 / FinFlow','盘中默认简洁菜单；高级功能保留但隐藏，避免注意力分散')+cards([['菜单模式',showAdvanced?'高级展开':'简洁模式','cyan'],['AI',ai.configured?'已配置':'未配置',ai.configured?'green':'yellow'],['Key来源',ai.key_source||'missing','cyan'],['自动切片',au.auto_start_concept_scheduler?'开':'关','green'],['FinFlow',fin.enabled?'优先':'关闭','cyan'],['端口','8186','yellow']]);html+=`<div class="grid2"><div class="panel"><h3>AI配置</h3><div class="warnbox">API Key只存本机后端 configs/secrets，不在页面回显明文。当前：${esc(ai.api_key_masked||'未配置')}｜当前接口：${esc(ai.endpoint_effective||'')}</div><select id="aiProvider" style="width:100%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px 0"><option value="openai_responses" ${prov==='openai_responses'?'selected':''}>OpenAI Responses API（OpenAI官方，/responses）</option><option value="openai_compatible_chat" ${prov==='openai_compatible_chat'?'selected':''}>OpenAI兼容Chat（DeepSeek/通义/硅基等，/chat/completions）</option></select><div class="okbox">DeepSeek示例：供应商选“OpenAI兼容Chat”，Model填 deepseek-v4-pro，Base URL填 https://api.deepseek.com。</div><input id="aiKey" placeholder="粘贴你的AI/OpenAI API Key；保存后只显示掩码" style="width:100%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px 0"><input id="aiModel" value="${esc(ai.model||'gpt-4.1-mini')}" placeholder="模型" style="width:48%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px"><input id="aiBase" value="${esc(ai.base_url||'https://api.openai.com/v1')}" placeholder="Base URL" style="width:48%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px"><button class="good" onclick="saveAIConfig()">保存AI配置</button> <button onclick="testAIConfig()">测试AI配置</button><pre id="settingsOut">${esc(ai.security_cn||'')}</pre></div><div class="panel"><h3>自动化</h3><div class="okbox">服务器启动后自动开启概念资金流5分钟切片；9:10/15:10报告可一键安装Windows计划任务。</div><button class="primary" onclick="installTasks()">一键安装9:10/15:10计划任务</button> <button onclick="uninstallTasks()">卸载计划任务</button> <button onclick="startConceptScheduler()">启动切片调度</button> <button onclick="captureConceptSlice(false)">立即采集一片</button><pre>${esc(JSON.stringify(au,null,2))}</pre></div></div>`;html+=`<div class="panel"><h3>FinFlow / 公开资金流</h3><div class="okbox">建议：FinFlow优先 + 自采公开源兜底 + 快照代理保底。FinFlow页面本身就是按天存储、日内回放、Top10净流入/净流出，适合作为主参考源；但如果页面没有稳定JSON/API，系统不会硬伪造真实资金流。</div><input id="finTpl" value="${esc(fin.finflow_url_template||'https://fin-flow.lingsbot.online/?date={date}')}" style="width:100%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px 0"><button onclick="saveFinFlowConfig()">保存FinFlow配置</button> <button onclick="probeFinFlow()">探测FinFlow</button><pre id="finOut">${esc(fin.notes_cn||'')}</pre></div>`;html+=table('默认核心菜单',ux.core_pages||corePages,['0','1']);html+=table('隐藏到高级研究的菜单',ux.advanced_pages||advancedPages,['0','1']);document.getElementById('view').innerHTML=html}
async function postJson(url,obj){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj||{})});return await r.json()}
async function saveAIConfig(){let out=document.getElementById('settingsOut');let obj={enabled:true,provider:document.getElementById('aiProvider').value,api_key:document.getElementById('aiKey').value.trim(),model:document.getElementById('aiModel').value.trim(),base_url:document.getElementById('aiBase').value.trim()};let j=await postJson('/api/ai-config',obj).catch(e=>({ok:false,error:String(e)}));out.textContent=JSON.stringify(j,null,2);await loadState()}
async function testAIConfig(){let out=document.getElementById('settingsOut');let j=await fetchJson('/api/ai-config-test',65000).catch(e=>({ok:false,error:String(e)}));out.textContent=JSON.stringify(j,null,2)}
async function installTasks(){let j=await fetchJson('/api/automation/install-windows-tasks',30000).catch(e=>({ok:false,error:String(e)}));toast(j.message_cn||JSON.stringify(j));let el=document.getElementById('settingsOut');if(el)el.textContent=JSON.stringify(j,null,2)}
async function uninstallTasks(){let j=await fetchJson('/api/automation/uninstall-windows-tasks',30000).catch(e=>({ok:false,error:String(e)}));toast(j.message_cn||JSON.stringify(j));let el=document.getElementById('settingsOut');if(el)el.textContent=JSON.stringify(j,null,2)}
async function saveFinFlowConfig(){let tpl=document.getElementById('finTpl').value.trim();let j=await postJson('/api/finflow-config',{enabled:true,finflow_url_template:tpl}).catch(e=>({ok:false,error:String(e)}));document.getElementById('finOut').textContent=JSON.stringify(j,null,2);await loadState()}
async function probeFinFlow(){let j=await fetchJson('/api/finflow-probe',20000).catch(e=>({ok:false,error:String(e)}));document.getElementById('finOut').textContent=JSON.stringify(j,null,2)}

function renderDashboard(){let m=state.market_metrics||{},r=state.resonance||{},b=state.theme_buckets||[];let html=title('职业驾驶舱','顶部菜单职业作战流；无Level-2，无券商接口')+cards([['沪深A快照',state.full_market_count||0,'cyan'],['市场温度',m.temperature||0,'green'],['风险分',m.risk_score||0,(m.risk_score||0)>65?'red':'yellow'],['共振分',r.score||0,(r.score||0)>=65?'green':'yellow'],['主桶',b[0]?.题材||'待确认','cyan'],['仓位上限',m.position_cap_cn||'-','yellow']]);html+=`<div class="grid2"><div class="panel"><h3>当前结论</h3><div class="okbox">${esc(m.regime_cn||'等待快照')}｜${esc(m.stance_cn||'刷新沪深A后生成')}</div><div class="warnbox">${esc(state.safety_cn||'不连接券商、不下单、不使用Level-2。')}</div></div><div class="panel"><h3>架构清理</h3><ul>${(state.removed_duplicate_features_cn||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div></div>`;html+=table('右侧候选 Top',state.top_candidates,['排名','代码','名称','题材','涨跌幅','成交额','评分','策略','风险']);html+=table('主桶水位 Top',b,['排名','题材','桶位','水位','样本数','平均涨跌','成交额','扩散率','代表标的','处理']);document.getElementById('view').innerHTML=html}

function renderCockpit(){let m=state.market_metrics||{},r=state.resonance||{},b=state.theme_buckets||[],p=state.portfolio_suite||{},o=state.knowledge_observation||{},e=state.event_backtest||{},a=state.auto_snapshot||{};let g=gateSummary();let html=title('职业驾驶舱｜一页模式','把盘前、盘中、自选、AI观察、事件回测、风控合并到一页；复杂研究默认隐藏')+cards([['交易门禁',g.txt,g.cls],['主桶',g.main,'cyan'],['市场温度',m.temperature||0,'green'],['风险分',m.risk_score||0,(m.risk_score||0)>60?'red':'yellow'],['自选/持仓',(p.summary||{}).watchlist_count||0,'cyan'],['观察标的',(o.summary||{}).candidate_count||0,'green']]);let md=state.market_derivatives||{},ms=md.summary||{};html+=cards([['日历/衍生品',ms.level||'-',(ms.level==='红灯')?'red':(ms.level==='黄灯'?'yellow':'green')],['7日事件',ms.event_7d||0,'cyan'],['期货压力',ms.futures_pressure||'-','yellow'],['期权热度',ms.option_heat||'-',(ms.option_heat==='过热')?'red':'green'],['衍生风险分',ms.risk_score||0,'yellow'],['处理',ms.action_cn||'-','yellow']]);let gm=state.global_macro||{},gms=gm.summary||{};html+=cards([['全球宏观',gms.level||'-',(gms.level==='红灯')?'red':(gms.level==='黄灯'?'yellow':'green')],['全球7日事件',gms.event_7d||0,'cyan'],['花旗观点',gms.citi_count||0,'cyan'],['美股快照',gms.us_snapshot_ok?'已导入':'待导入',gms.us_snapshot_ok?'green':'yellow'],['宏观风险分',gms.risk_score||0,'yellow'],['宏观处理',gms.action_cn||'-','yellow']]);html+=`<div class="grid2"><div>${miniActionPanel()}</div><div class="panel"><h3>数据状态</h3><div class="okbox">智能刷新只更新本地状态；专业图表、手动记录、知识入库等页面不会被重绘打断。</div><div class="warnbox">真实行情快照要靠“刷新沪深A”或自动快照任务；本系统不连接券商、不自动下单。</div><button onclick="refreshMarket()">刷新沪深A</button> <button onclick="runAutoSnapshot('manual',true,false,false)">快照归档</button> <button onclick="runEventBacktest(false)">事件回测</button></div></div>`;html+=table('常用风控总览｜先看能不能做',riskHubRows(),['模块','核心','状态','动作','边界']);html+=table('市场日历/衍生品｜辅助决定是否降级',topRows(((state.market_derivatives||{}).rows)||[],3),['模块','核心','状态','动作','边界']);html+=table('全球宏观/花旗｜影响早盘门禁',topRows(((state.global_macro||{}).rows)||[],3),['模块','核心','状态','动作','边界']);html+=table('第一优先级｜计划内跟踪/持仓/自选',compactPlanRows(),['序号','来源','代码','名称','题材','现价','涨跌幅','评分','风险']);html+=table('第二优先级｜明日/盘中观察合并池',mergedWatchRows(),['序号','来源','代码','名称','题材','评分','原因','验证','证伪']);html+=table('主桶水位',topRows(b,8),['排名','题材','桶位','水位','样本数','平均涨跌','成交额','扩散率','代表标的','处理']);html+=table('风险闸门',topRows(state.risk_gates||[],8),['闸门','状态','分数','结论']);document.getElementById('view').innerHTML=html}
function renderLiveBuy(){let m=state.market_metrics||{},b=state.theme_buckets||[],p=state.portfolio_suite||{},k=state.kline_pro||{},g=gateSummary();let html=title('现买盯盘｜盘中执行页','只看能不能出手、主桶是否延续、计划票是否触发、风险是否证伪')+cards([['现买结论',g.txt,g.cls],['主桶',g.main,'cyan'],['仓位上限',m.position_cap_cn||'-','yellow'],['风险分',m.risk_score||0,(m.risk_score||0)>60?'red':'yellow'],['K线候选',k.count||0,'green'],['刷新模式',autoOn?('静默'+Math.round(getAutoMs()/1000)+'秒'):'手动','cyan']]);html+=`<div class="panel"><div class="${g.cls==='green'?'okbox':(g.cls==='red'?'errbox':'warnbox')}">${esc(g.txt)}｜${esc(g.reason)}。盘中只执行计划内标的；涨幅榜临时异动只做线索。</div><button class="primary" onclick="refreshMarket()">刷新沪深A</button> <button onclick="setPage('kline')">打开专业图表</button> <button onclick="setPage('manual')">记录买卖</button> <button onclick="setPage('knowledge')">补充资料</button></div>`;html+=table('盘中常用风控｜避免临盘冲动',riskHubRows(),['模块','核心','状态','动作','边界']);html+=table('盘中市场扰动｜日历/期货/期权',topRows(((state.market_derivatives||{}).rows)||[],3),['模块','核心','状态','动作','边界']);html+=table('计划内标的/持仓联动',compactPlanRows(),['序号','来源','代码','名称','题材','现价','涨跌幅','评分','风险']);html+=table('右侧/现买候选 Top',topRows(state.top_candidates||[],12),['排名','代码','名称','题材','涨跌幅','成交额','评分','策略','风险']);html+=table('主桶内前排/容量观察',topRows(b,10),['排名','题材','桶位','水位','样本数','平均涨跌','成交额','扩散率','代表标的','处理']);html+=table('盘中风险样本',topRows(state.weak_samples||[],10),['排名','代码','名称','题材','涨跌幅','成交额','评分','策略','风险']);document.getElementById('view').innerHTML=html}
function renderNextdayReview(){let o=state.knowledge_observation||{},e=state.event_backtest||{},m=state.market_metrics||{},sc=state.signal_scorecard||{};let html=title('明日观察｜复盘后候选池','把知识库提标的、事件回测、右侧候选合并；用于第二天盘前和盘中跟踪')+cards([['观察标的',(o.summary||{}).candidate_count||0,'cyan'],['事件样本',e.event_count||0,'green'],['待回填',e.pending_count||0,'yellow'],['市场状态',m.regime_cn||'-','cyan'],['策略记分',(sc.rows||[]).length,'green'],['动作','加入自选/计划','yellow']]);html+=`<div class="panel"><button class="primary" onclick="refreshObservation()">重新整理AI观察池</button> <button class="good" onclick="setPage('noise_gate')">AI过滤器</button> <button onclick="runNoiseGate(true,true)">AI+市场搜索过滤</button> <button onclick="runEventBacktest(false)">运行事件回测</button> <button onclick="setPage('manual')">写入交易计划</button> <button onclick="setPage('knowledge')">继续写资料</button><pre id="obsOut">晚上流程：知识入库 → AI观察池 → 事件回测 → 加入自选/交易计划 → 第二天只跟踪计划内触发。</pre></div>`;html+=obsTable('知识库提炼标的',o.rows||[]);html+=table('事件验证结果',e.result_rows||[],['事件日期','事件类型','代码','名称','题材','方向','门禁','入场价','当前收益','T+1','T+3','T+5','最大回撤','结论','证伪原因']);html+=table('右侧候选',topRows(state.top_candidates||[],16),['排名','代码','名称','题材','涨跌幅','成交额','评分','策略','风险']);html+=table('题材线索聚合',o.theme_rows||[],['题材','标的数','平均评分','代表标的','处理']);document.getElementById('view').innerHTML=html}
function renderResonance(){let r=state.resonance||{};let html=title('多维共振评分','宏观/外盘/A股量能/情绪/主桶/产业/证据链/风险惩罚')+cards([['共振分',r.score||0,(r.score||0)>=65?'green':'yellow'],['状态',r.regime_cn||'-','cyan'],['动作',r.action_cn||'-','yellow'],['风险分',(state.market_metrics||{}).risk_score||0,'red'],['量能',(state.market_metrics||{}).amount_total_text||'-','cyan'],['涨跌宽度',(state.market_metrics||{}).breadth_text||'-','green']]);html+=table('共振拆解',r.components||[],['维度','分数','说明']);document.getElementById('view').innerHTML=html}
function renderBucket(){let html=title('主桶水位系统','主桶/副桶/脉冲桶/潜伏桶/退潮桶')+table('题材桶位',state.theme_buckets||[],['排名','题材','桶位','水位','样本数','上涨数','强势数','弱势数','涨停估算','平均涨跌','成交额','扩散率','代表标的','处理']);document.getElementById('view').innerHTML=html}
function renderFlow(){let f=state.concept_flow||{};let html=title('资金/题材流','真实FinFlow优先；无切片时明确标注快照代理')+cards([['资金源',f.source_type||'-','cyan'],['净流入Top',(f.top_inflow||[]).length,'green'],['净流出Top',(f.top_outflow||[]).length,'red'],['说明',f.note_cn||'-','yellow'],['样本',state.full_market_count||0,'cyan'],['模式','无Level-2','green']]);html+=table('净流入/强题材',f.top_inflow||[],['排名','概念','净流入','涨跌幅','来源','状态']);html+=table('净流出/弱题材',f.top_outflow||[],['排名','概念','净流出','涨跌幅','来源','状态']);html+=table('资金解释器',f.flow_rows||[],['题材','资金状态','解读','次日验证']);document.getElementById('view').innerHTML=html}

function renderConceptReplay(){let r=state.concept_replay||{},m=r.migration||{};let final=r.final_frame||{};let html=title('概念资金流切片回放','按交易日存储、日内回放、15:00 final锁定、信号入库')+cards([['交易日',r.selected_date||'-','cyan'],['切片数',r.frame_count||0,'green'],['最终源',final.source_type||'-','cyan'],['代理',final.is_proxy?'是':'否',final.is_proxy?'yellow':'green'],['持续题材',(m.persistence||[]).length,'green'],['尾盘回流',(m.tail_return||[]).length,'yellow']]);html+=`<div class="panel"><button class="primary" onclick="captureConceptSlice(false)">立即采集切片</button> <button class="good" onclick="captureConceptSlice(true)">锁定15:00 Final</button> <button onclick="startConceptScheduler()">启动5分钟后台切片</button> <button onclick="commitConceptSignals()">资金流信号入库</button> <button onclick="window.open('/api/concept-flow-replay','_blank')">查看JSON</button><pre id="replayOut">${esc(r.data_boundary_cn||'等待切片；无真实源时会生成快照代理切片。')}</pre></div>`;html+=table('日内时间轴',r.timeline||[],['序号','时间','主桶','净流入Top','净流出Top','来源','代理','文件']);html+=table('资金迁移路径',m.main_path||[],['时间','主流入','来源','是否代理']);html+=table('持续性题材',m.persistence||[],['题材','首次进入','最后出现','Top10次数','最佳排名','持续性','次日验证']);html+=table('尾盘/后半场回流',m.tail_return||[],['题材','信号','验证']);document.getElementById('view').innerHTML=html}
function renderAIReview(){let a=state.ai_review_center||{};let html=title('AI复盘中心','结构化证据包 → AI复盘/盘前计划 → 信号入库 → T+1/T+3/T+5回填')+cards([['切片数',a.concept_frame_count||0,'cyan'],['报告数',(a.reports||[]).length,'green'],['证据包',(a.packet_files||[]).length,'yellow'],['外部AI',a.external_ai?.configured?'已配置':'本地Prompt','cyan'],['角色',(a.roles||[]).length,'green'],['安全','不下单','green']]);html+=`<div class="panel"><button class="good" onclick="generateAI('close',true)">生成收盘AI复盘</button> <button onclick="generateAI('close',false)">本地收盘复盘</button> <button class="primary" onclick="generateAI('morning',true)">生成9:10盘前计划</button> <button onclick="generateAI('morning',false)">本地盘前计划</button> <button onclick="generateAI('risk',true)">生成风控审查</button> <button onclick="commitAIReviewSignals()">AI复盘信号入库</button> <button onclick="window.open('/api/ai-review-packet?kind=close','_blank')">查看证据包</button> <button onclick="window.open('/api/ai-review-center','_blank')">查看中心JSON</button><pre id="aiOut">${esc(a.safety_cn||'AI只读证据包，不直接下单。')}</pre></div>`;html+=table('AI角色分工',a.roles||[],['角色','任务']);html+=table('主流入路径',a.main_path||[],['时间','主流入','来源','是否代理']);html+=table('持续题材证据',a.persistence||[],['题材','首次进入','最后出现','Top10次数','最佳排名','持续性','次日验证']);html+=table('近期AI报告',a.reports||[],['文件','路径','更新时间']);document.getElementById('view').innerHTML=html}

function renderKnowledge(){let k=state.private_wiki||{},sum=k.summary||{};let html=title('私有知识库｜复盘Wiki/RAG','把你看到的资料、传闻、公告、复盘心得写入本地知识库；AI可基于证据包做真伪分类、归档和记忆')+cards([['Raw资料',sum.raw_count||0,'cyan'],['Wiki页面',sum.wiki_count||0,'green'],['事实账本',sum.fact_count||0,'yellow'],['长期记忆',sum.brain_count||0,'green'],['图谱链接',sum.link_count||0,'cyan'],['安全','本地优先','green']]);html+=`<div class="grid2"><div class="panel"><h3>写入复盘/资料</h3><input id="kbTitle" placeholder="标题，如：6月10日半导体主桶复盘" style="width:100%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px 0"><div style="display:flex;gap:8px"><input id="kbStock" placeholder="相关股票/代码，可空" style="flex:1;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px"><input id="kbTheme" placeholder="相关题材，可空" style="flex:1;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px"><input id="kbTags" placeholder="标签，逗号分隔" style="flex:1;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px"></div><textarea id="kbText" placeholder="把你看到的公告、社区讨论、研究观点、盘中观察、复盘心得粘贴到这里。系统会本地分类、识别股票/题材、写入 raw/wiki/facts/brain；传闻默认待验证。" style="width:100%;min-height:180px;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:10px;margin:8px 0"></textarea><button class="good" onclick="ingestKnowledge(false)">本地分析并入库</button> <button class="primary" onclick="ingestKnowledge(true)">AI辅助分析并入库</button> <button onclick="setPage('knowledge_observation')">查看AI观察池</button> <button onclick="doctorKnowledge()">Wiki医生</button><pre id="kbOut">建议：先把原文保存进知识库，再让AI分析真伪/分类/证据链；不要把股吧传闻直接当事实。</pre></div><div class="panel"><h3>知识库检索 / RAG问答包</h3><input id="kbQuery" placeholder="搜股票、题材、事件、观点，例如：中际旭创 CPO 订单" style="width:100%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px 0"><button onclick="searchKnowledge()">搜索知识库</button> <button onclick="askKnowledge()">生成RAG证据包</button> <button onclick="window.open('/api/private-wiki-suite','_blank')">查看JSON</button><pre id="kbSearchOut">检索范围：wiki/raw/facts/brain；回答必须区分事实、传闻、证伪、待验证。</pre></div></div>`;html+=table('知识库目录',k.counts||[],['目录','文件/记录数','用途']);html+=table('最近Raw资料',k.recent_raw||[],['序号','文件','路径','更新时间','摘要']);html+=table('最近Wiki页面',k.recent_wiki||[],['序号','文件','路径','更新时间','摘要']);html+=table('事实账本',k.facts||[],['ts','subject','predicate','object','status','confidence','truth_status']);html+=table('长期记忆',k.brain||[],['ts','type','title','category','truth_status','summary','status']);document.getElementById('view').innerHTML=html}
async function ingestKnowledge(external){let obj={title:(document.getElementById('kbTitle')?.value||'').trim(),stock:(document.getElementById('kbStock')?.value||'').trim(),theme:(document.getElementById('kbTheme')?.value||'').trim(),tags:(document.getElementById('kbTags')?.value||'').trim(),text:(document.getElementById('kbText')?.value||'').trim(),external_ai:!!external,remember:true,source_type:'manual_review'};let out=document.getElementById('kbOut');if(!obj.text){toast('先粘贴要入库的内容');return}out.textContent=external?'正在本地归档并生成AI证据包...':'正在本地分析归档...';let j=await postJson('/api/private-wiki/ingest',obj).catch(e=>({ok:false,error:String(e)}));out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'知识库已处理');await loadState()}
async function searchKnowledge(){let q=(document.getElementById('kbQuery')?.value||'').trim();let out=document.getElementById('kbSearchOut');let j=await fetchJson('/api/private-wiki/search?q='+encodeURIComponent(q),8000).catch(e=>({ok:false,error:String(e)}));out.textContent=JSON.stringify(j,null,2)}
async function askKnowledge(){let q=(document.getElementById('kbQuery')?.value||'').trim();let out=document.getElementById('kbSearchOut');let j=await fetchJson('/api/private-wiki/ask?q='+encodeURIComponent(q),10000).catch(e=>({ok:false,error:String(e)}));out.textContent=JSON.stringify(j,null,2)}
async function doctorKnowledge(){let out=document.getElementById('kbOut');let j=await fetchJson('/api/private-wiki/doctor',8000).catch(e=>({ok:false,error:String(e)}));out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||'Wiki医生完成')}
async function refreshObservation(){let out=document.getElementById('obsOut');if(out)out.textContent='正在根据知识库资料重新整理观察标的...';let j=await fetchJson('/api/private-wiki/observation-suite',12000).catch(e=>({ok:false,error:String(e)}));if(out)out.textContent=JSON.stringify({ok:j.ok,summary:j.summary,policy_cn:j.policy_cn,next_actions_cn:j.next_actions_cn},null,2);state.knowledge_observation=j;toast('AI观察池已刷新')}
function jsArg(x){return JSON.stringify(String(x??''))}
function obsTable(name,rows){rows=rows||[];let cols=['序号','代码','名称','题材','观察评分','观察等级','资料数','现价','涨跌幅','右侧评分','观察原因','验证条件','证伪条件','跟进动作'];return `<div class="panel"><h3>${esc(name)} <span class="muted">${rows.length}</span></h3><div class="scroll"><table><thead><tr>${cols.map(c=>`<th>${esc(c)}</th>`).join('')}<th>操作</th></tr></thead><tbody>${rows.map(r=>`<tr>${cols.map(c=>`<td>${esc(r&&r[c])}</td>`).join('')}<td><button class="opbtn good" onclick='addObsToWatch(${jsArg(r['代码'])},${jsArg(r['名称'])},${jsArg(r['题材'])},${jsArg(r['观察原因'])})'>加入自选</button></td></tr>`).join('')||`<tr><td colspan="${cols.length+1}" class="muted">暂无知识库观察标的；先在知识库粘贴复盘/资料。</td></tr>`}</tbody></table></div></div>`}
async function addObsToWatch(code,name,theme,reason){let item={code:code,name:name,group:theme,plan:'AI观察池观察：等待主桶/右侧/公告/资金验证',note:reason};let j=await postJson('/api/personal-editor/save',{collection:'watchlist',index:-1,item:item},12000).catch(e=>({ok:false,error:String(e)}));toast(j.message_cn||j.error||'已加入自选');await loadState({render:false})}

function renderNoiseGate(){let n=state.knowledge_noise_gate||{},s=n.summary||{};let html=title('AI噪音过滤器｜Wiki资料 → 明日观察','AI结合Wiki资料、市场快照、公开搜索/公告/资金、事件回测和你的右侧风格，自动分层隐藏噪音')+cards([['S级重点',s.focus_count||0,'green'],['A级计划',s.plan_count||0,'cyan'],['B级线索',s.clue_count||0,'yellow'],['隐藏噪音',s.hidden_noise_count||0,'red'],['AI过滤',s.ai_ok?'已启用':'本地规则',s.ai_ok?'green':'yellow'],['公开搜索',n.crawl_requested?'已请求':'缓存/本地','cyan']]);html+=`<div class="panel"><div class="okbox">${esc(n.policy_cn||'AI噪音过滤器只做观察分级，不给买卖指令。')}</div><button class="primary" onclick="runNoiseGate(true,true)">AI+市场搜索重新过滤</button> <button onclick="runNoiseGate(false,true)">只用市场搜索过滤</button> <button onclick="runNoiseGate(false,false)">只用本地快照过滤</button> <button onclick="setPage('knowledge')">继续写资料</button> <button onclick="window.open('/api/private-wiki/noise-gate-suite','_blank')">查看JSON</button><pre id="noiseOut">建议晚上复盘后点“AI+市场搜索重新过滤”。系统会把S/A/B放到明日观察，噪音默认隐藏。</pre></div>`;html+=table('S级重点观察｜少而精',n.focus_rows||[],['序号','代码','名称','题材','AI过滤等级','过滤后评分','观察评分','市场验证','风险扣分','AI结论','验证条件','证伪条件','过滤动作']);html+=table('A级计划观察｜等确认',n.plan_rows||[],['序号','代码','名称','题材','AI过滤等级','过滤后评分','市场验证','风险扣分','AI结论','验证条件','证伪条件','过滤动作']);html+=table('B级线索观察｜先不进盘中重点',n.clue_rows||[],['序号','代码','名称','题材','AI过滤等级','过滤后评分','市场验证','风险扣分','AI结论','验证条件','证伪条件','过滤动作']);html+=table('噪音/归档｜默认隐藏',n.hidden_noise_rows||[],['序号','代码','名称','题材','AI过滤等级','过滤后评分','风险扣分','观察原因','过滤动作']);html+=table('未识别到明确股票的资料',n.unmatched_rows||[],['来源','标题','题材','摘要','处理']);if(n.ai_result&&n.ai_result.raw_text){html+=`<div class="panel"><h3>AI原始判断摘要</h3><pre>${esc(n.ai_result.raw_text)}</pre></div>`}document.getElementById('view').innerHTML=html}
async function runNoiseGate(ai,crawl){let out=document.getElementById('noiseOut');if(out)out.textContent='正在运行噪音过滤：'+(ai?'AI+':'')+(crawl?'公开搜索+':'')+'市场快照...';let url='/api/private-wiki/noise-gate-suite?ai='+(ai?'1':'0')+'&crawl='+(crawl?'1':'0');let j=await fetchJson(url,120000).catch(e=>({ok:false,error:String(e)}));state.knowledge_noise_gate=j;if(out)out.textContent=JSON.stringify({ok:j.ok,summary:j.summary,ai_result:j.ai_result&&{ok:j.ai_result.ok,message_cn:j.ai_result.message_cn,provider:j.ai_result.provider,model:j.ai_result.model},crawl_result:j.crawl_result&&{ok:j.crawl_result.ok,results:j.crawl_result.results}},null,2);toast(j.ok?'AI噪音过滤完成':'噪音过滤失败');}

function renderMorningValidator(){let m=state.morning_validator||{},s=m.summary||{};let html=title('早盘验证器｜9:27竞价晋级 / 9:35开盘确认','昨晚AI过滤计划 + 早盘新闻补充 + 市场快照验证；只做晋级/降级，不给买卖指令');html+=cards([['候选',s.candidates||0,'cyan'],['晋级',s.promoted||0,'green'],['保持',s.keep||0,'cyan'],['降级',s.downgrade||0,'yellow'],['淘汰',s.eliminated||0,'red'],['早盘资料',s.early_news||0,'cyan']]);let gm=state.global_macro||{},gms=gm.summary||{};html+=cards([['全球宏观',gms.level||s.global_macro_level||'-',(gms.level==='红灯')?'red':(gms.level==='黄灯'?'yellow':'green')],['全球7日事件',gms.event_7d||0,'cyan'],['花旗观点',gms.citi_count||s.citi_count||0,'cyan'],['美股快照',gms.us_snapshot_ok?'已导入':'待导入',gms.us_snapshot_ok?'green':'yellow'],['宏观门禁',gms.action_cn||'-','yellow'],['进入验证','9:27/9:35','cyan']]);html+=`<div class="panel"><div class="okbox">${esc(m.policy_cn||'9:27只做竞价验证；9:35再看开盘承接。AI负责解释，规则和市场数据负责先筛。')}</div><button class="primary" onclick="runMorningValidator('0927',true,false)">9:27 AI竞价验证</button> <button class="good" onclick="runMorningValidator('0935',true,false)">9:35 AI开盘确认</button> <button onclick="runMorningValidator('0927',false,false)">省Token规则验证</button> <button onclick="runMorningValidator('pre_news',false,false)">早盘新闻轻过滤</button> <button onclick="window.open('/api/morning-validator-suite','_blank')">查看JSON</button><pre id="morningValidatorOut">盘前流程：先把早盘新闻粘到下方保存，再点9:27/9:35验证。自动任务脚本在根目录和stockmonitor_embedded目录内。</pre></div>`;html+=`<div class="panel"><h3>早盘新闻/补充资料入库｜省Token</h3><div class="grid2"><div><input id="earlyNewsTitle" placeholder="标题，如 2026-06-XX 早盘新闻-CPO/机器人" style="width:100%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin-bottom:8px"><textarea id="earlyNewsText" placeholder="把早盘新闻、公告、小作文、复盘补充粘这里；保存后先入库，不会每次全文丢给AI。" style="width:100%;height:150px;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px"></textarea><div style="margin-top:8px"><button class="primary" onclick="saveEarlyNews()">保存早盘资料</button> <button onclick="runMorningValidator('pre_news',false,false)">保存后轻过滤</button></div></div><div><div class="warnbox">建议：8:30-9:10只粘资料入库；9:27让系统验证昨晚计划；9:35再看开盘承接。不要盘中全文深聊，省Token且更稳。</div><pre>${esc(JSON.stringify(m.task_scripts_cn||[],null,2))}</pre></div></div></div>`;html+=table('全球宏观/花旗门禁',((state.global_macro||{}).rows)||[],['模块','核心','状态','动作','边界']);html+=table('晋级观察｜9:27后只代表进入盘中确认',m.promoted_rows||[],['代码','名称','题材','昨晚等级','早盘验证','验证评分','涨跌幅','成交额','右侧评分','市场反馈','风险/证伪','早盘新闻命中','AI解释','验证条件','证伪条件','盘中动作']);html+=table('保持观察｜等主桶/承接确认',m.keep_rows||[],['代码','名称','题材','昨晚等级','早盘验证','验证评分','涨跌幅','成交额','市场反馈','风险/证伪','盘中动作']);html+=table('需人工确认',m.manual_rows||[],['代码','名称','题材','昨晚等级','早盘验证','验证评分','涨跌幅','风险/证伪','AI解释','盘中动作']);html+=table('降级/淘汰｜防幻想交易',(m.downgrade_rows||[]).concat(m.eliminated_rows||[]),['代码','名称','题材','昨晚等级','早盘验证','验证评分','涨跌幅','风险/证伪','证伪条件','盘中动作']);html+=table('已入库早盘资料',m.early_news_rows||[],['文件','标题','摘要']);document.getElementById('view').innerHTML=html}
async function runMorningValidator(stage,ai,crawl){let out=document.getElementById('morningValidatorOut');if(out)out.textContent='正在运行早盘验证：'+stage+'｜'+(ai?'AI解释':'省Token规则')+'...';let url='/api/morning-validator/run?stage='+encodeURIComponent(stage)+'&ai='+(ai?'1':'0')+'&crawl='+(crawl?'1':'0');let j=await fetchJson(url,150000).catch(e=>({ok:false,error:String(e)}));state.morning_validator=j;if(out)out.textContent=JSON.stringify({ok:j.ok,stage:j.stage_cn,summary:j.summary,ai:j.ai_result&&{ok:j.ai_result.ok,message_cn:j.ai_result.message_cn,provider:j.ai_result.provider,model:j.ai_result.model},wiki_report:j.wiki_report},null,2);toast(j.ok?'早盘验证完成':'早盘验证失败');renderMorningValidator()}
async function saveEarlyNews(){let title=val('earlyNewsTitle'),text=val('earlyNewsText');if(!text){toast('请先粘贴早盘资料');return}let out=document.getElementById('morningValidatorOut');if(out)out.textContent='正在保存早盘资料...';let j=await postJson('/api/morning-validator/early-news',{title:title,text:text,source_type:'早盘资料',tags:'早盘 新闻 盘前 R9早盘验证 全球宏观 花旗'},45000).catch(e=>({ok:false,error:String(e)}));if(out)out.textContent=JSON.stringify({ok:j.ok,message_cn:j.message_cn,r9_next_action_cn:j.r9_next_action_cn,analysis:j.analysis&&{primary_category:j.analysis.primary_category,truth_status:j.analysis.truth_status,matched_stocks:j.analysis.matched_stocks,themes:j.analysis.themes}},null,2);toast(j.ok?'早盘资料已入库':'早盘资料保存失败');if(j.ok){setVal('earlyNewsText','');await loadState();setPage('morning_validator')}}

function renderKnowledgeObservation(){let o=state.knowledge_observation||{},s=o.summary||{};let html=title('AI观察池｜知识库资料提标的','把你每天粘贴的复盘/资料/传闻/公告自动拆成：标的、题材、观察原因、验证条件、证伪条件')+cards([['观察标的',s.candidate_count||0,'cyan'],['题材线索',s.theme_count||0,'green'],['未识别资料',s.unmatched_count||0,'yellow'],['观点数',s.viewpoint_count||0,'cyan'],['事实账本',s.fact_count||0,'yellow'],['安全','只观察不下单','green']]);html+=`<div class="panel"><div class="okbox">${esc(o.policy_cn||'AI观察池只做资料整理和验证清单，不构成买卖建议。')}</div><button class="primary" onclick="refreshObservation()">重新整理观察池</button> <button onclick="setPage('knowledge')">继续写入资料</button> <button onclick="setPage('portfolio')">查看自选联动行情</button> <button onclick="window.open('/api/private-wiki/observation-suite','_blank')">查看JSON</button><pre id="obsOut">流程：每天把别人复盘/资料粘进知识库 → 系统识别标的和题材 → 这里只显示待观察清单 → 你再人工判断是否跟进。</pre></div>`;html+=obsTable('知识库整理出的观察标的',o.rows||[]);html+=table('题材线索聚合',o.theme_rows||[],['题材','标的数','平均评分','代表标的','处理']);html+=table('未识别到明确股票的资料',o.unmatched_rows||[],['来源','标题','题材','摘要','处理']);html+=table('下一步验证动作',(o.next_actions_cn||[]).map((x,i)=>({'序号':i+1,'动作':x})),['序号','动作']);document.getElementById('view').innerHTML=html}

function renderRisk(){let m=state.market_metrics||{};let html=title('风险闸门','坏环境过滤是提高胜率的第一来源')+cards([['风险分',m.risk_score||0,(m.risk_score||0)>65?'red':'yellow'],['A杀样本',m.akill_count||0,'red'],['跌停估算',m.limit_down_est||0,'red'],['弱势数',m.weak_count||0,'yellow'],['状态',m.regime_cn||'-','cyan'],['处理',m.stance_cn||'-','yellow']]);html+=table('七道职业风控闸门',state.risk_gates||[],['闸门','状态','分数','结论']);html+=table('弱势/风险样本',state.weak_samples||[],['排名','代码','名称','题材','涨跌幅','成交额','评分','策略','风险']);document.getElementById('view').innerHTML=html}
function renderStrategy(){let s=state.strategy_suite||{};let html=title('量化策略实验室','策略必须可登记、可回测、可淘汰；不伪造胜率')+table('策略矩阵',s.strategies||[],['策略','状态','胜率提升逻辑','当前动作','仓位上限']);html+=table('量化闸门',s.gates||[],['闸门','阈值','当前','是否通过']);html+=table('右侧候选样本',s.right_side_candidates||[],['排名','代码','名称','题材','涨跌幅','成交额','评分','策略','风险']);html+=`<div class="panel"><button class="good" onclick="registerSignals()">登记当前信号</button> <button onclick="runBacktest()">运行回测框架</button><pre id="stratOut">${esc(s.backtest_status_cn||'等待操作')}</pre></div>`;document.getElementById('view').innerHTML=html}
async function registerSignals(){let j=await fetchJson('/api/signals/register',12000).catch(e=>({ok:false,error:String(e)}));let el=document.getElementById('stratOut')||document.getElementById('closedLoopOut')||document.getElementById('weekOut')||document.getElementById('signalOut');if(el)el.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'已登记');await loadState()}
async function runBacktest(){let j=await fetchJson('/api/backtest/run',8000);let el=document.getElementById('stratOut')||document.getElementById('closedLoopOut');if(el)el.textContent=JSON.stringify(j,null,2);toast(j.status_cn||'回测完成')}
async function loadKlineHistory(){let code=(document.getElementById('proChartCode')?.value||document.getElementById('klineCode')?.value||document.getElementById('q')?.value||'').trim();if(!code){toast('请输入代码或名称，例如 中际旭创');return}let klt=(document.getElementById('klineKlt')?.value||'101');let out=document.getElementById('klineHistoryOut');if(out)out.innerHTML='<div class="panel">正在拉取公开K线...</div>';let res=await fetchJson('/api/kline-history?code='+encodeURIComponent(code)+'&klt='+encodeURIComponent(klt)+'&limit=250',12000).catch(e=>({ok:false,error:String(e),items:[]}));if(res.resolved_code){setVal('proChartCode',res.resolved_code)}if(out){let shown=res.resolved_name?res.resolved_name+' '+res.resolved_code:code;out.innerHTML=renderProChartBlock({ok:res.ok,code:res.resolved_code||code,klt:klt,items:res.items||[],anchors:[],sector_linkage:[],snapshot:{name:res.resolved_name},message_cn:res.error||res.safety_cn||''},true)+table('公开历史K线 '+esc(shown)+' ｜ '+(res.source||'public'),res.items||[],['日期','开盘','收盘','最高','最低','成交额','振幅','涨跌幅','换手率','收盘位置','结构'])+`<div class="panel"><h3>返回状态</h3><pre>${esc(JSON.stringify({ok:res.ok,count:res.count,error:res.error,cache_hit:res.cache_hit,no_level2:res.no_level2,safety_cn:res.safety_cn},null,2))}</pre></div>`}}
function nval(x){let v=parseFloat(String(x??'').replace('%','').replace(',',''));return isFinite(v)?v:0}
function sm20TipText(d){return '日期: '+(d['日期']||'-')+'\n开盘: '+(d['开盘']??'-')+'  收盘: '+(d['收盘']??'-')+'\n最高: '+(d['最高']??'-')+'  最低: '+(d['最低']??'-')+'\n涨跌幅: '+(d['涨跌幅']??'-')+'%  振幅: '+(d['振幅']??'-')+'%\n成交额: '+(d['成交额']??'-')+'  换手: '+(d['换手率']??'-')+'%\n收盘位置: '+(d['收盘位置']??'-')+'  结构: '+(d['结构']??'-')}
function chartTipEl(){let el=document.getElementById('sm20ChartTip');if(!el){el=document.createElement('div');el.id='sm20ChartTip';el.className='chartTip';document.body.appendChild(el)}return el}
function showChartTip(evt,txt){let el=chartTipEl();el.textContent=txt||'';el.style.display='block';let x=(evt.clientX||0)+16,y=(evt.clientY||0)+14;if(x+340>window.innerWidth)x=(evt.clientX||0)-350;if(y+180>window.innerHeight)y=(evt.clientY||0)-190;el.style.left=Math.max(8,x)+'px';el.style.top=Math.max(8,y)+'px'}
function hideChartTip(){let el=document.getElementById('sm20ChartTip');if(el)el.style.display='none'}
function coreAnchors(anchors){let arr=(anchors||[]).filter(a=>nval(a['价格']||a['数值'])>0);let order=['当前价','20日压力','20日支撑','MA20','第一目标','第二目标','止损','失效','MA60'];let scored=arr.map(a=>{let name=String(a['锚点']||a['名称']||'');let idx=order.findIndex(k=>name.includes(k));return {a,score:idx>=0?idx:99}}).sort((x,y)=>x.score-y.score);return scored.slice(0,7).map(x=>x.a)}
function proKlineSvg(items,anchors){let data=(items||[]).slice(-70);if(!data.length)return '<div class="warnbox">暂无历史K线。可点击“拉取公开K线/锚点联动”；若外部源失败，会显示快照锚点。</div>';let W=1180,H=430,ml=62,mr=92,mt=24,mb=46;let hi=Math.max(...data.map(d=>nval(d['最高']))),lo=Math.min(...data.map(d=>nval(d['最低'])));let core=coreAnchors(anchors);core.forEach(a=>{let v=nval(a['价格']||a['数值']);if(v>0){hi=Math.max(hi,v);lo=Math.min(lo,v)}});let pad=(hi-lo)*0.08||1;hi+=pad;lo-=pad;if(!isFinite(hi)||!isFinite(lo)||hi<=lo){return '<div class="warnbox">K线数据异常，无法绘图。</div>'}let plotW=W-ml-mr, plotH=H-mt-mb;let step=plotW/Math.max(1,data.length-1);let bw=Math.max(4,Math.min(10,step*.55));let sx=i=>ml+i*step;let sy=v=>mt+(hi-v)*plotH/(hi-lo);let parts=[`<div class="chartHint">图表已自动降噪：默认只显示核心锚点，完整锚点在下方表格；鼠标悬停任一日K可查看日期、开高低收、涨跌幅、振幅、成交额、换手率。</div><svg viewBox="0 0 ${W} ${H}" style="width:100%;max-height:500px;background:#050b15;border:1px solid #203755;border-radius:12px;display:block">`];for(let g=0;g<6;g++){let y=mt+g*plotH/5;let val=hi-(hi-lo)*g/5;parts.push(`<line x1="${ml}" y1="${y}" x2="${W-mr}" y2="${y}" stroke="#173154"/><text x="8" y="${y+4}" fill="#8fa5bf" font-size="12">${val.toFixed(2)}</text>`)}
let dateEvery=Math.max(8,Math.ceil(data.length/6));data.forEach((d,i)=>{let x=sx(i),o=nval(d['开盘']),c=nval(d['收盘']),h=nval(d['最高']),l=nval(d['最低']);let up=c>=o, col=up?'#ff5b69':'#18d68b';let y1=sy(Math.max(o,c)),y2=sy(Math.min(o,c));let tip=esc(sm20TipText(d));parts.push(`<g data-tip="${tip}" onmousemove="showChartTip(evt,this.dataset.tip)" onmouseout="hideChartTip()">`);parts.push(`<line x1="${x}" y1="${sy(h)}" x2="${x}" y2="${sy(l)}" stroke="${col}" stroke-width="1.25"/>`);parts.push(`<rect x="${x-bw/2}" y="${y1}" width="${bw}" height="${Math.max(1,y2-y1)}" fill="${up?col:'transparent'}" stroke="${col}" stroke-width="1"/>`);parts.push(`<rect x="${x-step/2}" y="${mt}" width="${Math.max(step,8)}" height="${plotH}" fill="transparent" style="pointer-events:all"/>`);parts.push(`</g>`);if(i%dateEvery===0||i===data.length-1){parts.push(`<text x="${x-20}" y="${H-22}" fill="#6f86a5" font-size="11">${esc(String(d['日期']||'').slice(5))}</text>`)}});
let placed=[];core.forEach(a=>{let v=nval(a['价格']||a['数值']);if(v>0&&v>=lo&&v<=hi){let y=sy(v);let labelY=y;placed.sort((x,y)=>x-y);for(let k=0;k<placed.length;k++){if(Math.abs(labelY-placed[k])<16)labelY=placed[k]+16}placed.push(labelY);let name=String(a['锚点']||a['名称']||'');let typ=String(a['类型']||'');let dash=(typ.includes('压力')||name.includes('目标'))?'6 5':'4 4';let opacity=name.includes('当前')?1:.78;let color=name.includes('止损')||name.includes('失效')?'#ff8b8b':'#ffd166';parts.push(`<line x1="${ml}" y1="${y}" x2="${W-mr}" y2="${y}" stroke="${color}" stroke-dasharray="${dash}" opacity="${opacity}"/>`);parts.push(`<circle cx="${W-mr-10}" cy="${y}" r="3" fill="${color}" opacity="${opacity}"/>`);parts.push(`<text x="${W-mr-250}" y="${labelY-3}" fill="${color}" font-size="12">${esc(name)} ${v.toFixed(2)}</text>`)}});
let last=data[data.length-1];let lastTip=sm20TipText(last).replace(/\\n/g,' ｜ ');parts.push(`<text x="${ml}" y="${H-8}" fill="#8fa5bf" font-size="12">${esc(String(data[0]['日期']||''))} → ${esc(String(last['日期']||''))} ｜ 最近${data.length}根 ｜ ${esc(lastTip)} ｜ 公开K线OHLC，非Level-2</text></svg>`);return parts.join('')}

function cciCalc(items,n){let arr=(items||[]).map(d=>{let h=nval(d['最高']),l=nval(d['最低']),c=nval(d['收盘']);return (h&&l&&c)?(h+l+c)/3:0});if(arr.length<n)return null;let tp=arr[arr.length-1];let win=arr.slice(-n);let ma=win.reduce((a,b)=>a+b,0)/win.length;let md=win.reduce((a,b)=>a+Math.abs(b-ma),0)/win.length;if(!md)return 0;return (tp-ma)/(0.015*md)}
function volatilityLevel(items){let ds=(items||[]).slice(-20);let vals=ds.map(d=>Math.abs(nval(d['振幅']))).filter(x=>x>0);let avg=vals.length?vals.reduce((a,b)=>a+b,0)/vals.length:0;if(avg>=5.5)return {level:'波动大',main:'CCI(5)',avg:avg.toFixed(2)};if(avg<=2.8)return {level:'波动小',main:'CCI(7)',avg:avg.toFixed(2)};return {level:'波动正常',main:'CCI(6)',avg:avg.toFixed(2)}}
function quantTrace(items){let ds=(items||[]).slice(-30);if(ds.length<8)return {score:0,text:'样本不足'};let amp=ds.map(d=>Math.abs(nval(d['振幅'])));let pct=ds.map(d=>Math.abs(nval(d['涨跌幅'])));let highAmp=amp.filter(x=>x>=6).length;let longShadow=ds.filter(d=>{let h=nval(d['最高']),l=nval(d['最低']),o=nval(d['开盘']),c=nval(d['收盘']);if(!h||!l)return false;let body=Math.abs(c-o),rng=h-l;return rng>0&&body/rng<0.38&&rng/c*100>4}).length;let meanAmp=amp.reduce((a,b)=>a+b,0)/amp.length;let meanPct=pct.reduce((a,b)=>a+b,0)/pct.length;let score=Math.min(100,Math.round(meanAmp*7+highAmp*5+longShadow*4+meanPct*3));let text=score>=70?'量化/脉冲痕迹高：不追直线，只等回踩或放弃':(score>=45?'量化/脉冲痕迹中：只做计划内确认':'量化/脉冲痕迹低：更适合趋势跟踪');return {score,text,meanAmp:meanAmp.toFixed(2),highAmp,longShadow}}
function renderFactorRadarBlock(items){items=items||[];let c5=cciCalc(items,5),c6=cciCalc(items,6),c7=cciCalc(items,7),vol=volatilityLevel(items),qt=quantTrace(items);let fmt=x=>x==null?'-':x.toFixed(1);let vals=[c5,c6,c7].filter(x=>x!=null);let up=vals.filter(x=>x>100).length,down=vals.filter(x=>x<-100).length;let conclusion='等待更多K线';let cls='yellow';if(up>=2){conclusion='CCI强势共振：只在主桶+放量承接下确认右侧';cls='green'}else if(down>=2){conclusion='CCI弱势区：只观察修复，不直接抄底';cls='red'}else if(c5!=null&&c5>100&&(c6==null||c6<100)){conclusion='快线先动，CCI(6/7)未确认：防假突破';cls='yellow'}else if(c6!=null&&c6>100){conclusion='CCI(6)确认强度，等待价格/量能验证';cls='green'}let rows=[{'因子':'CCI(5) 快信号','数值':fmt(c5),'解读':c5!=null?(c5>100?'强势突破':(c5<-100?'弱势修复区':'中性')):'样本不足'},{'因子':'CCI(6) 主信号','数值':fmt(c6),'解读':c6!=null?(c6>100?'右侧确认':(c6<-100?'弱势观察':'中性')):'样本不足'},{'因子':'CCI(7) 过滤信号','数值':fmt(c7),'解读':c7!=null?(c7>100?'趋势过滤通过':(c7<-100?'趋势仍弱':'中性')):'样本不足'},{'因子':'波动适配','数值':vol.level,'解读':'当前优先参考 '+vol.main+'，近20振幅均值 '+vol.avg+'%'},{'因子':'量化痕迹分','数值':qt.score,'解读':qt.text}];return `<div class="panel"><h3>因子雷达｜CCI自适应 + 量化痕迹</h3><div class="${cls==='green'?'okbox':(cls==='red'?'errbox':'warnbox')}">${esc(conclusion)}｜${esc(qt.text)}。CCI只作强度确认，不单独作为买点。</div>${table('因子读数',rows,['因子','数值','解读'])}</div>`}
function renderProChartBlock(res,historyOnly){let snap=res.snapshot||{};let cardsHtml=cards([['代码',res.code||snap.code||'-','cyan'],['名称',snap.name||'-','green'],['题材/板块',snap.theme_cn||snap.theme||'-','yellow'],['锚点',(res.anchors||[]).length,'cyan'],['联动股',(res.sector_linkage||[]).length,'green'],['Level-2',res.no_level2?'不使用':'异常','green']]);let chart=proKlineSvg(res.items||[],res.anchors||[]);let html=`<div class="panel"><h3>${historyOnly?'公开K线图':'专业图表｜清爽K线 + 悬停数据 + 核心锚点 + 板块联动'}</h3>${cardsHtml}<div class="okbox">${esc(res.message_cn||'K线图已降噪：默认只显示核心锚点；鼠标悬停日K可看开高低收/涨跌幅/成交额/换手。')}</div>${chart}</div>`;html+=renderFactorRadarBlock(res.items||[]);if(!historyOnly){html+=table('关键锚点/支撑压力（完整列表，图中只显示核心锚点）',res.anchors||[],['锚点','价格','类型','来源','触发/验证','纪律']);html+=table('板块个股联动',res.sector_linkage||[],['排名','代码','名称','题材','现价','涨跌幅','成交额','右侧分','联动角色','风险','动作']);html+=table('板块联动摘要',res.sector_summary||[],['项目','数值','说明']);}return html}
async function loadProChart(){let code=(document.getElementById('proChartCode')?.value||document.getElementById('klineCode')?.value||document.getElementById('q')?.value||'').trim();if(!code){toast('请输入代码，例如 300308');return}let klt=(document.getElementById('klineKlt')?.value||'101');let out=document.getElementById('proChartOut')||document.getElementById('klineHistoryOut');if(out)out.innerHTML='<div class="panel">正在生成专业图表、关键锚点和板块联动...</div>';let res=await fetchJson('/api/pro-chart-suite?code='+encodeURIComponent(code)+'&klt='+encodeURIComponent(klt)+'&limit=250',15000).catch(e=>({ok:false,error:String(e),code:code,items:[],anchors:[],sector_linkage:[],message_cn:String(e)}));if(res.code){setVal('proChartCode',res.code)}if(out)out.innerHTML=renderProChartBlock(res,false);toast(res.ok?('专业图表已更新：'+(res.resolved_name||res.code||code)):(res.message_cn||res.error||'专业图表生成失败'))}


function renderAlpha(){let a=state.alpha_window||{}, sc=state.overnight_intraday||{};let html=title('Alpha窗口｜Z-score强弱阶段','萌发→确认→加速→过热；吸收你给的Z分阶段经验')+cards([['确认窗口',a.best_window_count||0,'green'],['过热桶',a.overheat_count||0,'red'],['散点样本',sc.count||0,'cyan'],['口径','题材水位Z分','yellow'],['动作','右侧核心优先','green'],['边界','非买点','yellow']]);html+=`<div class="panel"><div class="okbox">${esc(a.summary_cn||'等待题材水位。')}</div><div class="warnbox">${esc(a.boundary_cn||'Z分是相对强度窗口，必须叠加资金、中军、风险闸门。')}</div></div>`;html+=table('题材Alpha窗口',a.rows||[],['排名','题材','桶位','水位','Z分','阶段','动作','风险','代表标的']);html+=table('隔夜 vs 日内代理散点',sc.points||[],['代码','名称','题材','隔夜%','日内%','涨跌幅','成交额','风格']);document.getElementById('view').innerHTML=html}
function renderPlaybook(){let p=state.alpha_playbook||{}, r=state.v29_v34_regime||{}, cm=state.custom_indicator_model||{};let html=title('操盘手模型｜V29/V34 + 指标规则','把经验变成硬闸门、仓位纪律和可回测信号')+cards([['市场阶段',r.regime||'-',(r.regime==='BULL')?'green':(r.regime==='BEAR'?'red':'yellow')],['健康度',r.health||0,'cyan'],['仓位上限',r.position_cap||'-','yellow'],['指标样本',(cm.rows||[]).length,'cyan'],['KDJ/RSI/WR','已接入','green'],['安全','不下单','green']]);html+=`<div class="panel"><div class="okbox">${esc(r.summary_cn||'V29/V34框架等待快照。')}</div><div class="warnbox">${esc(r.action_cn||'策略只做观察和风控，不输出自动下单。')}</div></div>`;html+=table('BULL/NEUTRAL/BEAR阶段修复',r.phases||[],['阶段','优点','缺陷','修复']);html+=table('KDJ/RSI/WR规则',cm.rules||[],['指标','买入观察','卖出/警戒']);html+=table('指标模型候选',cm.rows||[],['排名','代码','名称','题材','涨跌幅','K','D','J','RSI14','WR21','WR42','信号','动作','模型分']);document.getElementById('view').innerHTML=html}
function renderAuction(){let a=state.auction_trap||{};let html=title('游资打板风控｜竞价撤单陷阱','吸收首板尾盘偷袭、二三板一字、9:19:50撤单经验')+cards([['真实竞价数据',a.has_real_auction_data?'有':'无',a.has_real_auction_data?'green':'yellow'],['硬规则',(a.hard_rules||[]).length,'red'],['观察样本',(a.proxy_watch||[]).length,'cyan'],['Level-2','不使用','green'],['处理','回避陷阱','yellow'],['自动下单','无','green']]);html+=`<div class="panel"><div class="okbox">${esc(a.summary_cn||'等待快照或竞价导入。')}</div><div class="warnbox">${esc(a.boundary_cn||'无Level-2时不能识别所有撤单，只能做纪律清单和导入验证。')}</div></div>`;html+=table('打板/竞价硬规则',a.hard_rules||[],['规则','识别','风险','动作']);html+=table('高位/强势陷阱观察样本',a.proxy_watch||[],['排名','代码','名称','题材','涨跌幅','成交额','陷阱等级','识别点','处理']);html+=table('导入竞价/微结构数据',a.auction_rows||[],null);document.getElementById('view').innerHTML=html}
function renderMoneyBag(){let m=state.money_bag||{};let html=title('钱袋/形态｜宝哥钱袋子代理','用公开OHLC转成可验证的下影修复/收盘位置模型')+cards([['钱袋样本',m.count||0,'cyan'],['口径','OHLC代理','yellow'],['验证','次日不破低','green'],['风险','非原公式','red'],['用途','形态初筛','cyan'],['自动下单','无','green']]);html+=`<div class="panel"><div class="okbox">${esc(m.summary_cn||'等待快照。')}</div><div class="warnbox">${esc(m.boundary_cn||'不能等同专有钱袋公式，必须回测和K线复核。')}</div></div>`;html+=table('钱袋代理候选',m.rows||[],['排名','代码','名称','题材','现价','涨跌幅','下影占比','收盘位置','成交额','换手率','钱袋评分','验证条件','边界']);document.getElementById('view').innerHTML=html}
async function generateDaily(kind){let j=await fetchJson('/api/report-generate?kind='+encodeURIComponent(kind),15000).catch(e=>({ok:false,error:String(e)}));let out=document.getElementById('dailyOut');if(out)out.textContent=j.markdown||JSON.stringify(j,null,2);toast(j.message_cn||'报告已生成')}

async function captureConceptSlice(finalFlag=false){let j=await fetchJson('/api/concept-flow/capture-now'+(finalFlag?'?final=1':''),12000).catch(e=>({ok:false,error:String(e)}));let out=document.getElementById('replayOut');if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'切片完成');await loadState()}
async function startConceptScheduler(){let j=await fetchJson('/api/concept-flow/scheduler-start?interval=300',8000).catch(e=>({ok:false,error:String(e)}));let out=document.getElementById('replayOut');if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||'调度已启动')}
async function commitConceptSignals(){let j=await fetchJson('/api/concept-flow/signals-commit',12000).catch(e=>({ok:false,error:String(e)}));let out=document.getElementById('replayOut');if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||'资金流信号已入库')}
async function generateAI(kind,external=true){let out=document.getElementById('aiOut');if(out){out.style.display='block';out.textContent=(external?'外部AI正在生成，DeepSeek可能需要30-120秒，请不要切页；如超时可先点“本地复盘”。':'正在生成本地证据包/Markdown，不调用外部AI...');}let url='/api/ai-review-generate?kind='+encodeURIComponent(kind)+'&external='+(external?'1':'0');let j=await fetchJson(url, external?180000:30000).catch(e=>({ok:false,error:String(e),message_cn:'前端等待超时或请求被浏览器中止；本地报告可能已生成，可稍后查看近期AI报告，或用“本地复盘”按钮。'}));if(out)out.textContent=j.markdown||j.external_text_preview||JSON.stringify(j,null,2);toast(j.message_cn||j.error||'AI复盘已生成')}
async function commitAIReviewSignals(){let j=await fetchJson('/api/ai-review-signals-commit',12000).catch(e=>({ok:false,error:String(e)}));let out=document.getElementById('aiOut');if(out)out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||'AI复盘信号已入库')}
function renderDaily(){let d=state.daily_reports||{};let html=title('日报中心｜9:10盘前 + 收盘复盘','本地自动生成；配置TG/Webhook后可推送')+cards([['计划数量',(d.schedule||[]).length,'cyan'],['报告目录',d.latest_report_path?'已建立':'待建立','green'],['推送',d.push_boundary_cn?'需配置':'-','yellow'],['盘前','09:10','cyan'],['收盘','15:10','cyan'],['安全','不下单','green']]);html+=`<div class="panel"><button class="primary" onclick="generateDaily('morning')">生成9:10盘前计划</button> <button class="good" onclick="generateDaily('close')">生成收盘复盘</button> <button onclick="generateDaily('intraday')">生成盘中快报</button> <button onclick="window.open('/api/daily-report-suite','_blank')">查看JSON</button><pre id="dailyOut">${esc(d.push_boundary_cn||'等待生成报告。')}</pre></div>`;html+=table('定时报告任务',d.schedule||[],['时间','报告','内容','发送']);html+=table('报告核心段落',d.sections||[],['板块','结论']);document.getElementById('view').innerHTML=html}
function renderResearch(){let d=state.deep_research_templates||{};let html=title('A股深度挖掘提问模板库','基础面、产业链、参股、关联股、真伪概念、财报、预期差')+cards([['模板数',(d.templates||[]).length,'cyan'],['组合问法',(d.combos||[]).length,'green'],['追问',(d.followups||[]).length,'yellow'],['用途','AI深研/复盘','cyan'],['证据','公告优先','green'],['边界','不替代决策','yellow']]);html+=table('深研模板',d.templates||[],['编号','模板','内容']);html+=table('万能组合问法',d.combos||[],['名称','问法']);html+=`<div class="panel"><h3>追问清单</h3><ul>${(d.followups||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`;document.getElementById('view').innerHTML=html}
function renderNews(){let n=state.news_watchlist||{};let html=title('新闻/公告/社区源监控','官方源和公告源做证据，社区源只做情绪线索')+cards([['源类型',(n.sources||[]).length,'cyan'],['公告','最高优先级','green'],['社区','只做线索','yellow'],['公司回应','需核验','cyan'],['机构视角','辅助','yellow'],['自动下单','无','green']]);html+=`<div class="panel"><div class="okbox">${esc(n.summary_cn||'新闻源等待采集。')}</div><div class="warnbox">最新新闻受网络、网站限流和源可用性影响；系统会保留失败原因，不伪造新闻。</div></div>`;html+=table('新闻/公告/舆情源清单',n.sources||[],['类别','来源','用途','权重']);document.getElementById('view').innerHTML=html}

function renderKline(){let k=state.kline_pro||{};let first=(k.candidates||[])[0]||{};let defaultCode=(first['代码']||'300308');let html=title('专业图表 / 专业K线','支持代码/名称搜索；K线图、关键锚点、板块个股联动；首屏快照OHLC，单票公开K线按需拉取')+cards([['K线候选',k.count||0,'cyan'],['右侧/蓄势',k.right_side_count||0,'green'],['过热样本',k.overheat_count||0,'yellow'],['弱势样本',k.weak_count||0,'red'],['图表','已恢复','green'],['Level-2',k.no_level2?'不使用':'异常','green']]);html+=`<div class="panel"><div class="okbox">${esc(k.summary_cn||'专业图表等待快照；可直接输入中文名称搜索。')}</div><div class="warnbox">${esc(k.indicator_boundary_cn||'快照指标仅用于观察，完整历史指标需拉取公开K线确认。')} 关键锚点/板块联动只做观察和验证，不自动买卖。</div><input id="proChartCode" value="${esc(defaultCode)}" placeholder="代码/名称/题材，如 中际旭创" style="background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;width:170px"> <input id="klineCode" value="${esc(defaultCode)}" style="display:none"> <select id="klineKlt" style="background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px"><option value="101">日K</option><option value="102">周K</option><option value="103">月K</option><option value="60">60分</option><option value="30">30分</option><option value="15">15分</option><option value="5">5分</option></select> <button class="primary" onclick="loadProChart()">生成K线图/锚点/板块联动</button> <button onclick="document.getElementById('proChartCode').value=document.getElementById('q').value;loadProChart()">用顶部搜索词生成</button> <button onclick="loadKlineHistory()">只拉取历史K线表</button> <button onclick="window.open('/api/pro-chart-suite?code='+encodeURIComponent(document.getElementById('proChartCode').value||'300308'),'_blank')">查看图表JSON</button></div>`;html+=`<div id="proChartOut"></div>`;html+=table('K线择时闸门',k.gates||[],['闸门','当前','是否通过','说明']);html+=table('专业K线候选表',k.candidates||[],['排名','代码','名称','题材','现价','涨跌幅','开盘','最高','最低','昨收','振幅','收盘位置','缺口','成交额','换手率','量能等级','K线结构','K线评分','WR代理','RSI代理','CCI代理','风险','操作纪律','数据口径']);html+=`<div id="klineHistoryOut"></div>`;document.getElementById('view').innerHTML=html;setTimeout(()=>{if(active==='kline')loadProChart()},120)}

function renderTiming(){let t=state.kline_timing||{};let html=title('K线择时','独立恢复：右侧结构、主桶水位、过热过滤、弱势扩散六道闸门')+cards([['择时候选',t.count||0,'cyan'],['择时闸门',(t.gates||[]).length,'green'],['Level-2',t.no_level2?'不使用':'异常','green'],['口径','快照代理','yellow'],['验证','次日承接','cyan'],['自动下单','无','green']]);html+=`<div class="panel"><div class="okbox">${esc(t.summary_cn||'K线择时等待快照。')}</div><div class="warnbox">K线择时只能作为初筛；必须结合主桶水位、资金/题材、公告风险和次日承接验证。</div></div>`;html+=table('K线择时闸门',t.gates||[],['闸门','当前','是否通过','说明']);html+=table('择时候选表',t.candidates||[],['排名','代码','名称','题材','择时结构','择时分','收盘位置','量能等级','WR代理','RSI代理','CCI代理','验证条件','纪律','数据口径']);document.getElementById('view').innerHTML=html}

function renderViewpoints(){let v=state.viewpoint_verification||{},s=v.summary||{};let html=title('观点验证中心','把你写进知识库的资料/想法拆成：事实、假设、验证条件、证伪条件；只验证，不盲信')+cards([['总观点',s.total||0,'cyan'],['待验证',s.pending||0,'yellow'],['今日待验',s.today_pending||0,'red'],['已验证',s.verified||0,'green'],['已证伪',s.invalidated||0,'red'],['高胜率经验',s.high_value||0,'green']]);html+=`<div class="panel"><div class="okbox">工作流：写入知识库 → AI/本地拆解观点 → 标记验证条件/证伪条件 → 盘后或T+1/T+3/T+5更新状态 → 沉淀高胜率经验/低胜率误区。</div><div class="warnbox">个人想法、社区观点和未经公告/财报/资金验证的内容默认只进入“待验证”，不会直接参与买卖判断。</div><button onclick="setPage('knowledge')">写入新资料</button> <button onclick="window.open('/api/private-wiki/verification-suite','_blank')">查看JSON</button> <button onclick="doctorKnowledge()">Wiki医生</button><pre id="vpOut">点击下方观点ID可复制；也可以用按钮把观点标为已验证/已证伪/高胜率经验/低胜率误区。</pre></div>`;html+=table('观点类型统计',v.kind_rows||[],['类型','数量','处理']);html+=table('今日待验证观点',v.pending_today||[],['id','title','kind','status','stock_name','themes','summary','validation_conditions','invalidation_conditions','confidence']);html+=table('全部待验证观点',v.pending||[],['id','title','kind','status','stock_name','themes','summary','validation_conditions','invalidation_conditions','confidence']);html+=table('已验证/高胜率经验',v.verified||[],['id','title','kind','status','stock_name','themes','summary','verify_note','confidence']);html+=table('已证伪/低胜率误区',v.invalidated||[],['id','title','kind','status','stock_name','themes','summary','verify_note','confidence']);html+=`<div class="panel"><h3>快速更新观点状态</h3><input id="vpId" placeholder="粘贴观点ID" style="width:32%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px"><select id="vpStatus" style="width:20%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px"><option>已验证</option><option>部分验证</option><option>已证伪</option><option>高胜率经验</option><option>低胜率误区</option><option>待验证</option></select><input id="vpNote" placeholder="验证备注：例如 次日中军修复/公告证伪/资金未持续" style="width:40%;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px;margin:4px"><button class="good" onclick="updateViewpoint()">更新状态</button></div>`;document.getElementById('view').innerHTML=html}
async function updateViewpoint(){let obj={id:(document.getElementById('vpId')?.value||'').trim(),status:(document.getElementById('vpStatus')?.value||'待验证'),note:(document.getElementById('vpNote')?.value||'').trim()};let out=document.getElementById('vpOut');if(!obj.id){toast('先填写观点ID');return}out.textContent='正在更新观点验证状态...';let j=await postJson('/api/private-wiki/verification-update',obj).catch(e=>({ok:false,error:String(e)}));out.textContent=JSON.stringify(j,null,2);toast(j.message_cn||j.error||'观点已更新');await loadState()}
function renderEventChan(){let e=state.event_chan||{};let html=title('事件缠论','独立恢复：事件锚 + 缠论术语 + 右侧确认计划')+cards([['术语知识',e.term_count||0,'cyan'],['事件维度',e.event_dim_count||0,'green'],['候选样本',e.candidate_count||0,'cyan'],['Level-2',e.no_level2?'不使用':'异常','green'],['严格缠论','需历史K线','yellow'],['执行','右侧确认','green']]);html+=`<div class="panel"><div class="okbox">${esc(e.summary_cn||'事件缠论等待快照。')}</div><div class="warnbox">首屏不是严格缠论画笔/中枢计算；严格结构请用公开历史K线确认，事件证据优先级高于图形。</div></div>`;html+=table('事件维度',e.event_dimensions||[],['事件维度','当前状态','权重','验证']);html+=table('缠论术语知识',e.terms||[],['术语','解释','系统口径']);html+=table('事件缠论候选',e.candidates||[],['排名','代码','名称','题材','事件锚','缠论结构代理','结构分','收盘位置','风险','盘前计划','数据口径']);html+=table('盘前/盘中计划',e.premarket_plan||[],['环节','动作','通过条件']);document.getElementById('view').innerHTML=html}
function renderQuantExit(){let q=state.quant_exit||{};let html=title('量化撤退','独立恢复：A杀扩散、风险分、过热、主桶退潮、公告风险')+cards([['撤退级别',q.exit_level||'-',(q.exit_level==='强撤退')?'red':'yellow'],['撤退闸门',(q.gates||[]).length,'cyan'],['风险样本',(q.risk_samples||[]).length,'red'],['过热样本',(q.overheat_samples||[]).length,'yellow'],['Level-2',q.no_level2?'不使用':'异常','green'],['动作',q.action_cn||'-','cyan']]);html+=`<div class="panel"><div class="okbox">${esc(q.summary_cn||'量化撤退等待快照。')}</div><div class="warnbox">量化撤退用于风控和仓位降档，不产生自动交易指令。</div></div>`;html+=table('撤退闸门',q.gates||[],['闸门','当前','状态','动作']);html+=table('风险样本',q.risk_samples||[],['排名','代码','名称','题材','现价','涨跌幅','成交额','策略','风险','撤退原因','处理']);html+=table('过热/一致性样本',q.overheat_samples||[],['排名','代码','名称','题材','现价','涨跌幅','成交额','策略','风险','过热原因','处理']);document.getElementById('view').innerHTML=html}
function renderIndicators(){let d=state.technical_indicators||{};let html=title('技术指标表','独立恢复：WR、RSI、CCI、KDJ、BIAS、ATR快照代理')+cards([['指标样本',d.count||0,'cyan'],['指标说明',(d.overview||[]).length,'green'],['口径','快照代理','yellow'],['完整指标','需历史K线','yellow'],['Level-2',d.no_level2?'不使用':'异常','green'],['自动下单','无','green']]);html+=`<div class="panel"><div class="okbox">${esc(d.summary_cn||'技术指标表等待快照。')}</div><div class="warnbox">所有带“代理”的指标不是完整历史技术指标；完整计算需拉取公开历史K线后重算。</div></div>`;html+=table('指标口径说明',d.overview||[],['指标','当前口径','用途','边界']);html+=table('技术指标表',d.rows||[],['排名','代码','名称','题材','WR(代理)','RSI(代理)','CCI(代理)','KDJ-K(代理)','KDJ-D(代理)','KDJ-J(代理)','BIAS(代理)','ATR/振幅(代理)','综合信号','边界']);document.getElementById('view').innerHTML=html}
function renderIndustry(){let d=state.industry_chain||{};let html=title('产业链/上下游/材料设备','用产业链证据提高题材真伪判断')+table('产业链强度',d.rows||[],['产业链','真实受益验证','样本数','平均涨跌','强势样本','成交额','产业强度','代表公司','风险']);html+=table('期货/材料公开源',d.futures_materials||[],['name','symbol','price','change_pct','industry_map','source','updated_at']);document.getElementById('view').innerHTML=html}
async function renderSignals(){let h=await fetchJson('/api/signals/history',8000).catch(e=>({error:String(e),items:[]}));let html=title('信号记录与回测标签','把每次提示变成可复盘、可淘汰的策略样本')+cards([['历史信号',h.count||0,'cyan'],['待标签',h.pending_count||0,'yellow'],['文件',h.path?'已建立':'未建立',h.path?'green':'yellow'],['回测',((state.strategy_suite||{}).backtest_status_cn)||'待运行','cyan'],['安全',h.safety_cn||'不下单','green'],['版本',h.version||state.version||'-','cyan']]);html+=`<div class="panel"><button class="good" onclick="registerSignals()">登记当前信号</button> <button onclick="runBacktest()">运行回测框架</button> <button onclick="window.open('/api/signals/history','_blank')">查看JSON</button><pre id="signalOut">${esc(h.message_cn||'信号用于复盘，不是买卖指令。')}</pre></div>`;html+=table('最近信号',h.items||[],['ts','signal_type','code','name','theme','right_side_score','market_temperature','resonance_score','main_bucket','label_status']);document.getElementById('view').innerHTML=html}
function renderSources(){let d=state.source_health||{}, f=state.data_freshness||{};let html=title('数据源健康','真实源/代理源分离；任一外部源失败不拖垮首页')+cards([['Level-2',d.no_level2?'不使用':'异常','green'],['券商接口',d.no_broker?'不连接':'异常','green'],['源数量',(d.rows||[]).length,'cyan'],['真实源数',f.real_source_count||0,'cyan'],['缓存模式',state.lite_cache_mode||'-','yellow'],['搜索索引','已启用','green']]);html+=table('数据源状态',d.rows||[],['key','数据源','状态','数量','路径','是否Level2','参与决策','说明']);html+=table('数据新鲜度',f.rows||[],['数据','状态','数量','真实/代理','参与决策','更新时间','年龄秒','说明']);document.getElementById('view').innerHTML=html}
async function renderCrawler(){let c=await fetchJson('/api/crawler-suite',8000).catch(e=>({error:String(e),registry:[]}));let html=title('公开自动爬虫中心','FinFlow/公告/龙虎榜/ETF两融/A50外盘/期货材料；无Level-2')+cards([['运行中',c.status?.running?'是':'否',c.status?.running?'yellow':'green'],['最近成功',c.status?.last_disk_success_count||0,'cyan'],['源数量',(c.registry||[]).length,'cyan'],['Level-2',c.no_level2?'不使用':'异常','green'],['券商',c.no_broker?'不连接':'异常','green'],['自动采集',c.auto_crawl_supported?'支持':'否','cyan']]);html+=`<div class="panel"><button class="primary" onclick="crawlAll()">启动全源后台采集</button> <button onclick="window.open('/api/crawl-status','_blank')">查看状态JSON</button> <button onclick="window.open('/api/crawler-suite','_blank')">查看源注册表</button></div>`;html+=table('爬虫注册表',c.registry||[],['key','name','auto','level2','output','note']);html+=table('本地文件计数',(c.file_counts||{}).files||[],['key','exists','count','file','mtime']);document.getElementById('view').innerHTML=html}
function renderStock(){let res=(state.search_result||{}).items||[];let html=title('搜索结果','直接查快照缓存，不等待重型工作台')+table('匹配结果',res,['代码','名称','题材','现价','涨跌幅','成交额','评分','策略','风险','状态']);if((state.search_result||{}).error)html+=`<div class="errbox">${esc(state.search_result.error)}</div>`;document.getElementById('view').innerHTML=html}
function renderQuality(){let p=state.stock_pool_policy||{},f=state.data_freshness||{},sig=state.signal_history||{},c=state.crawler_success||{},m=state.proxy_real_matrix||[];let html=title('质量/口径透明','股票池口径、数据新鲜度、真实/代理边界、信号闭环')+cards([['最终观察池',p['最终观察池']||state.full_market_count||0,'cyan'],['原始行数',p['原始行数']||0,'yellow'],['剔除估算',p['剔除估算']||0,'yellow'],['真实源数',f.real_source_count||0,'green'],['参与决策源',f.decision_source_count||0,'cyan'],['信号历史',sig.total_signals||0,'cyan']]);html+=`<div class="grid2"><div class="panel"><h3>股票池口径</h3><div class="okbox">${esc(p['口径']||'沪深A观察池；ST/退市/北交所默认过滤。')}</div><pre>${esc(JSON.stringify({path:p['缓存路径'],mode:p['缓存模式'],note:p['说明']},null,2))}</pre></div><div class="panel"><h3>公开源成功率</h3><div class="okbox">${esc((c.ready_count||0)+'/'+(c.source_total||0)+' 个源已有数据，成功率 '+(c.success_rate||0)+'%')}</div><div class="warnbox">真实源优先；代理源只用于观察和排序辅助，不作为买卖依据。</div></div></div>`;html+=table('分板块观察池',p['分板块']||[],['板块','数量']);html+=table('数据新鲜度',f.rows||[],['数据','类别','状态','数量','真实/代理','参与决策','更新时间','年龄秒','说明']);html+=table('真实/代理矩阵',m,['模块','当前口径','是否代理','动作']);html+=table('信号类型统计',sig.by_type||[],['信号类型','数量']);html+=table('最近信号样本',sig.recent||[],['ts','signal_type','code','name','theme','right_side_score','market_temperature','resonance_score','label_status']);document.getElementById('view').innerHTML=html}


async function updateSignalLabels(){let j=await fetchJson('/api/signals/label-update',12000).catch(e=>({ok:false,error:String(e)}));let el=document.getElementById('closedLoopOut')||document.getElementById('signalOut')||document.getElementById('weekOut');if(el)el.textContent=JSON.stringify(j,null,2);toast(j.message_cn||'标签已更新');await loadState()}
async function addWeekJournal(){let phase=(document.getElementById('journalPhase')?.value||'manual').trim();let note=(document.getElementById('journalNote')?.value||'').trim();if(!note){toast('先写一条观察/复盘备注');return}let j=await fetchJson('/api/journal/add?phase='+encodeURIComponent(phase)+'&note='+encodeURIComponent(note),8000).catch(e=>({ok:false,error:String(e)}));let el=document.getElementById('weekOut');if(el)el.textContent=JSON.stringify(j,null,2);toast(j.message_cn||'已写入日志');await loadState()}
function renderClosedLoop(){let c=state.closed_loop||{}, sc=state.signal_scorecard||{}, p=state.portfolio_suite||{};let sum=p.summary||{};let html=title('闭环中心','经验→规则→信号→自选/持仓→标签→胜率→降权/保留')+cards([['闭环就绪分',c.readiness_score||0,(c.readiness_score||0)>=70?'green':'yellow'],['自选',sum.watchlist_count||0,'cyan'],['持仓',sum.positions_count||0,'yellow'],['联动代码',sum.linked_codes||0,'green'],['已标注',sc.labeled||0,'cyan'],['一周日志',(state.live_week_plan?.summary||{}).journal_count||0,'cyan']]);html+=`<div class="panel"><button class="good" onclick="registerSignals()">登记当前信号</button> <button onclick="updateSignalLabels()">生成/更新标签</button> <button onclick="setPage('portfolio')">查看自选持仓联动</button> <button onclick="setPage('week_pilot')">进入一周实盘测试</button><pre id="closedLoopOut">${esc(c.safety_cn||'闭环只做复盘和风控，不自动交易。')}</pre></div>`;html+=table('闭环六阶段',c.stages||[],['环节','状态','输入','输出','验收']);html+=table('策略阶段性记分卡',sc.rows||[],['信号类型','样本数','已标注','阶段胜率','平均收益','最差回撤','最好收益','动作']);html+=table('下一步动作',(c.next_actions||[]).map((x,i)=>({'序号':i+1,'动作':x})),['序号','动作']);document.getElementById('view').innerHTML=html}
function renderPortfolio(){let p=state.portfolio_suite||{}, s=p.summary||{};let html=title('自选 / 个人持仓 / 交易计划联动','页面手动记录 + 本地模板联动当前行情与风控')+cards([['自选',s.watchlist_count||0,'cyan'],['持仓',s.positions_count||0,'yellow'],['计划',s.plans_count||0,'cyan'],['联动代码',s.linked_codes||0,'green'],['持仓市值',s.total_value||'-','cyan'],['高风险持仓',s.high_risk_positions||0,(s.high_risk_positions||0)>0?'red':'green']]);html+=`<div class="okbox">${esc(p.safety_cn||'只读取本地模板，不连接券商。')}</div><div class="panel"><button class="good" onclick="setPage('manual')">打开手动记录/编辑</button> <span class="muted">不用进文件夹，直接添加自选、持仓、交易计划和今日交易记录。</span></div>`;(p.risk_suggestions||[]).forEach(x=>{html+=`<div class="warnbox">${esc(x)}</div>`});html+=table('自选联动行情',p.watchlist||[],['序号','代码','名称','分组','计划','现价','涨跌幅','题材','评分','风险','行情联动']);html+=table('持仓联动行情/盈亏',p.positions||[],['序号','代码','名称','数量','成本','现价','市值','盈亏','盈亏率','题材','评分','风险','行情联动']);html+=table('交易计划联动行情',p.plans||[],['序号','代码','名称','方向','条件','失效','现价','涨跌幅','题材','联动']);html+=table('自选+持仓+计划汇总联动',p.linked_rows||[],['序号','代码','名称','在自选','在持仓','题材','现价','涨跌幅','评分','风险']);html+=table('系统自动候选，不等于个人自选',p.auto_candidates||[],['排名','代码','名称','题材','现价','涨跌幅','成交额','评分','策略','风险','来源']);document.getElementById('view').innerHTML=html}
function renderWeekPilot(){let w=state.live_week_plan||{}, s=w.summary||{};let html=title('一周实盘测试计划','只做观察、信号登记、标签回填和人工复盘；验证规则，不自动买卖')+cards([['市场状态',s.market_regime||'-','cyan'],['仓位上限',s.position_cap||'-','yellow'],['主桶',s.main_bucket||'-','green'],['风险分',s.risk_score||0,(s.risk_score||0)>60?'red':'yellow'],['日志',s.journal_count||0,'cyan'],['安全','不下单','green']]);html+=`<div class="panel"><button class="good" onclick="registerSignals()">登记当前信号</button> <button onclick="updateSignalLabels()">更新信号标签</button> <button onclick="window.open('/api/live-week-plan','_blank')">查看JSON</button><div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap"><input id="journalPhase" placeholder="阶段，如 9:10/盘中/收盘" style="background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px"><input id="journalNote" placeholder="写一条实盘观察/复盘备注" style="flex:1;min-width:260px;background:#07111f;color:#eaf2ff;border:1px solid #203755;border-radius:8px;padding:8px"><button onclick="addWeekJournal()">写入日志</button></div><pre id="weekOut">${esc(w.safety_cn||'一周测试仅记录和复盘。')}</pre></div>`;html+=table('五日测试路线',w.steps||[],['天数','目标','记录','验收']);html+=table('今日任务',w.today_tasks||[],['任务','动作','状态']);html+=table('实盘测试日志',w.journal||[],['ts','phase','tag','note']);document.getElementById('view').innerHTML=html}

function renderPersonal(){let p=state.personal_workbench||{};let m=p.morning_validation||{};let pk=p.private_knowledge||{};let html=title('个人交易档案','迁移旧版个人交易风格、观察池、计划、私有知识结构；只用于纪律和复盘')+cards([['风格',p.style_cn||'右侧交易','cyan'],['右侧优先',p.right_side_only?'是':'否',p.right_side_only?'green':'yellow'],['禁左侧',p.no_left_side?'是':'否',p.no_left_side?'green':'yellow'],['观察池',p.watchlist_count||0,'cyan'],['交易计划',p.plans_count||0,'cyan'],['私有知识目录',pk.dir_count||0,'cyan']]);html+=`<div class="grid2"><div class="panel"><h3>个人交易纪律</h3><div class="okbox">${esc(p.policy_cn||'只用于观察、计划和复盘。')}</div></div><div class="panel"><h3>早盘验证窗口</h3><pre>${esc(JSON.stringify(m.morning_windows_cn||[],null,2))}</pre></div></div>`;html+=table('交易纪律',p.trade_rules||[],['序号','纪律']);html+=table('观察池',p.watchlist||[],null);html+=table('持仓记录模板',p.positions||[],null);html+=table('交易计划',p.plans||[],null);html+=table('私有知识库目录',(pk.dirs||[]),['目录','文件数','用途']);document.getElementById('view').innerHTML=html}
function renderRules(){let r=state.rule_library||{};let td=r.theme_dictionary||{};let html=title('规则库','迁移旧版右侧交易、高位撤退、指数见顶、K线择时、量化风格撤退规则')+cards([['规则库',(r.rows||[]).length,'cyan'],['题材别名',td.count||0,'green'],['高位参数',(r.high_level_params||[]).length,'yellow'],['指数主线',(r.index_mainlines||[]).length,'cyan'],['K线指标',(r.kline_indicator_params||[]).length,'cyan'],['量化阈值',(r.quant_thresholds||[]).length,'yellow']]);html+=`<div class="warnbox">${esc(r.safety_cn||'规则只做风控和复盘，不作为买卖指令。')}</div>`;html+=table('规则库迁移状态',r.rows||[],['规则库','状态','核心用途','来源']);html+=table('题材字典/别名',td.rows||[],['排名','主线/题材','别名数','别名']);html+=table('高位撤退参数',r.high_level_params||[],['分组','参数','值']);html+=table('指数/主线预警',r.index_mainlines||[],['排名','主线','别名']);html+=table('K线择时指标参数',r.kline_indicator_params||[],['指标','参数','用途']);html+=table('量化撤退阈值',r.quant_thresholds||[],['阈值','值','用途']);document.getElementById('view').innerHTML=html}
function renderReviewPlan(){let t=state.report_templates||{};let p=state.personal_workbench||{};let m=p.morning_validation||{};let html=title('复盘/计划','盘前、竞价、盘中、尾盘、盘后、策略回测模板')+cards([['报告模板',t.count||0,'cyan'],['作战流程',(t.battle_flow||[]).length,'green'],['盘前验证',m.enabled?'启用':'待配置',m.enabled?'green':'yellow'],['最大观察数',m.max_watch_items||0,'cyan'],['右侧纪律',m.right_side_only?'是':'否',m.right_side_only?'green':'yellow'],['自动推送',m.auto_push_enabled?'开':'关','yellow']]);html+=`<div class="okbox">${esc(t.policy_cn||'报告模板用于纪律化复盘和策略闭环。')}</div>`;html+=table('盘前-盘中-盘后作战流程',t.battle_flow||[],['阶段','模板','目标']);html+=table('报告模板',t.rows||[],['序号','模板','路径','摘要']);html+=table('早盘验证窗口',(m.morning_windows_cn||[]).map((x,i)=>({'序号':i+1,'窗口':x,'动作':'验证主桶/中军/后排反馈'})),['序号','窗口','动作']);html+=table('推送等级',(m.push_levels_cn||[]).map((x,i)=>({'序号':i+1,'等级':x,'说明':'仅提醒观察，不下单'})),['序号','等级','说明']);document.getElementById('view').innerHTML=html}
function renderLegacy(){let a=state.legacy_assets||{};let mf=a.manifest||{};let html=title('旧资产精选迁移','保留方法论和配置资产，丢弃旧架构/旧补丁链')+cards([['资产类别',(a.categories||[]).length,'cyan'],['配置文件',(a.config_files||[]).length,'green'],['私有知识目录',a.private_knowledge?.dir_count||0,'cyan'],['公式参考',a.formulas?.count||0,'yellow'],['报告模板',a.report_templates?.count||0,'green'],['导入示例',(a.data_source_examples||[]).length,'cyan']]);html+=`<div class="okbox">${esc(a.migration_policy_cn||'保留方法论，丢弃旧架构。')}</div><div class="warnbox">${esc(a.safety_cn||'不连接券商、不下单、不使用Level-2。')}</div>`;html+=table('迁移类别',a.categories||[],['资产类别','状态','数量','V20入口']);html+=table('保留资产清单',(mf.kept_assets_cn||[]).map((x,i)=>({'序号':i+1,'保留资产':x})),['序号','保留资产']);html+=table('丢弃资产清单',(mf.discarded_assets_cn||[]).map((x,i)=>({'序号':i+1,'丢弃资产':x})),['序号','丢弃资产']);html+=table('配置资产文件',a.config_files||[],['序号','文件','重要','对象数','路径']);html+=table('私有知识目录',a.private_knowledge?.dirs||[],['目录','文件数','用途']);html+=table('同花顺公式参考',a.formulas?.rows||[],['序号','公式','路径','摘要']);html+=table('公开源导入格式示例',a.data_source_examples||[],['序号','文件','用途']);document.getElementById('view').innerHTML=html}

function renderDiagnostics(){let html=title('诊断/开发状态','固定路径缓存、不递归扫描旧版本、不混旧入口')+cards([['版本',state.version||'-','cyan'],['构建',state.build_version||'-','cyan'],['根目录',state.root||'-','yellow'],['缓存行数',state.full_market_count||0,'green'],['缓存可驱动',(state.cache_contract||{}).can_drive_dashboard?'是':'否','cyan'],['缓存年龄',(state.cache_meta||{}).age_seconds??'-','yellow']]);html+=`<div class="grid2"><div class="panel"><h3>缓存元信息</h3><pre>${esc(JSON.stringify(state.cache_meta||{},null,2))}</pre></div><div class="panel"><h3>安全边界</h3><pre>${esc(state.safety_cn||'')}</pre></div></div>`;html+=`<div class="panel"><button onclick="window.open('/api/health','_blank')">health</button> <button onclick="window.open('/api/workbench-lite','_blank')">workbench-lite</button> <button onclick="window.open('/api/source-health','_blank')">source-health</button> <button onclick="window.open('/api/refresh-status','_blank')">refresh-status</button> <button onclick="window.open('/api/kline-timing-suite','_blank')">kline-timing</button> <button onclick="window.open('/api/event-chan-suite','_blank')">event-chan</button> <button onclick="window.open('/api/quant-exit-suite','_blank')">quant-exit</button> <button onclick="window.open('/api/technical-indicators-suite','_blank')">indicators</button> <button onclick="window.open('/api/stock-pool-policy','_blank')">stock-pool</button> <button onclick="window.open('/api/data-freshness','_blank')">freshness</button> <button onclick="window.open('/api/search-index-status','_blank')">search-index</button> <button onclick="window.open('/api/ui-health','_blank')">ui-health</button> <button onclick="window.open('/api/legacy-assets','_blank')">legacy-assets</button> <button onclick="window.open('/api/personal-workbench','_blank')">personal</button> <button onclick="window.open('/api/personal-editor-suite','_blank')">personal-editor</button> <button onclick="window.open('/api/portfolio-suite','_blank')">portfolio</button> <button onclick="window.open('/api/closed-loop-suite','_blank')">closed-loop</button> <button onclick="window.open('/api/concept-flow-replay','_blank')">flow-replay</button> <button onclick="window.open('/api/ai-review-center','_blank')">ai-review</button> <button onclick="window.open('/api/private-wiki-suite','_blank')">private-wiki</button> <button onclick="window.open('/api/private-wiki/verification-suite','_blank')">viewpoints</button> <button onclick="window.open('/api/live-week-plan','_blank')">week</button> <button onclick="window.open('/api/rule-library','_blank')">rules</button> <button onclick="window.open('/api/report-templates','_blank')">templates</button></div>`;document.getElementById('view').innerHTML=html}
function render(){nav();if(!state){document.getElementById('view').innerHTML='<div class="panel">加载中...</div>';return}if(state.error){document.getElementById('view').innerHTML=`<div class="errbox">${esc(state.error)}</div><button onclick="refreshMarket()">启动刷新</button>`;return}({cockpit:renderCockpit,live_buy:renderLiveBuy,risk_hub:renderRiskHub,market_derivatives:renderMarketDerivatives,global_macro:renderGlobalMacro,nextday_review:renderNextdayReview,noise_gate:renderNoiseGate,morning_validator:renderMorningValidator,morning:renderMorning,dashboard:renderDashboard,event_backtest:renderEventBacktest,visual_report:renderVisualReport,auto_snapshot:renderSnapshot,close_review:renderCloseReview,settings:renderSettings,resonance:renderResonance,bucket:renderBucket,alpha:renderAlpha,playbook:renderPlaybook,auction:renderAuction,moneybag:renderMoneyBag,daily:renderDaily,research:renderResearch,news:renderNews,kline:renderKline,timing:renderTiming,event_chan:renderEventChan,quant_exit:renderQuantExit,indicators:renderIndicators,flow:renderFlow,concept_replay:renderConceptReplay,ai_review:renderAIReview,knowledge:renderKnowledge,knowledge_observation:renderKnowledgeObservation,viewpoints:renderViewpoints,risk:renderRisk,strategy:renderStrategy,closed_loop:renderClosedLoop,portfolio:renderPortfolio,manual:renderManualRecords,week_pilot:renderWeekPilot,personal:renderPersonal,rules:renderRules,review:renderReviewPlan,legacy:renderLegacy,industry:renderIndustry,quality:renderQuality,sources:renderSources,crawler:renderCrawler,signals:renderSignals,stock:renderStock,diagnostics:renderDiagnostics}[active]||renderCockpit)()}
(async function(){nav();updateAutoButton();await loadState();if(autoOn)startSmartAuto();if(!(state.cache_contract||{}).can_drive_dashboard){setTimeout(()=>fetchJson('/api/realtime-refresh-start',4000).catch(()=>{}),800)}})();
</script></body></html>'''



def resolve_stock_query(rows: list[dict[str, Any]], q: str) -> tuple[str, dict[str, Any] | None, list[dict[str, Any]]]:
    """Resolve code/name/theme query to a stock code and snapshot row.

    V20.2.13: professional chart can now search by Chinese name as well as code.
    """
    raw = str(q or "").strip()
    c = data_store.clean_code(raw)
    hits = data_store.search_rows(rows, raw, limit=8) if raw else []
    snap = None
    if c:
        snap = next((r for r in rows if str(r.get("code") or "") == c), None)
    if snap is None and hits:
        snap = hits[0]
        c = str(snap.get("code") or c)
    return c, snap, hits

def pro_chart_suite(root: Path, code: str, klt: str = "101", limit: int = 250, no_fetch: bool = False) -> Dict[str, Any]:
    """Professional chart payload: public K-line + key anchors + sector-stock linkage.

    No Level-2, no broker, no account.  If public K-line fetching fails, the
    function still returns snapshot anchors and board linkage so the page is not
    blank.
    """
    rows, meta = data_store.read_market_rows(root)
    c, snap, search_hits = resolve_stock_query(rows, code)
    if snap is None and rows:
        snap = rows[0]
        c = str(snap.get("code") or c)
    if not c:
        return {"ok": False, "version": VERSION, "error": "invalid_code_or_name", "message_cn": "没有识别到代码或名称；请先刷新沪深A快照，或输入6位代码。", "items": [], "anchors": [], "sector_linkage": [], "search_hits": [], "no_level2": True}
    klt = "".join(ch for ch in str(klt or "101") if ch.isdigit()) or "101"
    limit = max(60, min(500, int(data_store.num(limit, 250))))
    hist: Dict[str, Any] = {"ok": False, "items": [], "skipped_fetch": bool(no_fetch)}
    if not no_fetch:
        hist = data_store.fetch_kline_public(root, code=c, klt=klt, fqt="1", limit=limit, refresh=False, timeout=5.0)
    items = hist.get("items") if isinstance(hist, dict) else []
    if not isinstance(items, list):
        items = []
    price = data_store.num((snap or {}).get("price"), 0)
    if not items and snap:
        # Fallback one-candle snapshot so the professional chart page still has
        # anchors and linkage in offline/blocked-network environments.
        items = [{
            "日期": data_store.today_str(), "开盘": data_store.num(snap.get("open")), "收盘": price,
            "最高": data_store.num(snap.get("high")), "最低": data_store.num(snap.get("low")),
            "成交额": data_store.num(snap.get("amount")), "涨跌幅": data_store.pct(snap.get("change_pct")),
            "换手率": data_store.pct(snap.get("turnover_rate")), "结构": "快照OHLC",
        }]
    closes = [data_store.num(x.get("收盘")) for x in items if data_store.num(x.get("收盘")) > 0]
    highs = [data_store.num(x.get("最高")) for x in items if data_store.num(x.get("最高")) > 0]
    lows = [data_store.num(x.get("最低")) for x in items if data_store.num(x.get("最低")) > 0]
    if not price and closes:
        price = closes[-1]
    def avg(xs):
        return round(sum(xs) / len(xs), 3) if xs else 0
    def tail(xs, n):
        return xs[-n:] if len(xs) >= n else xs[:]
    high20 = max(tail(highs, 20)) if highs else 0
    low20 = min(tail(lows, 20)) if lows else 0
    high60 = max(tail(highs, 60)) if highs else high20
    low60 = min(tail(lows, 60)) if lows else low20
    ma5 = avg(tail(closes, 5))
    ma20 = avg(tail(closes, 20))
    ma60 = avg(tail(closes, 60))
    pre = data_store.num((snap or {}).get("pre_close"), 0)
    op = data_store.num((snap or {}).get("open"), 0)
    gap = ((op - pre) / pre * 100) if pre else 0
    support = low20 or low60 or price * 0.97
    pressure = high20 or high60 or price * 1.06
    if pressure <= price and high60 > price:
        pressure = high60
    target1 = pressure if pressure > price else price * 1.08
    target2 = max(high60, price * 1.15) if high60 else price * 1.15
    stop = min(support * 0.985, price * 0.94) if support else price * 0.94
    anchors = []
    def add_anchor(name, val, typ, source, verify, discipline):
        if val and val > 0:
            anchors.append({"锚点": name, "价格": round(float(val), 3), "类型": typ, "来源": source, "触发/验证": verify, "纪律": discipline})
    add_anchor("当前价", price, "基准", "行情快照/最近K线", "作为锚点计算基准", "不因单点价格直接买卖")
    add_anchor("MA5代理", ma5, "均线", "公开K线", "价格站上且放量才算强", "跌破不一定卖，需看主桶")
    add_anchor("MA20代理", ma20, "均线", "公开K线", "中线支撑/趋势口径", "破位需降权")
    add_anchor("MA60代理", ma60, "均线", "公开K线", "趋势分水岭", "跌破且放量需防守")
    add_anchor("20日压力", high20, "压力", "公开K线", "突破后看回踩不破", "未放量突破不追高")
    add_anchor("20日支撑", low20, "支撑", "公开K线", "回踩不破且量缩为有效", "跌破需重新评估")
    add_anchor("60日压力", high60, "压力", "公开K线", "突破后进入更高箱体", "高位防冲高回落")
    add_anchor("60日支撑", low60, "支撑", "公开K线", "中期防守锚", "跌破需降低仓位")
    add_anchor("第一目标", target1, "目标", "锚点模型", "必须放量+主桶延续", "目标不是买点，只作空间测算")
    add_anchor("第二目标", target2, "目标", "锚点模型", "需持续放量和题材扩散", "接近目标需看量能衰减")
    add_anchor("止损/失效线", stop, "风险", "支撑/波动模型", "跌破且不能快速收回", "先风控，后找原因")
    if abs(gap) >= 1:
        add_anchor("跳空缺口", op, "缺口", "今日开盘/昨收", f"缺口 {gap:.2f}%", "缺口回补后信号降权")
    theme = str((snap or {}).get("theme_cn") or (snap or {}).get("theme") or "-")
    peers = [r for r in rows if str(r.get("theme_cn") or r.get("theme") or "-") == theme]
    peers.sort(key=lambda r: (data_store.num(r.get("change_pct")), data_store.num(r.get("amount")), data_store.num(r.get("right_side_score"))), reverse=True)
    sector_rows = []
    for i, r in enumerate(peers[:40], 1):
        amt = data_store.num(r.get("amount"))
        pct = data_store.num(r.get("change_pct"))
        role = "中军/容量" if amt >= 1_000_000_000 else ("弹性/前排" if pct >= 7 else ("核心观察" if i <= 5 else "联动观察"))
        risk = "过热" if pct >= 9.5 else ("弱势" if pct <= -5 else "观察")
        sector_rows.append({
            "排名": i, "代码": r.get("code"), "名称": r.get("name"), "题材": theme,
            "现价": r.get("price"), "涨跌幅": data_store.pct(r.get("change_pct")),
            "成交额": data_store.money(amt), "右侧分": r.get("right_side_score"),
            "联动角色": role, "风险": risk, "动作": "看主桶+中军承接" if i <= 8 else "只观察"
        })
    up = sum(1 for r in peers if data_store.num(r.get("change_pct")) > 0)
    down = sum(1 for r in peers if data_store.num(r.get("change_pct")) < 0)
    avg_pct = avg([data_store.num(r.get("change_pct")) for r in peers]) if peers else 0
    sector_summary = [
        {"项目": "题材/行业", "数值": theme, "说明": "按行情快照中的行业/题材口径归一"},
        {"项目": "联动股票数", "数值": len(peers), "说明": "同一题材内可观察样本"},
        {"项目": "上涨/下跌", "数值": f"{up}/{down}", "说明": "衡量板块扩散和亏钱效应"},
        {"项目": "平均涨跌幅", "数值": data_store.pct(avg_pct), "说明": "板块整体温度代理"},
        {"项目": "前排代表", "数值": (sector_rows[0].get("名称") if sector_rows else "-"), "说明": "只作联动参考，不作买点"},
    ]
    return {
        "ok": True, "version": VERSION, "query": code, "code": c, "resolved_name": (snap or {}).get("name"), "klt": klt, "snapshot": snap or {},
        "search_hits": [{"代码": x.get("code"), "名称": x.get("name"), "题材": x.get("theme_cn") or x.get("theme")} for x in (search_hits or [])[:8]],
        "items": items[-limit:], "anchors": anchors, "sector_linkage": sector_rows,
        "sector_summary": sector_summary, "history_ok": bool(hist.get("ok")) if isinstance(hist, dict) else False,
        "history_error": hist.get("error") or hist.get("fetch_error") if isinstance(hist, dict) else "",
        "source": hist.get("source") if isinstance(hist, dict) else "snapshot_fallback",
        "cache_hit": hist.get("cache_hit") if isinstance(hist, dict) else False,
        "message_cn": "专业图表已恢复：支持代码/名称搜索，K线图、关键锚点、板块个股联动同时输出；无Level-2，无券商连接，无自动下单。",
        "no_level2": True,
        "safety_cn": "公开K线/快照OHLC/板块联动只用于观察、验证、复盘和风控，不构成买卖指令。",
    }



class Handler(BaseHTTPRequestHandler):
    server_version = "StockMonitorV20/2.8"
    root: Path = root_dir()

    def log_message(self, fmt: str, *args: Any) -> None:
        if os.environ.get("SM_VERBOSE_HTTP") == "1":
            super().log_message(fmt, *args)

    def _send_cors_headers(self) -> None:
        # TRW R5: allow Trading Review Wiki desktop/static preview (127.0.0.1:1420)
        # to call StockMonitor bridge APIs (127.0.0.1:8186).
        # Browser fetch with application/json triggers an OPTIONS preflight; without
        # these headers the UI shows TypeError: Failed to fetch while curl still works.
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With")
        self.send_header("Access-Control-Max-Age", "86400")

    def send_bytes(self, body: bytes, status: int = 200, content_type: str = "application/json; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_json(self, obj: Any, status: int = 200) -> None:
        self.send_bytes(dumps(obj), status=status)

    def _read_post_json(self) -> Dict[str, Any]:
        try:
            n = int(self.headers.get("Content-Length", "0") or 0)
            raw = self.rfile.read(max(0, min(n, 1_000_000))) if n else b"{}"
            obj = json.loads(raw.decode("utf-8", errors="replace") or "{}")
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        payload = self._read_post_json()
        try:
            if path == "/api/ai-config":
                self.send_json(settings.save_ai_config(self.root, payload)); return
            if path == "/api/automation-config":
                self.send_json(settings.save_automation_config(self.root, payload)); return
            if path == "/api/finflow-config":
                self.send_json(settings.save_finflow_config(self.root, payload)); return
            if path == "/api/private-wiki/ingest":
                self.send_json(private_wiki.ingest_note(self.root, payload)); return
            if path == "/api/private-wiki/verification-update":
                self.send_json(private_wiki.update_viewpoint_status(self.root, payload)); return
            if path == "/api/personal-editor/save":
                self.send_json(personal_editor.save_record(self.root, payload)); return
            if path == "/api/personal-editor/quick-add":
                self.send_json(personal_editor.quick_add(self.root, payload)); return
            if path == "/api/personal-editor/delete":
                self.send_json(personal_editor.delete_record(self.root, payload)); return
            if path == "/api/morning-validator/early-news":
                self.send_json(morning_validator.ingest_early_news(self.root, payload)); return
            if path == "/api/trw-bridge/config":
                self.send_json(trw_bridge.save_bridge_config(self.root, payload)); return
            if path == "/api/trw-bridge/sync-ai":
                self.send_json(trw_bridge.sync_ai_config(self.root, payload)); return
            if path == "/api/trw-bridge/import-wiki":
                self.send_json(trw_bridge.import_wiki_notes(self.root, payload)); return
            if path == "/api/trw-bridge/export-reports":
                self.send_json(trw_bridge.export_reports(self.root, payload)); return
            if path == "/api/trw-bridge/sync-all":
                self.send_json(trw_bridge.sync_all(self.root, payload)); return
            self.send_json({"ok": False, "version": VERSION, "error": "post_not_found", "path": path}, status=404)
        except Exception as exc:
            self.send_json({"ok": False, "version": VERSION, "error": f"{type(exc).__name__}: {exc}", "path": path}, status=500)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path in ("/", "/index.html"):
                self.send_bytes(HTML.encode("utf-8"), content_type="text/html; charset=utf-8")
                return
            if path == "/api/health":
                self.send_json({"ok": True, "version": VERSION, "build_version": BUILD_VERSION, "display_tagline": DISPLAY_TAGLINE, "root": str(self.root), "no_level2": True, "no_broker": True})
                return
            if path == "/api/settings-suite":
                self.send_json(settings.settings_suite(self.root))
                return
            if path == "/api/trw-bridge/status":
                self.send_json(trw_bridge.status(self.root))
                return
            if path == "/api/ai-config":
                self.send_json({"ok": True, "version": VERSION, "ai": settings.ai_config(self.root, include_secret=False)})
                return
            if path == "/api/ai-config-test":
                self.send_json(test_external_ai(self.root))
                return
            if path == "/api/automation/install-windows-tasks":
                self.send_json(settings.install_windows_tasks(self.root))
                return
            if path == "/api/automation/uninstall-windows-tasks":
                self.send_json(settings.uninstall_windows_tasks(self.root))
                return
            if path == "/api/finflow-probe":
                self.send_json(probe_finflow(self.root, trade_date=query.get("date", [None])[0]))
                return
            if path in ("/api/workbench-lite", "/api/workbench", "/api/state", "/api/dashboard"):
                limit = int(query.get("limit", ["80"])[0] or 80)
                self.send_json(build_state(self.root, limit=max(20, min(300, limit))))
                return
            if path == "/api/market-derivatives-suite":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_state(self.root, limit=80)
                self.send_json(market_calendar.suite(self.root, rows, wb))
                return
            if path == "/api/global-macro-suite":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_state(self.root, limit=80)
                self.send_json(global_macro.suite(self.root, rows, wb))
                return
            if path == "/api/market-snapshot":
                rows, meta = data_store.read_market_rows(self.root)
                limit = int(query.get("limit", ["500"])[0] or 500)
                self.send_json({"ok": True, "version": VERSION, "count": len(rows), "meta": meta, "items": rows[:max(1, min(5000, limit))]})
                return
            if path == "/api/search":
                q = query.get("q", [""])[0]
                rows, _ = data_store.read_market_rows(self.root)
                items = data_store.search_rows(rows, q, limit=40)
                briefs = []
                for i, r in enumerate(items, 1):
                    briefs.append({"排名": i, "代码": r.get("code"), "名称": r.get("name"), "题材": r.get("theme_cn"), "现价": r.get("price"), "涨跌幅": data_store.pct(r.get("change_pct")), "成交额": data_store.money(r.get("amount")), "评分": r.get("right_side_score"), "策略": r.get("strategy_level"), "风险": r.get("risk_flag"), "状态": "快照匹配"})
                self.send_json({"ok": True, "version": VERSION, "query": q, "count": len(briefs), "items": briefs})
                return
            if path == "/api/search-index-status":
                rows, _ = data_store.read_market_rows(self.root)
                self.send_json(data_store.search_index_status(rows))
                return
            if path == "/api/stock-pool-policy":
                st = build_state(self.root, limit=40)
                self.send_json(st.get("stock_pool_policy") or {})
                return
            if path == "/api/data-freshness":
                st = build_state(self.root, limit=40)
                self.send_json(st.get("data_freshness") or {})
                return
            if path == "/api/signals/history":
                sig_path = self.root / "data" / "strategy" / "signals_v20.jsonl"
                rows = read_jsonl_file(sig_path, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json({"ok": True, "version": VERSION, "path": str(sig_path), "count": len(rows), "pending_count": sum(1 for x in rows if str(x.get("label_status") or "").startswith("pending")), "items": rows, "message_cn": "信号记录用于复盘/回测标签，不是买卖指令。", "safety_cn": "不连接券商、不自动下单。"})
                return
            if path == "/api/portfolio-suite":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(personal_portfolio_suite(self.root, rows, wb))
                return
            if path == "/api/closed-loop-suite":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(closed_loop_suite(self.root, rows, wb))
                return
            if path in ("/api/concept-flow-replay", "/api/concept-flow/timeline", "/api/concept-flow/playback"):
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                date = query.get("date", [None])[0]
                self.send_json(concept_replay_suite(self.root, rows, wb, trade_date=date, auto_virtual=True))
                return
            if path in ("/api/concept-flow/capture-now", "/api/concept-flow-capture-now"):
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                label = query.get("time", [None])[0]
                force_final = str(query.get("final", ["0"])[0]).lower() in ("1", "true", "yes")
                force_proxy = str(query.get("proxy", ["0"])[0]).lower() in ("1", "true", "yes")
                self.send_json(capture_concept_flow_slice(self.root, rows, wb, label=label, force_final=force_final, force_proxy=force_proxy))
                return
            if path == "/api/concept-flow/signals-commit":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                rep = concept_replay_suite(self.root, rows, wb, auto_virtual=True)
                self.send_json(append_concept_flow_signals(self.root, rep))
                return
            if path == "/api/concept-flow/scheduler-start":
                interval = int(query.get("interval", ["300"])[0] or 300)
                self.send_json(start_background_capture(self.root, interval_sec=interval))
                return
            if path == "/api/concept-flow/scheduler-stop":
                self.send_json(stop_background_capture())
                return
            if path == "/api/concept-flow/scheduler-status":
                self.send_json(capture_status(self.root))
                return
            if path == "/api/ai-review-center":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(ai_review_center(self.root, rows, wb))
                return
            if path == "/api/ai-review-packet":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                kind = query.get("kind", ["close"])[0]
                date = query.get("date", [None])[0]
                self.send_json(build_ai_packet(self.root, rows, wb, kind=kind, trade_date=date))
                return
            if path == "/api/ai-review-generate":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                kind = query.get("kind", ["close"])[0]
                date = query.get("date", [None])[0]
                external = str(query.get("external", ["1"])[0]).lower() not in ("0", "false", "no", "local")
                self.send_json(generate_ai_review(self.root, rows, wb, kind=kind, trade_date=date, external=external))
                return
            if path == "/api/ai-review-signals-commit":
                self.send_json(commit_ai_review_signals(self.root))
                return
            if path == "/api/signals/label-update":
                rows, _ = data_store.read_market_rows(self.root)
                self.send_json(update_signal_labels(self.root, rows))
                return
            if path == "/api/signal-scorecard":
                self.send_json(signal_scorecard(self.root))
                return
            if path == "/api/live-week-plan":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(live_week_plan(self.root, rows, wb))
                return
            if path == "/api/journal/add":
                phase = query.get("phase", ["manual"])[0]
                note = query.get("note", [""])[0]
                tag = query.get("tag", ["manual"])[0]
                self.send_json(append_journal(self.root, phase, note, tag))
                return
            if path == "/api/private-wiki-suite":
                self.send_json(private_wiki.suite(self.root))
                return
            if path == "/api/private-wiki/observation-suite":
                rows, meta = data_store.read_market_rows(self.root)
                self.send_json(private_wiki.observation_suite(self.root, rows, {}))
                return
            if path == "/api/private-wiki/noise-gate-suite":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                use_ai = str(query.get("ai", ["0"])[0]).lower() in ("1", "true", "yes", "on")
                crawl = str(query.get("crawl", ["0"])[0]).lower() in ("1", "true", "yes", "on")
                self.send_json(private_wiki.noise_gate_suite(self.root, rows, wb, use_ai=use_ai, crawl=crawl))
                return
            if path == "/api/morning-validator-suite":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(morning_validator.suite(self.root, rows, wb))
                return
            if path == "/api/morning-validator/run":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                stage = query.get("stage", ["0927"])[0]
                use_ai = str(query.get("ai", ["0"])[0]).lower() in ("1", "true", "yes", "on")
                crawl = str(query.get("crawl", ["0"])[0]).lower() in ("1", "true", "yes", "on")
                refresh = str(query.get("refresh", ["0"])[0]).lower() in ("1", "true", "yes", "on")
                self.send_json(morning_validator.run(self.root, rows, wb, stage=stage, use_ai=use_ai, crawl=crawl, refresh=refresh))
                return
            if path == "/api/private-wiki/search":
                q = query.get("q", [""])[0]
                self.send_json(private_wiki.search(self.root, q, limit=int(query.get("limit", ["30"])[0] or 30)))
                return
            if path == "/api/private-wiki/ask":
                q = query.get("q", [""])[0]
                self.send_json(private_wiki.ask_packet(self.root, q))
                return
            if path == "/api/private-wiki/doctor":
                self.send_json(private_wiki.doctor(self.root))
                return
            if path == "/api/private-wiki/verification-suite":
                self.send_json(private_wiki.verification_suite(self.root))
                return
            if path == "/api/ui-health":
                self.send_json({
                    "ok": True, "version": VERSION, "top_nav_enabled": True, "simple_mode_default": True,
                    "core_pages": [["cockpit", "职业驾驶舱"], ["live_buy", "现买盯盘"], ["risk_hub", "常用风控"], ["market_derivatives", "市场日历"], ["global_macro", "全球宏观"], ["auction", "打板风控"], ["nextday_review", "明日观察"], ["noise_gate", "AI过滤器"], ["morning_validator", "早盘验证"], ["manual", "手动记录"], ["kline", "专业图表"], ["knowledge", "知识入库"], ["event_backtest", "事件回测"], ["visual_report", "视觉报告"], ["close_review", "收盘复盘"], ["settings", "设置"]],
                    "advanced_hidden_by_default": True, "factor_radar": "CCI(5/6/7)+volatility_adaptive+quant_trace_proxy",
                    "auto_refresh_no_page_jump": True,
                    "layout_cn": "R9新增全球宏观七日雷达/花旗观点权重：FOMC、点阵图、CPI/PCE、非农、美股科技映射进入市场门禁和早盘验证。",
                    "trw_bridge": "V0.8.2 deep interop: token_share + wiki_import + market_search_noise_gate + report_export"
                })
                return
            if path in ("/api/legacy-assets", "/api/old-asset-migration"):
                self.send_json(legacy_assets_suite(self.root))
                return
            if path == "/api/personal-workbench":
                self.send_json(personal_workbench(self.root))
                return
            if path == "/api/personal-editor-suite":
                self.send_json(personal_editor.suite(self.root, trade_date=query.get("date", [None])[0]))
                return
            if path == "/api/rule-library":
                self.send_json(rule_library_suite(self.root))
                return
            if path == "/api/report-templates":
                self.send_json(report_templates_suite(self.root))
                return
            if path == "/api/theme-dictionary":
                self.send_json(theme_dictionary_suite(self.root))
                return
            if path == "/api/alpha-playbook":
                st = build_state(self.root, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json(st.get("alpha_playbook") or {})
                return
            if path == "/api/deep-research-templates":
                self.send_json(deep_research_templates())
                return
            if path == "/api/news-watchlist":
                self.send_json(official_source_watchlist())
                return
            if path == "/api/daily-report-suite":
                st = build_state(self.root, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json(st.get("daily_reports") or {})
                return
            if path == "/api/report-generate":
                kind = query.get("kind", ["morning"])[0]
                st = build_state(self.root, limit=120)
                self.send_json(generate_daily_report(self.root, kind, st))
                return
            if path == "/api/visual-report-suite":
                self.send_json(visual_report_suite(self.root))
                return
            if path == "/api/visual-report-generate":
                kind = query.get("kind", ["close"])[0]
                st = build_state(self.root, limit=120)
                self.send_json(generate_visual_report(self.root, kind, st))
                return
            if path == "/visual-report/view":
                rp = safe_report_path(self.root, query.get("file", [None])[0])
                if not rp:
                    self.send_bytes(b"<html><body><h2>No visual report yet</h2><p>Go to StockMonitor visual report page and generate one.</p></body></html>", status=404, content_type="text/html; charset=utf-8")
                    return
                self.send_bytes(rp.read_bytes(), content_type="text/html; charset=utf-8")
                return
            if path == "/api/kline-pro-suite":
                st = build_state(self.root, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json(st.get("kline_pro") or {})
                return
            if path == "/api/kline-timing-suite":
                st = build_state(self.root, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json(st.get("kline_timing") or {})
                return
            if path == "/api/event-chan-suite":
                st = build_state(self.root, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json(st.get("event_chan") or {})
                return
            if path == "/api/quant-exit-suite":
                st = build_state(self.root, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json(st.get("quant_exit") or {})
                return
            if path == "/api/technical-indicators-suite":
                st = build_state(self.root, limit=int(query.get("limit", ["120"])[0] or 120))
                self.send_json(st.get("technical_indicators") or {})
                return
            if path == "/api/pro-chart-suite":
                code = query.get("code", [""])[0]
                klt = query.get("klt", ["101"])[0]
                limit = int(query.get("limit", ["250"])[0] or 250)
                no_fetch = str(query.get("no_fetch", ["0"])[0]).lower() in ("1", "true", "yes")
                self.send_json(pro_chart_suite(self.root, code=code, klt=klt, limit=limit, no_fetch=no_fetch))
                return
            if path == "/api/kline-history":
                code = query.get("code", [""])[0]
                klt = query.get("klt", ["101"])[0]
                fqt = query.get("fqt", ["1"])[0]
                limit = int(query.get("limit", ["250"])[0] or 250)
                refresh = str(query.get("refresh", ["0"])[0]).lower() in ("1", "true", "yes")
                rows, _ = data_store.read_market_rows(self.root)
                resolved_code, snap, hits = resolve_stock_query(rows, code)
                res = data_store.fetch_kline_public(self.root, code=resolved_code or code, klt=klt, fqt=fqt, limit=limit, refresh=refresh)
                if isinstance(res, dict):
                    res["query"] = code
                    res["resolved_code"] = resolved_code
                    res["resolved_name"] = (snap or {}).get("name")
                    res["search_hits"] = [{"代码": x.get("code"), "名称": x.get("name"), "题材": x.get("theme_cn") or x.get("theme")} for x in (hits or [])[:8]]
                self.send_json(res)
                return
            if path in ("/api/realtime-refresh-start", "/api/realtime-refresh-all-start"):
                self.send_json(data_store.start_background_refresh(self.root))
                return
            if path in ("/api/realtime-refresh-now", "/api/realtime-refresh-all"):
                self.send_json(data_store.refresh_market_snapshot(self.root))
                return
            if path == "/api/refresh-status":
                self.send_json(data_store.get_refresh_status(self.root))
                return
            if path == "/api/crawler-suite":
                self.send_json(public_crawler.crawler_suite(self.root))
                return
            if path in ("/api/crawl-start", "/api/data-crawl-start"):
                targets = query.get("targets", ["all"])[0]
                self.send_json(public_crawler.start_background_crawl(self.root, targets=targets))
                return
            if path in ("/api/crawl-now", "/api/data-crawl-now"):
                targets = query.get("targets", ["all"])[0]
                self.send_json(public_crawler.run_crawlers(self.root, targets=targets))
                return
            if path == "/api/crawl-status":
                self.send_json(public_crawler.get_status(self.root))
                return
            if path == "/api/source-health":
                self.send_json(source_health(self.root))
                return
            if path == "/api/stock-pool-profile":
                self.send_json(build_state(self.root, limit=40).get("stock_pool_policy") or {})
                return
            if path == "/api/auto-snapshot-suite":
                self.send_json(snapshot_archiver.snapshot_suite(self.root))
                return
            if path == "/api/auto-snapshot/run":
                label = query.get("label", [""])[0]
                refresh = (query.get("refresh", ["0"])[0] == "1")
                crawl = (query.get("crawl", ["0"])[0] == "1")
                event_flag = (query.get("event_backtest", ["0"])[0] == "1")
                self.send_json(snapshot_archiver.run_snapshot_archive(self.root, label=label or None, refresh=refresh, crawl=crawl, run_event_backtest=event_flag))
                return
            if path == "/api/event-backtest-suite":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(event_backtest_suite(self.root, rows, wb))
                return
            if path == "/api/event-backtest/archive-snapshot":
                rows, meta = data_store.read_market_rows(self.root)
                self.send_json(archive_current_snapshot(self.root, rows, meta, label="api_manual"))
                return
            if path == "/api/event-backtest/auto-run":
                refresh = (query.get("refresh", ["0"])[0] == "1")
                crawl = (query.get("crawl", ["1"])[0] != "0")
                archive = (query.get("archive", ["1"])[0] != "0")
                self.send_json(auto_event_backtest(self.root, refresh=refresh, crawl=crawl, archive=archive))
                return
            if path == "/api/strategy-lab":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(strategy_lab_suite(self.root, rows, wb))
                return
            if path == "/api/signals/register":
                rows, meta = data_store.read_market_rows(self.root)
                wb = build_workbench(self.root, rows, meta, limit=120)
                self.send_json(register_current_signals(self.root, rows, wb))
                return
            if path == "/api/backtest/run":
                self.send_json(run_backtest(self.root))
                return
            self.send_json({"ok": False, "error": "not_found", "path": path, "version": VERSION}, status=404)
        except Exception as exc:
            self.send_json({"ok": False, "version": VERSION, "error": f"{type(exc).__name__}: {exc}", "path": path}, status=500)


def bind_host() -> str:
    return os.environ.get("SM_HOST", "127.0.0.1")


def bind_port() -> int:
    try:
        return int(os.environ.get("SM_PORT", str(DEFAULT_PORT)))
    except Exception:
        return DEFAULT_PORT


def print_banner(host: str, port: int, root: Path) -> None:
    print("========================================================")
    print("StockMonitor V20.2.18 R9 Global Macro Citi + Morning Validator")
    print(f"URL     : http://127.0.0.1:{port}/?v=202180")
    print(f"Health  : http://127.0.0.1:{port}/api/health")
    print(f"Lite    : http://127.0.0.1:{port}/api/workbench-lite")
    print(f"Root    : {root}")
    print("No Level-2. No broker. No auto order.")
    print("Keep this window open. Closing it stops the server.")
    print("========================================================")


def main() -> int:
    root = root_dir()
    root.mkdir(parents=True, exist_ok=True)
    Handler.root = root
    host = bind_host()
    port = bind_port()
    httpd = ThreadingHTTPServer((host, port), Handler)
    try:
        auto_cfg = settings.automation_config(root)
        if auto_cfg.get("auto_start_concept_scheduler", True):
            start_background_capture(root, interval_sec=int(auto_cfg.get("concept_interval_sec") or 300))
    except Exception as exc:
        print(f"Auto concept scheduler start skipped: {type(exc).__name__}: {exc}")
    print_banner(host, port, root)
    if os.environ.get("SM_NO_BROWSER", "0") not in ("1", "true", "TRUE"):
        try:
            webbrowser.open(f"http://127.0.0.1:{port}/?v=202180")
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Stopping StockMonitor V20...")
    finally:
        try:
            httpd.server_close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
