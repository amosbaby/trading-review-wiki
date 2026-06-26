# R5 稳定实盘版：深度互通 Failed to fetch 修复说明

## 修复内容

本版修复 Trading Review Wiki 桌面/静态预览页面调用 StockMonitor 后端桥接接口时出现：

```text
保存绑定失败
错误：TypeError: Failed to fetch
```

根因：浏览器从 `127.0.0.1:1420` 调用 `127.0.0.1:8186` 的 POST JSON 接口时，会先发送 `OPTIONS` 预检请求。此前 StockMonitor 后端没有实现 `OPTIONS`，导致浏览器拦截，但命令行 `curl` GET 仍然正常。

## 已处理

- StockMonitor 后端增加 `do_OPTIONS`，返回 204
- 所有响应增加 CORS 头
- 允许 `GET, POST, OPTIONS`
- 允许 `Content-Type, Authorization, X-Requested-With`
- 保留 R4 稳定桌面启动方式：静态预览 + Tauri 壳，不启用 Vite HMR

## 推荐启动

解压到短路径，例如：

```text
D:\TRW083_R5\
```

双击：

```text
START_HERE_ASCII.bat
```

选择：

```text
1. Stable desktop mode R5
```

## 绑定失败验证方法

启动后打开深度互通中心，依次点击：

```text
状态 → 绑定当前Wiki → 共享AI Token
```

如果仍失败，检查：

```bat
curl -i -X OPTIONS http://127.0.0.1:8186/api/trw-bridge/config -H "Origin: http://127.0.0.1:1420" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type"
```

应返回 `HTTP/1.0 204 No Content` 并包含 `Access-Control-Allow-Origin: *`。
