# R7 知识中台桥接稳定版测试报告

测试时间：生成包时执行。

## 已完成

- Python 编译检查：`stockmonitor_embedded/stockmonitor/v20/app_server.py` 通过。
- Python 编译检查：`stockmonitor_embedded/stockmonitor/v20/trw_bridge.py` 通过。
- 启动脚本静态检查：`START_HERE_ASCII.bat` 选项 1 指向 `START_STABLE_DESKTOP_NO_FLASH_R7_ASCII.bat`。
- StockMonitor 内嵌页 AbortError 处理逻辑已替换为“保留上一快照/静默取消”。
- Wiki 互通中心新增“盘中轻互通”和“盘后完整互通”。
- 压缩包完整性检查：通过。

## 未在当前环境完成

当前运行环境不是 Windows 桌面环境，无法肉眼打开 Tauri 桌面窗口验证显示效果。Windows 端使用时若有问题，请优先用 `START_FOR_LIVE_TRADING_ASCII.bat`，并保留三个黑色窗口。

## 实盘建议

盘中只使用轻互通和盯盘页面，盘后做完整互通。
