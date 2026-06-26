# FinFlow / 概念资金流导入说明

把概念资金流数据放在本目录，支持：

- `latest.json`
- `YYYY-MM-DD.json`
- `concept_flow_YYYY-MM-DD.json`

推荐结构：

```json
{
  "date": "2026-06-05",
  "source": "FinFlow/你的采集源",
  "updated_at": "2026-06-05 15:00:00",
  "frames": [
    {"time": "09:35", "inflow": [{"name": "半导体", "net": 1200000000}], "outflow": []},
    {"time": "15:00", "inflow": [{"name": "PCB", "net": 1800000000}], "outflow": []}
  ]
}
```

系统会自动写入 `data/concept_flow/YYYY-MM-DD/1500.final.json`，作为收盘复盘口径。
