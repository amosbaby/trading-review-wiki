# TRW083 R2 闪白与启动体验修复测试报告

## 修复点

- 已移除 Tauri `stockmonitor_embedded/**` bundle resource 失败配置。
- 已在 `vite.config.ts` 忽略 StockMonitor 运行期写入目录：`stockmonitor_embedded/**`、`data/**`、`reports/**`、`raw/**`、`wiki/**`、`logs/**`。
- 已关闭 Vite HMR overlay，减少开发窗口闪白。
- 已让桌面模式设置 `SM_NO_BROWSER=1`，避免先弹 StockMonitor 浏览器页。
- 已让 StockMonitor standalone 启动脚本尊重外部 `SM_NO_BROWSER`。

## 本地静态检查

- `vite.config.ts` 补丁存在。
- `START_TAURI_DEV_FIXED_ASCII.bat` 包含 `SM_NO_BROWSER=1`。
- `START_STOCKMONITOR_ONLY_ASCII.bat` 不再强制覆盖 `SM_NO_BROWSER=0`。
- `tauri.conf.json` 的 `bundle.resources` 保持空数组，避免资源 glob 报错。

## 仍需用户本机验证

Tauri 桌面窗口最终运行依赖用户本机 Windows/Rust/MSVC/WebView2 环境。第一次编译耗时较长属于正常现象。
