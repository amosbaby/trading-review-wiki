# V20 公开数据源目录

自动爬虫会尝试写入：

```text
data/concept_flow/YYYY-MM-DD/latest.json
data_sources/risk_events.auto.jsonl
data_sources/dragon_tiger.auto.json
data_sources/etf_margin.auto.json
data_sources/external_linkage.auto.json
data_sources/futures_materials.auto.json
data_sources/microstructure.auto.json
data_sources/crawler_status_v20.json
```

这些都是非 Level-2 公开数据或本地快照代理。失败不会阻塞首页。
