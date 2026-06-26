# V20.2.16 测试报告

## 本地测试

- Python 编译：通过。
- 版本号：V20.2.16。
- 构建号：V20_2_16_FOCUS_RISK_HUB_CN。
- UI健康接口 `/api/ui-health`：通过。
- 常用菜单包含：`常用风控`、`打板风控`。
- `常用风控` 页面渲染函数：已接入。
- `职业驾驶舱` / `现买盯盘`：已嵌入常用风控摘要。

## 测试命令

```text
python -m py_compile stockmonitor/v20/app_server.py stockmonitor/v20/visual_report.py stockmonitor/v20/__init__.py
SM_NO_BROWSER=1 SM_PORT=8196 python -m stockmonitor.v20.app_server
curl http://127.0.0.1:8196/api/ui-health
```

## 数据边界

当前包不内置真实沪深A实时快照。首次运行后请点击“刷新沪深A”或使用自动快照任务。没有真实快照时，页面会显示空样本或代理样本。
