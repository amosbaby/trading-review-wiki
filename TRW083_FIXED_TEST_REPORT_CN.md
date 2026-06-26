# TRW083 固定版测试报告

生成时间：2026-06-23 13:57:31

## 本次修复

1. 修复 Tauri 编译反复失败的问题：`glob pattern stockmonitor_embedded/** path not found or didn't match any files`。
2. 原因：`src-tauri/tauri.conf.json` 里把 `stockmonitor_embedded/**` 写入 bundle resources，但 Tauri 开发编译时在 `src-tauri` 目录下匹配不到资源。
3. 修复方式：开发版移除失败的 bundle resources glob；StockMonitor 继续通过根目录 `stockmonitor_embedded` 被 Tauri 后端自动发现和启动。
4. 保留原始资源配置备份：`src-tauri/tauri.conf.with_stockmonitor_resource.json`。
5. 修复启动脚本，新增 `START_HERE_ASCII.bat` 菜单，并提供浏览器模式和 Tauri 模式两种启动。
6. 内置 protoc 路径自动注入：`.protoc\bin`。
7. StockMonitor URL 统一更新为 `http://127.0.0.1:8186/?v=202180`。

## 已完成测试

- `src-tauri/tauri.conf.json` JSON 解析通过。
- `bundle.resources` 已变成空数组，不会再触发 `stockmonitor_embedded/**` glob 错误。
- `stockmonitor_embedded/stockmonitor/v20/app_server.py` 存在。
- StockMonitor Python 后端可启动。
- `/api/health` 返回正常，版本为 `V20.2.18`。
- Windows bat 启动脚本已重写为 ASCII/CRLF，避免路径解析杂音。

## 使用建议

优先双击：

```text
START_HERE_ASCII.bat
```

推荐先选：

```text
1. Start browser mode - recommended, no Tauri desktop compile
```

如果继续用 Tauri 桌面开发模式，选：

```text
2. Start Tauri desktop dev mode - requires Rust/Cargo/protoc
```

## 说明

我在当前容器环境无法完成 Windows Tauri 桌面窗口的最终编译运行，因为容器没有 Windows GUI/Rust/Tauri 桌面运行环境；但导致你本机失败的 `stockmonitor_embedded/**` 资源 glob 已从开发配置中移除，相关路径和 StockMonitor 后端已验证。你本机已安装 npm、Rust、protoc 后，再运行 Tauri dev 应该不会再卡在同一个错误。
