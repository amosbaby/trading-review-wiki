# V19.17.1 公开自动采集输出文件

自动爬虫写入以下文件：

- `data/concept_flow/YYYY-MM-DD/latest.json`：概念/行业资金流切片
- `data_sources/risk_events.auto.jsonl`：公告风险事件
- `data_sources/dragon_tiger.auto.json`：龙虎榜/席位
- `data_sources/etf_margin.auto.json`：ETF/两融/宽基
- `data_sources/external_linkage.auto.json`：A50/港股/汇率/外盘
- `data_sources/futures_materials.auto.json`：期货/材料/产业链
- `data_sources/microstructure.auto.json`：非 Level-2 快照代理微结构
- `data_sources/crawler_status_v19171.json`：最近一次采集状态

所有 `.auto.*` 文件均可被手工文件覆盖/补充。系统读取时会合并手工数据与自动数据，真实数据优先，缺失时降级为快照代理。
