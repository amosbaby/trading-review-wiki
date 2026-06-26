# Trading Review Wiki 0.8.3 + StockMonitor V20.2.18 修复版启动说明

## 推荐启动

双击：

```text
START_HERE_ASCII.bat
```

优先选：

```text
1. Start browser mode - recommended, no Tauri desktop compile
```

这个模式会启动：

- StockMonitor：`http://127.0.0.1:8186/?v=202180`
- Trading Review Wiki 浏览器开发服务：通常是 `http://localhost:1420/`

## Tauri 桌面开发模式

如果你要继续跑桌面窗口，选：

```text
2. Start Tauri desktop dev mode - requires Rust/Cargo/protoc
```

这版已经移除了导致你报错的：

```text
stockmonitor_embedded/**
```

开发模式不会再因为这个 bundle resources glob 卡住。

## 单独启动盯盘系统

双击：

```text
START_STOCKMONITOR_ONLY_ASCII.bat
```

打开：

```text
http://127.0.0.1:8186/?v=202180
```


## R2 桌面闪白/先开网页修复

本版新增修复：

1. `vite.config.ts` 已忽略 `stockmonitor_embedded/`、`data/`、`reports/`、`raw/`、`wiki/` 等频繁变化目录，避免 StockMonitor 写快照/日志时触发 Vite HMR，导致 Tauri 桌面窗口几秒闪白一次。
2. `START_TAURI_DEV_FIXED_ASCII.bat` 会设置 `SM_NO_BROWSER=1`，桌面模式下不再自动弹出 StockMonitor 浏览器页；只保留 Tauri 桌面窗口。
3. `START_STOCKMONITOR_ONLY_ASCII.bat` 现在尊重外部传入的 `SM_NO_BROWSER`。浏览器模式仍会打开网页，桌面模式不强制打开网页。

如果只是日常使用，仍推荐选择 `1. Browser mode`；如果测试桌面窗口，选择 `2. Tauri desktop dev mode`。第一次 Tauri 编译慢是正常的，后续会快很多。
