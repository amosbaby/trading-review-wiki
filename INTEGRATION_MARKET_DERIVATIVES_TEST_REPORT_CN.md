# V0.8.3 / V20.2.18 市场日历衍生品风控测试报告

## 测试环境

- 容器环境：Linux
- StockMonitor：V20.2.18
- Trading Review Wiki：0.8.3 绿色源码包结构

## 已测试

1. Python 模块编译
   - `python -m compileall -q stockmonitor` 通过

2. 后端状态构建
   - `build_state()` 正常返回
   - `market_derivatives.summary` 正常生成

3. HTTP 接口
   - `/api/health` 正常
   - `/api/market-derivatives-suite` 正常
   - `/` 首页 HTML 包含 `market_derivatives` 渲染入口

4. 前端脚本静态检查
   - 从 HTML 提取 `<script>` 后执行 `node --check` 通过

## 新增接口

```text
/api/market-derivatives-suite
```

## 新增页面

```text
市场日历
```

## 说明

容器环境无法完成 Windows Tauri 桌面端最终编译测试。本包仍为绿色源码运行包，不是一键安装包。
