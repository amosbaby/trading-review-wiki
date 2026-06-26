# R6 修复测试报告

## 修复点

- 修复 `START_HERE_ASCII.bat` 选项 1 调用不存在的 `START_STABLE_DESKTOP_NO_FLASH_R5_ASCII.bat`。
- 新增 `START_STABLE_DESKTOP_NO_FLASH_R6_ASCII.bat`。
- 新增 `START_FOR_LIVE_TRADING_ASCII.bat`，用于明日实盘直接启动。
- 保留 `START_STABLE_DESKTOP_NO_FLASH_R5_ASCII.bat` 作为兼容别名。
- 保持 `tauri.conf.json` 中 `bundle.resources=[]`，避免 `stockmonitor_embedded/**` 资源 glob 错误。
- 保持 `devUrl=http://127.0.0.1:1420`，桌面端通过静态预览服务加载页面。

## 静态检查

- 菜单调用的 R6 启动脚本存在。
- 兼容 R5 启动脚本存在。
- `package.json`、`src-tauri/tauri.conf.json`、`stockmonitor_embedded/stockmonitor/v20/app_server.py` 存在。
- 内置 `.protoc/bin/protoc.exe` 存在。
- zip 完整性检查通过。

## 说明

当前环境不是 Windows 桌面环境，无法实际打开 Tauri 窗口观察 UI，但已修复导致“输入 1 回车闪一下没反应”的确定性脚本问题。
