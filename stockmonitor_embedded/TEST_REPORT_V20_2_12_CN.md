# StockMonitor V20.2.12 测试报告

## 测试环境

- Python 模块编译：通过
- 本地服务启动：通过
- 测试端口：8198

## 已测接口

```text
/api/health
/api/workbench-lite
/api/private-wiki/observation-suite
```

## 测试结果

- `/api/health` 返回 V20.2.12。
- `/api/workbench-lite` 正常返回工作台状态。
- `/api/private-wiki/observation-suite` 正常返回 AI观察池结构。
- 前端 JavaScript 语法检查通过。
- 当前测试包内未携带真实全市场快照，所以观察池行情字段需要你本机刷新沪深A后才会完整联动。

## 本版限制

- AI观察池不会生成买卖指令。
- 资料中只有股票名称时，需要本机市场快照可用才能匹配到代码。
- 资料中包含 6 位股票代码时，即使当前快照缺失，也会保留为待确认标的。
