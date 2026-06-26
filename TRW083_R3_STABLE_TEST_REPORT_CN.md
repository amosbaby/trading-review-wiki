# R3 稳定桌面版测试报告

## 已修复目标

- 修复桌面开发模式因 Vite HMR / 文件监听导致的周期性白屏闪烁。
- 保留浏览器模式、StockMonitor 单独模式、Tauri debug fallback。
- 保留 StockMonitor 后端数据刷新能力。

## 静态检查结果

- `src-tauri/tauri.conf.json` JSON 解析通过。
- `bundle.resources` 为空，已移除会导致编译失败的 `stockmonitor_embedded/**` glob。
- `vite.config.ts` 已加入稳定桌面模式开关。
- 新增稳定桌面启动脚本：`START_TAURI_DESKTOP_STABLE_ASCII.bat`。
- `START_HERE_ASCII.bat` 已将稳定桌面模式设为第一选项。
- `stockmonitor_embedded/stockmonitor/v20/app_server.py` 存在。

## 运行方式差异

- R2 的桌面模式：`tauri dev` + Vite dev server，可能被 HMR / 文件变化触发闪白。
- R3 的稳定桌面模式：`npm run build` + `cargo run`，不使用 Vite HMR。

## 当前环境限制

当前容器不是 Windows 桌面环境，无法实际打开 Tauri WebView 窗口观察闪烁。因此本次测试覆盖配置、脚本、路径和后端代码静态检查；最终桌面窗口体验需要在你的 Windows 本机验证。
