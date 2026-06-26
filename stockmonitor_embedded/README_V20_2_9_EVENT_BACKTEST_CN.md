# StockMonitor V20.2.10 Event Backtest Auto Replay

## 本次升级核心

- 新增顶部核心菜单：`事件回测`
- 将当天和近期发生的事件转成可验证样本：涨幅榜、成交榜、右侧候选、概念资金流、龙虎榜、风险公告、ETF/两融、期货材料链。
- 自动回填 T+1 / T+3 / T+5 收益和最大回撤，形成事件类型记分卡。
- 新增快照归档：`data/market_history/YYYY-MM-DD.json` 和 `data/market_intraday/YYYY-MM-DD/HHMM.json`。
- 新增报告：`reports/event_backtest/YYYY-MM-DD_event_backtest_review.md`。
- 保留安全边界：不连接券商、不读账户、不自动下单。

## 启动

1. 双击 `START_V20_2_10_RECOMMENDED_ASCII.bat`
2. 打开 `http://127.0.0.1:8186/?v=202100`
3. 进入 `事件回测` 页，点击 `自动采集+归档+回测`

## 推荐每日流程

- 09:10 生成盘前计划。
- 盘中只看职业驾驶舱和主桶水位。
- 15:00 锁定final切片。
- 15:25 运行事件回测，让系统自动告诉你：哪类事件当天有效，哪类事件次日容易证伪。

## 一键脚本

- `RUN_V20_2_10_EVENT_BACKTEST_NOW_ASCII.bat`: 采集公开源，归档快照，运行事件回测。
- `RUN_V20_2_10_EVENT_BACKTEST_REFRESH_NOW_ASCII.bat`: 先刷新全市场行情，再运行事件回测。
- `INSTALL_V20_2_10_WINDOWS_EVENT_BACKTEST_TASK_ASCII.bat`: 安装15:25每日自动事件回测任务。

## 注意

初期历史切片不足时，页面会显示待回填，不会伪造胜率。连续积累60个交易日后，记分卡才更有统计意义。
