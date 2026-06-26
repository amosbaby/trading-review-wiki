# 整合测试报告

版本：Trading Review Wiki 0.8.0 + StockMonitor V20.2.16

## 已完成检查

- 已将 `stockmonitor_embedded/` 放入 Trading Review Wiki 项目根目录。
- 已新增 Tauri 后端命令：
  - `stockmonitor_status`
  - `start_stockmonitor`
  - `stop_stockmonitor`
- 已新增前端页面：`盯盘系统`。
- 已在左侧导航增加 `盯盘系统` 入口。
- 已允许 WebView iframe 载入本机 `http://127.0.0.1:8186/`。
- 已将 `stockmonitor_embedded/**` 加入 Tauri bundle resources。
- 已验证内置 StockMonitor 可从整合目录启动。

## StockMonitor 启动验证

本地命令：

```text
cd stockmonitor_embedded
SM_NO_BROWSER=1 SM_ROOT=<当前目录> SM_PORT=8186 python3 -B -u -m stockmonitor.v20.app_server
```

健康接口返回：

```json
{
  "ok": true,
  "version": "V20.2.16",
  "build_version": "V20_2_16_FOCUS_RISK_HUB_CN",
  "no_level2": true,
  "no_broker": true
}
```

## 未完成项说明

当前容器没有 Rust/Cargo 环境，所以没有执行完整 Tauri 编译。前端依赖也未联网安装，因此没有执行完整 `npm run build`。源码层面已完成整合，StockMonitor Python 服务已实测可启动。

## 运行前要求

- Python 3：用于启动内置 StockMonitor。
- Trading Review Wiki 原本所需的 Node.js / Rust / Tauri 环境。

如果系统找不到 Python，可设置：

```text
TRW_STOCKMONITOR_PYTHON=C:\Path\To\python.exe
```
