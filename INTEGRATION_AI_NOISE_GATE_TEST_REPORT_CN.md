# V20.2.17 AI噪音过滤版测试报告

## 测试环境

- Python 编译测试：通过
- StockMonitor 后端启动：通过
- 健康接口 `/api/health`：通过
- UI健康接口 `/api/ui-health`：通过
- AI噪音过滤接口 `/api/private-wiki/noise-gate-suite?ai=0&crawl=0`：通过

## 已验证功能

1. 版本升级到 `V20.2.17`。
2. 顶部菜单新增 `AI过滤器`。
3. `build_state` 自动生成 `knowledge_noise_gate`。
4. 新增接口 `/api/private-wiki/noise-gate-suite`。
5. 支持 `ai=1` 外部AI二次过滤。
6. 支持 `crawl=1` 公开市场搜索/公告/资金/龙虎榜证据刷新。
7. 明日观察池优先读取过滤后的 `S/A/B` 结果。
8. 噪音/归档结果默认从盘中重点观察中隐藏。

## 注意

容器环境无法完整运行 Tauri 桌面端打包，也不会真实验证你的本机AI Token。你本机配置AI Token后，可在“AI过滤器”页面点击“AI+市场搜索重新过滤”进行实测。
