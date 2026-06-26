# StockMonitor V20.2.10 Test Report

- hard_fail_total: 0
- warning_total: 3
- version: V20.2.10

## Notes

- Core server, workbench-lite, private wiki, viewpoint verification, AI local review, concept replay, event backtest API passed local audit.
- Warnings are expected when no real full-market snapshot has been refreshed in the package environment.
- Event backtest will become statistically useful after enough daily snapshots are accumulated.

```json
{
  "version": "V20.2.10",
  "hard_fails": [],
  "warnings": [
    "full_market_count<3500; refresh market snapshot to validate data hydration",
    "pro-chart anchors require market snapshot or public kline cache",
    "search returned no items for 中际旭创; snapshot may not include it"
  ],
  "checks": {
    "health": "V20.2.10",
    "no_level2": true,
    "lite_ms": 39,
    "lite_version": "V20.2.10",
    "full_market_count": 0,
    "lite_cache_mode": "known_path_no_recursive_scan",
    "hydration": {
      "theme_buckets": 0,
      "concept_inflow": 0,
      "flow_rows": 0,
      "risk_gates": 7,
      "strategy_gates": 6,
      "kline_candidates": 0,
      "timing_candidates": 0,
      "event_terms": 8,
      "quant_exit_gates": 6,
      "indicator_rows": 0,
      "alpha_rows": 0,
      "money_bag_rows": 0,
      "auction_rules": 5,
      "daily_sections": 6,
      "research_templates": 12,
      "news_sources": 5,
      "closed_loop_stages": 6,
      "portfolio_auto_candidates": 0,
      "week_pilot_steps": 5,
      "scorecard_rows": 0,
      "concept_replay_frames": 1,
      "ai_review_roles": 4,
      "event_backtest_events": 0
    },
    "/api/alpha-playbook": true,
    "/api/deep-research-templates": true,
    "/api/news-watchlist": true,
    "/api/daily-report-suite": true,
    "/api/source-health": true,
    "/api/crawler-suite": true,
    "/api/strategy-lab": true,
    "/api/portfolio-suite": true,
    "/api/closed-loop-suite": true,
    "/api/live-week-plan": true,
    "/api/signal-scorecard": true,
    "/api/concept-flow-replay": true,
    "/api/ai-review-center": true,
    "/api/ai-review-packet?kind=close": true,
    "/api/ui-health": true,
    "/api/settings-suite": true,
    "/api/ai-config": true,
    "/api/private-wiki-suite": true,
    "/api/private-wiki/doctor": true,
    "/api/private-wiki/verification-suite": true,
    "/api/event-backtest-suite": true,
    "settings_ok": true,
    "ai_configured": false,
    "simple_core_pages": 12,
    "pro_chart_in_core_menu": true,
    "knowledge_in_core_menu": true,
    "viewpoints_in_core_menu": true,
    "pro_chart_ok": true,
    "pro_chart_anchors": 0,
    "pro_chart_linkage": 0,
    "pro_chart_no_level2": true,
    "pro_chart_hover_tooltip": true,
    "pro_chart_core_anchor_filter": true,
    "finflow_probe_ok": false,
    "finflow_message": "FinFlow探测失败；系统会自动使用自采公开源/快照代理。",
    "concept_capture_ok": true,
    "concept_capture_source": "snapshot_proxy",
    "ai_review_ok": true,
    "ai_review_path": "/mnt/data/stockmonitor_unzip/reports/ai_review/2026-06-16_close_ai_review.md",
    "private_wiki_ok": true,
    "private_wiki_counts": {
      "raw_count": 1,
      "wiki_count": 1,
      "fact_count": 1,
      "brain_count": 1,
      "link_count": 0
    },
    "private_wiki_ingest_ok": true,
    "private_wiki_fact_writes": 1,
    "private_wiki_search_count": 3,
    "viewpoint_total": 2,
    "viewpoint_pending": 1,
    "viewpoint_conditions_ok": true,
    "viewpoint_update_ok": true,
    "search_ms": 1,
    "search_items": 0,
    "report_generated": true,
    "report_path": "/mnt/data/stockmonitor_unzip/reports/daily/2026-06-16_morning_v20_2_7.md"
  },
  "hard_fail_total": 0,
  "warning_total": 3,
  "elapsed_ms": 248,
  "explanation_cn": "hard_fail_total=0表示简洁菜单、专业图表、私有知识库、观点验证中心、闭环中心、资金回放、AI本地复盘链路通过；个人假设默认待验证，不直接参与买卖。"
}
```
