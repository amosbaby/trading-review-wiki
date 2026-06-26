# -*- coding: utf-8 -*-
from __future__ import annotations
import json, os, time, urllib.request, urllib.parse
from pathlib import Path
from typing import Any, Dict

VERSION = "V20.2.12"
PORT = int(os.environ.get("SM_PORT", "8186"))
BASE = f"http://127.0.0.1:{PORT}"
ROOT = Path(__file__).resolve().parents[1]


def fetch(path: str, timeout: float = 10.0) -> Dict[str, Any]:
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def main() -> int:
    hard, warn = [], []
    checks: Dict[str, Any] = {}
    t0=time.time()
    try:
        h=fetch('/api/health', 5)
        checks['health']=h.get('version')
        checks['no_level2']=h.get('no_level2') is True
        if h.get('version') != VERSION:
            hard.append(f"health version mismatch: {h.get('version')}")
        if not h.get('no_level2'):
            hard.append('no_level2 flag missing')
    except Exception as e:
        hard.append(f'health failed: {e!r}')
        print(json.dumps({'version':VERSION,'hard_fails':hard,'hard_fail_total':len(hard)},ensure_ascii=False,indent=2)); return 1
    try:
        t=time.time(); lite=fetch('/api/workbench-lite?limit=120', 12); checks['lite_ms']=int((time.time()-t)*1000)
        checks['lite_version']=lite.get('version')
        checks['full_market_count']=lite.get('full_market_count')
        checks['lite_cache_mode']=lite.get('lite_cache_mode')
        if lite.get('version') != VERSION:
            hard.append(f"lite version mismatch: {lite.get('version')}")
        hyd={
            'theme_buckets':len(lite.get('theme_buckets') or []),
            'concept_inflow':len(((lite.get('concept_flow') or {}).get('top_inflow') or [])),
            'flow_rows':len(((lite.get('concept_flow') or {}).get('flow_rows') or [])),
            'risk_gates':len(lite.get('risk_gates') or []),
            'strategy_gates':len(((lite.get('strategy_suite') or {}).get('gates') or [])),
            'kline_candidates':len(((lite.get('kline_pro') or {}).get('candidates') or [])),
            'timing_candidates':len(((lite.get('kline_timing') or {}).get('candidates') or [])),
            'event_terms':len(((lite.get('event_chan') or {}).get('terms') or [])),
            'quant_exit_gates':len(((lite.get('quant_exit') or {}).get('gates') or [])),
            'indicator_rows':len(((lite.get('technical_indicators') or {}).get('rows') or [])),
            'alpha_rows':len(((lite.get('alpha_window') or {}).get('rows') or [])),
            'money_bag_rows':len(((lite.get('money_bag') or {}).get('rows') or [])),
            'auction_rules':len(((lite.get('auction_trap') or {}).get('hard_rules') or [])),
            'daily_sections':len(((lite.get('daily_reports') or {}).get('sections') or [])),
            'research_templates':len(((lite.get('deep_research_templates') or {}).get('templates') or [])),
            'news_sources':len(((lite.get('news_watchlist') or {}).get('sources') or [])),
            'closed_loop_stages':len(((lite.get('closed_loop') or {}).get('stages') or [])),
            'portfolio_auto_candidates':len(((lite.get('portfolio_suite') or {}).get('auto_candidates') or [])),
            'week_pilot_steps':len(((lite.get('live_week_plan') or {}).get('steps') or [])),
            'scorecard_rows':len(((lite.get('signal_scorecard') or {}).get('rows') or [])),
            'concept_replay_frames':len(((lite.get('concept_replay') or {}).get('timeline') or [])),
            'ai_review_roles':len(((lite.get('ai_review_center') or {}).get('roles') or [])),
            'event_backtest_events':int((lite.get('event_backtest') or {}).get('event_count') or 0),
        }
        checks['hydration']=hyd
        if (lite.get('full_market_count') or 0) >= 3500:
            for k,v in hyd.items():
                if k in ('money_bag_rows','scorecard_rows') and v == 0:
                    checks[k + '_note'] = 'optional or requires accumulated signals'
                elif v <= 0:
                    hard.append(f'{k}=0')
        else:
            warn.append('full_market_count<3500; refresh market snapshot to validate data hydration')
    except Exception as e:
        hard.append(f'workbench-lite failed: {e!r}')
    endpoints=['/api/alpha-playbook','/api/deep-research-templates','/api/news-watchlist','/api/daily-report-suite','/api/source-health','/api/crawler-suite','/api/strategy-lab','/api/portfolio-suite','/api/closed-loop-suite','/api/live-week-plan','/api/signal-scorecard','/api/concept-flow-replay','/api/ai-review-center','/api/ai-review-packet?kind=close','/api/ui-health','/api/settings-suite','/api/ai-config','/api/private-wiki-suite','/api/private-wiki/doctor','/api/private-wiki/verification-suite','/api/event-backtest-suite']
    for ep in endpoints:
        try:
            j=fetch(ep, 10); checks[ep]=bool(j.get('ok', True) is not False)
            if j.get('ok') is False:
                hard.append(f'{ep} returned ok=false')
        except Exception as e:
            hard.append(f'{ep} failed: {e!r}')
    try:
        st=fetch('/api/settings-suite', 8); checks['settings_ok']=bool(st.get('ok')); checks['ai_configured']=bool(((st.get('ai') or {}).get('configured'))); checks['simple_core_pages']=len(((st.get('ux') or {}).get('core_pages') or []))
        core_pages = [x[0] for x in ((st.get('ux') or {}).get('core_pages') or []) if isinstance(x, list) and x]
        checks['pro_chart_in_core_menu'] = 'kline' in core_pages
        if len(((st.get('ux') or {}).get('core_pages') or [])) < 6:
            hard.append('core menu too short')
        if 'kline' not in core_pages:
            hard.append('professional chart not in core menu')
        checks['knowledge_in_core_menu'] = 'knowledge' in core_pages
        if 'knowledge' not in core_pages:
            hard.append('private knowledge wiki not in core menu')
        checks['viewpoints_in_core_menu'] = 'viewpoints' in core_pages
        if 'viewpoints' not in core_pages:
            hard.append('viewpoint verification not in core menu')
    except Exception as e:
        hard.append(f'settings-suite failed: {e!r}')
    try:
        pc = fetch('/api/pro-chart-suite?code=300308&no_fetch=1', 8)
        checks['pro_chart_ok'] = bool(pc.get('ok'))
        checks['pro_chart_anchors'] = len(pc.get('anchors') or [])
        checks['pro_chart_linkage'] = len(pc.get('sector_linkage') or [])
        checks['pro_chart_no_level2'] = pc.get('no_level2') is True
        app_js = (ROOT / 'stockmonitor' / 'v20' / 'app_server.py').read_text(encoding='utf-8', errors='replace')
        checks['pro_chart_hover_tooltip'] = ('showChartTip' in app_js and 'data-tip' in app_js)
        checks['pro_chart_core_anchor_filter'] = ('coreAnchors' in app_js and '完整锚点在下方表格' in app_js)
        if not checks['pro_chart_hover_tooltip']:
            hard.append('pro-chart hover tooltip missing')
        if not checks['pro_chart_core_anchor_filter']:
            hard.append('pro-chart core anchor filter missing')
        if not pc.get('ok'):
            hard.append('pro-chart-suite ok=false')
        if len(pc.get('anchors') or []) < 5 and (checks.get('full_market_count') or 0) >= 3500:
            hard.append('pro-chart anchors too few')
        elif len(pc.get('anchors') or []) < 5:
            warn.append('pro-chart anchors require market snapshot or public kline cache')
        if len(pc.get('sector_linkage') or []) < 1 and (checks.get('full_market_count') or 0) >= 3500:
            hard.append('sector linkage empty')
    except Exception as e:
        hard.append(f'pro-chart-suite failed: {e!r}')
    try:
        ff=fetch('/api/finflow-probe', 15); checks['finflow_probe_ok']=bool(ff.get('ok')); checks['finflow_message']=ff.get('message_cn')
    except Exception as e:
        checks['finflow_probe_error']=repr(e)

    try:
        c=fetch('/api/concept-flow/capture-now?proxy=1', 12); checks['concept_capture_ok']=bool(c.get('ok')); checks['concept_capture_source']=c.get('source_type')
        if not c.get('ok'):
            hard.append('concept-flow capture failed')
    except Exception as e:
        hard.append(f'concept-flow capture failed: {e!r}')
    try:
        ai=fetch('/api/ai-review-generate?kind=close&external=0', 20); checks['ai_review_ok']=bool(ai.get('ok')); checks['ai_review_path']=ai.get('path')
        if not ai.get('ok'):
            hard.append('ai-review generation failed')
    except Exception as e:
        hard.append(f'ai-review generation failed: {e!r}')
    try:
        kw=fetch('/api/private-wiki-suite', 8); checks['private_wiki_ok']=bool(kw.get('ok')); checks['private_wiki_counts']=(kw.get('summary') or {})
        sample={'title':'审计样例-不作为交易依据','text':'中际旭创 CPO 产业链资料：社区讨论称订单改善，但需要公告和财报验证。只入库为待验证观点。','theme':'CPO','tags':'审计,待验证'}
        data=json.dumps(sample,ensure_ascii=False).encode('utf-8')
        req=urllib.request.Request(BASE+'/api/private-wiki/ingest',data=data,headers={'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(req,timeout=10) as r: ing=json.loads(r.read().decode('utf-8',errors='replace'))
        checks['private_wiki_ingest_ok']=bool(ing.get('ok')); checks['private_wiki_fact_writes']=ing.get('fact_writes')
        sr=fetch('/api/private-wiki/search?q='+urllib.parse.quote('中际旭创'), 8); checks['private_wiki_search_count']=sr.get('count')
        vp=fetch('/api/private-wiki/verification-suite', 8); checks['viewpoint_total']=(vp.get('summary') or {}).get('total'); checks['viewpoint_pending']=(vp.get('summary') or {}).get('pending')
        first=(vp.get('pending') or vp.get('pending_today') or [{}])[0]
        checks['viewpoint_conditions_ok']=bool(first.get('validation_conditions'))
        if not checks['viewpoint_conditions_ok']:
            hard.append('viewpoint validation conditions missing')
        vid=first.get('id')
        if vid:
            upd=json.dumps({'id':vid,'status':'部分验证','note':'审计更新：验证中心状态流转测试'},ensure_ascii=False).encode('utf-8')
            req=urllib.request.Request(BASE+'/api/private-wiki/verification-update',data=upd,headers={'Content-Type':'application/json'},method='POST')
            with urllib.request.urlopen(req,timeout=10) as r: updj=json.loads(r.read().decode('utf-8',errors='replace'))
            checks['viewpoint_update_ok']=bool(updj.get('ok'))
        if not ing.get('ok'):
            hard.append('private wiki ingest failed')
    except Exception as e:
        hard.append(f'private wiki failed: {e!r}')

    try:
        t=time.time(); s=fetch('/api/search?q='+urllib.parse.quote('中际旭创'), 8); checks['search_ms']=int((time.time()-t)*1000); checks['search_items']=s.get('count')
        if not s.get('items'):
            warn.append('search returned no items for 中际旭创; snapshot may not include it')
    except Exception as e:
        hard.append(f'search failed: {e!r}')
    try:
        r=fetch('/api/report-generate?kind=morning', 15); checks['report_generated']=bool(r.get('ok')); checks['report_path']=r.get('path')
        if not r.get('ok'):
            hard.append('report generation failed')
    except Exception as e:
        hard.append(f'report generation failed: {e!r}')
    out={
        'version':VERSION,
        'hard_fails':hard,
        'warnings':warn,
        'checks':checks,
        'hard_fail_total':len(hard),
        'warning_total':len(warn),
        'elapsed_ms':int((time.time()-t0)*1000),
        'explanation_cn':'hard_fail_total=0表示简洁菜单、专业图表、私有知识库、观点验证中心、闭环中心、资金回放、AI本地复盘链路通过；个人假设默认待验证，不直接参与买卖。'
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if not hard else 1

if __name__ == '__main__':
    raise SystemExit(main())
