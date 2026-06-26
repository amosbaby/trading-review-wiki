# R8 早盘验证器测试报告

## 静态检查

- 新增 `stockmonitor/v20/morning_validator.py`。
- `app_server.py` 已接入 `/api/morning-validator-suite`、`/api/morning-validator/run`、`/api/morning-validator/early-news`。
- 前端新增常用页 `早盘验证`。
- 新增 Windows 计划任务安装/卸载脚本。

## 功能检查

- 读取 `data/knowledge_observation/noise_gate_latest.json` 的 S/A/B 计划。
- 无计划时会降级调用本地噪音过滤生成候选。
- 读取早盘资料摘要，不把全文反复送入 AI。
- 规则先筛，AI 只处理前排精简证据包。
- 输出保存到 `data/morning_validation/latest.json` 和按日期/阶段归档 JSON。
- 同步生成 Wiki Markdown 报告，便于 Trading Review Wiki 后续搜索。

## 安全

仅观察验证，不自动买卖。
