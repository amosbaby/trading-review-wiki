# StockMonitor V20.2.10 Auto Snapshot Event Replay CN

## 本次升级

V20.2.10 已接入每日真实市场快照自动归档、盘中节点保存、final锁定、事件回测自动触发。

## 新增核心

- 新增页面：自动快照。
- 新增模块：stockmonitor.v20.snapshot_archiver。
- 新增CLI：python -m stockmonitor.v20.snapshot_archive_cli。
- 新增API：/api/auto-snapshot-suite，/api/auto-snapshot/run。
- 新增Windows计划任务安装脚本。

## 自动节点

09:25 竞价定位

09:35 开盘承接

10:00 主桶确认

10:30 分歧强弱

11:30 午盘定性

14:00 午后回流

14:30 尾盘风险

15:00 终盘快照

15:10 final归档

15:25 事件回测 + T+1/T+3/T+5回填

## 运行方式

Start UI: START_V20_2_10_RECOMMENDED_ASCII.bat

Install automation: INSTALL_V20_2_10_WINDOWS_AUTO_SNAPSHOT_TASKS_ASCII.bat

Check status: RUN_V20_2_10_SNAPSHOT_STATUS_ASCII.bat

Manual snapshot: RUN_V20_2_10_SNAPSHOT_ARCHIVE_ASCII.bat manual --refresh

Manual replay: RUN_V20_2_10_AUTO_REPLAY_ASCII.bat

## 输出路径

- data/market_history/YYYY-MM-DD.json
- data/market_intraday/YYYY-MM-DD/HHMM.json
- data/market_intraday/YYYY-MM-DD/<label>.json
- data/market_intraday/YYYY-MM-DD/manifest.json
- data/market_archive/status.json
- data/market_archive/run_log.jsonl
- reports/event_backtest/YYYY-MM-DD_event_backtest_review.md

## 安全边界

仅保存公开行情和本地研究结果；不连接券商，不读取账户，不自动下单。
