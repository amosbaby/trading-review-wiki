# StockMonitor V20.2.10 Upgrade Summary

已将系统升级为自动快照 + 事件回测版。

## 你现在有了什么

1. 每日关键节点自动保存真实市场快照。
2. 15:10 锁定 final 切片，15:25 自动做事件回测和复盘。
3. 首页菜单新增“自动快照”页面。
4. 所有快照写入 market_history / market_intraday / manifest / run_log。
5. 保留不下单、不连券商、仅研究复盘的安全边界。

## 推荐使用

先运行 START_V20_2_10_RECOMMENDED_ASCII.bat，再运行 INSTALL_V20_2_10_WINDOWS_AUTO_SNAPSHOT_TASKS_ASCII.bat。
