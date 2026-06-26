# R3 稳定桌面版说明

这版专门处理桌面版几秒钟闪白的问题。

## 核心修复

1. 新增 `START_TAURI_DESKTOP_STABLE_ASCII.bat`。
   - 先执行 `npm run build` 生成生产版前端。
   - 再用 `cargo run` 启动 Tauri 桌面壳。
   - 不启动 Vite HMR，不启动热更新 WebSocket，因此不会因为文件变化导致桌面 WebView 闪白。

2. `START_HERE_ASCII.bat` 默认第一项改为稳定桌面模式。

3. `vite.config.ts` 增加稳定桌面环境开关：
   - `TRW_STABLE_DESKTOP=1`
   - `TRW_DISABLE_HMR=1`
   在该模式下关闭 HMR 和文件监听。

4. StockMonitor 嵌入视图减少状态轮询频率，避免 iframe 被无意义刷新。

5. `tauri.conf.json` 继续保持 bundle resources 为空，避免 `stockmonitor_embedded/**` glob 编译错误。

## 推荐启动

解压到短路径，例如：

```bat
D:\TRW083_R3\
```

双击：

```bat
START_HERE_ASCII.bat
```

选择：

```text
1. Stable desktop mode - recommended, no HMR/no flashing
```

第一次会进行生产构建和 Rust 编译，可能比较慢。后续会明显变快。

## 如果你只想先稳定使用

选择：

```text
2. Browser mode
```

浏览器模式不需要桌面壳，不会有桌面 WebView 闪白问题。

## 数据实时性

R3 只关闭前端热更新，不关闭 StockMonitor 后端刷新。行情快照、AI过滤器、市场日历、事件回测仍由本地 StockMonitor 后端提供。
