# Trading Review Wiki 0.8.0 + 盯盘多功能整合版

这个整合包把 `盯盘多功能 / StockMonitor V20.2.16` 放进了 `trading-review-wiki-0.8.0`，打开 Trading Review Wiki 后，左侧导航会新增：

- **盯盘系统**

进入后会自动启动本机内置的 StockMonitor 服务，并在 Wiki 内部嵌入显示。

## 新增能力

1. **一个入口使用两套系统**
   - Trading Review Wiki：复盘、知识库、图谱、检索、AI 对话。
   - StockMonitor：职业驾驶舱、常用风控、打板风控、现买盯盘、专业图表、明日观察、视觉报告、事件回测、自动快照、手动记录。

2. **自动接入本机盯盘服务**
   - 默认端口：`8186`
   - 默认地址：`http://127.0.0.1:8186/?v=202160&embedded=trading-review-wiki`
   - 进入“盯盘系统”页面时会自动尝试启动。

3. **保留独立打开能力**
   - 在“盯盘系统”页面可以点击“独立打开”，适合多屏盯盘。

4. **不连接券商，不自动下单**
   - 盯盘系统仍然只是本地复盘、观察、风控、候选和记录工具。

## 运行要求

Trading Review Wiki 原本需要的环境不变，另外 StockMonitor 需要本机有 Python 3。

如果系统找不到 Python，可以设置环境变量：

```text
TRW_STOCKMONITOR_PYTHON=C:\Path\To\python.exe
```

## 目录说明

```text
stockmonitor_embedded/
```

这里是内置的盯盘多功能系统。不要单独删除这个目录，否则 Wiki 内的“盯盘系统”无法启动。

主要数据仍在：

```text
stockmonitor_embedded/data/
stockmonitor_embedded/configs/
stockmonitor_embedded/reports/
stockmonitor_embedded/private_knowledge/
stockmonitor_embedded/stockmonitor_runtime/
```

## 常用路径

视觉报告：

```text
stockmonitor_embedded/reports/daily_visual/
```

事件回测报告：

```text
stockmonitor_embedded/reports/event_backtest/
```

每日快照：

```text
stockmonitor_embedded/data/market_history/
stockmonitor_embedded/data/market_intraday/
```

个人持仓、计划、自选：

```text
stockmonitor_embedded/configs/legacy_selected/
```

今日交易记录：

```text
stockmonitor_embedded/data/personal_trades/
```

## 使用建议

- 日常复盘、知识沉淀：用 Trading Review Wiki。
- 盘前、盘中、风控、图表、事件回测：进入 Wiki 左侧的“盯盘系统”。
- 多屏盯盘：点击“独立打开”。
- 如果盯盘页面显示等待启动，先确认 Python 3 是否已安装。
