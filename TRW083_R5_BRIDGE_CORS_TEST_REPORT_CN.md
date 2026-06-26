# R5 测试报告

## 目标问题

修复深度互通中心点击“绑定当前Wiki”时报：

```text
TypeError: Failed to fetch
```

## 根因判断

用户本机 `curl` 验证显示：

- `/api/health` 正常
- `/api/trw-bridge/status` 正常
- `127.0.0.1` 与 `localhost` 均可访问

因此后端服务和桥接路由存在，问题集中在浏览器跨域 POST JSON 的 OPTIONS 预检请求。

## 修复点

文件：

```text
stockmonitor_embedded/stockmonitor/v20/app_server.py
```

新增：

- `_send_cors_headers()`
- `do_OPTIONS()`
- `Access-Control-Allow-Methods: GET, POST, OPTIONS`
- `Access-Control-Allow-Headers: Content-Type, Authorization, X-Requested-With`

## 本地静态检查

- Python 文件语法检查通过
- `do_OPTIONS` 存在
- CORS headers 存在
- R4 稳定桌面启动脚本保留

## 重要说明

当前执行环境不是 Windows 桌面环境，无法实际打开 Tauri 窗口进行肉眼点击测试。
但该问题的后端 API 与浏览器预检链路已经按标准 CORS 机制修复。
