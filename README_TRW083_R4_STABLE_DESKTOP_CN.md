# R4 稳定桌面版启动说明

本版专门修复两个问题：

1. 桌面版窗口显示“localhost 拒绝连接”。
2. 桌面版因为 Vite HMR / 文件监听导致反复闪白。

## 推荐启动方式

解压到短路径，例如：

```text
D:\TRW083_R4\
```

双击：

```text
START_HERE_ASCII.bat
```

选择：

```text
1. Stable desktop mode R4
```

R4 的稳定桌面模式会按顺序执行：

```text
启动 StockMonitor 后端 8186
构建 Trading Review Wiki 前端 dist
启动静态预览服务器 127.0.0.1:1420（无 HMR）
启动 Tauri 桌面壳
```

因此桌面壳不再加载一个不存在的 localhost，也不再使用 Vite HMR 热更新。

## 使用时不要关闭的窗口

使用过程中保留这些黑色命令窗口：

```text
StockMonitor Backend 8186
TRW Static Preview 1420
R4 Stable Desktop 主窗口
```

浏览器窗口可以关闭。桌面版是主入口。

## 检查地址

StockMonitor 后端健康检查：

```text
http://127.0.0.1:8186/api/health
```

Wiki 静态预览服务：

```text
http://127.0.0.1:1420/
```

如果桌面版打开后看到 Edge 的“拒绝连接”，说明 1420 静态预览没有启动成功，请查看 `TRW Static Preview 1420` 命令窗口。

## 与 R3 的区别

R3 直接 `cargo run`，Tauri 在 dev profile 下仍然会加载 devUrl。如果没有 Vite 服务，就会显示 localhost 拒绝连接。

R4 改为：先 `npm run build`，再启动 `vite preview --host 127.0.0.1 --port 1420`，然后让桌面壳加载这个稳定静态页面。没有 HMR，因此不应再几秒闪白。
