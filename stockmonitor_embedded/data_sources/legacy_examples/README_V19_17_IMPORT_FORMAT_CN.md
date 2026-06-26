# V19.17.0 职业级数据导入格式

本系统不需要 Level-2。以下文件为可选增强数据，放入后系统会自动参与“职业风控”页面和量化策略矩阵。没有文件时系统仍可使用沪深 A 快照代理，但不会把代理数据伪装成真实资金流。

## 1. 公告 / 减持 / 解禁 / 监管 / 财报雷
文件：`data_sources/risk_events.jsonl`

每行一个 JSON：

```json
{"date":"2026-06-08","code":"300308","name":"中际旭创","event_type":"公告/减持/解禁/监管/财报","summary":"风险或利好摘要","source":"公告或来源链接/说明"}
```

## 2. 龙虎榜 / 游资 / 机构席位
文件：`data_sources/dragon_tiger.json`

```json
{
  "updated_at":"2026-06-08 17:30:00",
  "source":"手工导入/数据源名称",
  "items":[{"date":"2026-06-08","code":"300308","name":"中际旭创","buyer":"买方席位","seller":"卖方席位","net_buy":"净买入额","source":"来源"}]
}
```

## 3. ETF / 两融 / 宽基资金
文件：`data_sources/etf_margin.json`

```json
{"updated_at":"2026-06-08 15:30:00","source":"手工导入","items":[{"name":"沪深300ETF份额","value":"待填","change":"待填","source":"来源"}]}
```

## 4. A50 / 港股 / 汇率 / 外盘
文件：`data_sources/external_linkage.json`

```json
{"updated_at":"2026-06-08 09:00:00","source":"手工导入","items":[{"name":"富时A50期货","value":"待填","change_pct":0.0,"status":"待观察"}]}
```

## 5. 期货 / 材料 / 产业链价格
文件：`data_sources/futures_materials.json`

```json
{"updated_at":"2026-06-08 15:00:00","source":"手工导入","items":[{"name":"铜","price":"待填","change_pct":0.0,"industry_map":"电力设备/PCB/新能源"}]}
```

## 6. 非 Level-2 微结构代理
文件：`data_sources/microstructure.json`

```json
{"updated_at":"2026-06-08 09:35:00","source":"公开/手工/代理","items":[{"code":"300308","name":"中际旭创","metric":"竞价强弱/封单变化/尾盘回流","value":"摘要"}]}
```

## 7. FinFlow 概念资金流切片
推荐路径：`data/concept_flow/YYYY-MM-DD/1500.final.json`

```json
{
  "date":"2026-06-08",
  "time":"15:00",
  "top_inflow":[{"concept":"半导体","net":"待填","rank":1,"source":"FinFlow/本地"}],
  "top_outflow":[{"concept":"银行","net":"待填","rank":1,"source":"FinFlow/本地"}]
}
```
