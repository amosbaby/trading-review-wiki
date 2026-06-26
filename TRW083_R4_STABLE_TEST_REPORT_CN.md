# R4 稳定桌面版测试报告

## 修复目标

- 修复桌面版显示 `localhost 拒绝连接`。
- 修复桌面版反复闪白。
- 保留 StockMonitor 后端 8186 与 Wiki 桌面入口。

## 静态检查结果

- `src-tauri/tauri.conf.json` 已将 `devUrl` 改为 `http://127.0.0.1:1420`。
- `bundle.resources` 保持空数组，避免 `stockmonitor_embedded/**` 打包 glob 失败。
- 新增 `START_STABLE_DESKTOP_NO_FLASH_R4_ASCII.bat`。
- 新增 `WAIT_FOR_TRW_PREVIEW_1420_ASCII.bat`。
- 新增 `WAIT_FOR_STOCKMONITOR_8186_ASCII.bat`。
- 新版启动流程不依赖 Vite HMR。

## 机制验证

R4 不再单独 `cargo run` 后让 Tauri 加载不存在的 `localhost:1420`，而是先启动静态预览服务：

```text
npx vite preview --host 127.0.0.1 --port 1420 --strictPort
```

确认 1420 可访问后，再启动 Tauri 桌面壳。

## 边界说明

我当前环境不是 Windows 桌面，无法肉眼打开 Tauri WebView 检查闪烁；但本版已经从启动链路上移除导致闪白的 HMR，并确保桌面壳加载前 1420 端口必须可访问。
