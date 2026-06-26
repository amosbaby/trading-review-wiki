# TRW083 R9 测试报告

## 检查项

- 新增 `stockmonitor/v20/global_macro.py`
- `app_server.py` 已接入 `global_macro` 状态、页面和 `/api/global-macro-suite`
- `morning_validator.py` 已读取全球宏观/花旗观点作为 9:27/9:35 验证门禁
- 新增数据模板：
  - `data_sources/global_macro_calendar.example.json`
  - `data_sources/citi_views.example.json`
  - `data_sources/us_market_snapshot.example.json`
- 新增启动脚本：`START_STABLE_DESKTOP_NO_FLASH_R9_ASCII.bat`
- `START_HERE_ASCII.bat` 和 `START_FOR_LIVE_TRADING_ASCII.bat` 已指向 R9

## 通过项

- Python 编译检查通过
- `global_macro.suite()` 本地调用通过
- `morning_validator.run(stage=0927, use_ai=False)` 本地调用通过
- 压缩包完整性检查通过

## 注意

当前环境不是 Windows 桌面环境，无法实际打开 Tauri 桌面窗口；本测试覆盖 Python 后端、静态启动脚本路径和 zip 完整性。
