# Trading Review Wiki 0.8.1 + StockMonitor 深度互通版

本版在上一版“同壳打开 StockMonitor”的基础上，新增 **深度互通中心**。

进入 Trading Review Wiki 左侧 **盯盘系统** 后，页面顶部会出现：

```text
深度互通中心
```

它提供 5 个常用动作：

```text
绑定当前Wiki
共享AI Token
Wiki资料入观察池
报告回写Wiki
一键互通
```

## 已实现的互通能力

### 1. AI Token / 模型配置共享

你在 Trading Review Wiki 的设置里配置 AI 后，点击 **共享AI Token** 或 **一键互通**，系统会把配置同步到：

```text
stockmonitor_embedded/configs/local/ai_provider.local.json
stockmonitor_embedded/configs/secrets/ai_provider.local.json
```

安全边界：

- API Key 只写入本机 `configs/secrets/`。
- 前端与状态接口只显示掩码。
- 不上传云端，不连接券商，不自动下单。

兼容说明：

- Wiki 的 OpenAI 可映射到 StockMonitor 的 OpenAI Responses。
- Wiki 的 Custom / MiniMax / Ollama 可映射到 OpenAI 兼容 Chat。
- Anthropic / Google 在当前 StockMonitor 外部AI调用中暂不直接映射，仍可在 Trading Review Wiki 内使用。

### 2. Trading Review Wiki 资料进入 StockMonitor AI观察池

点击 **Wiki资料入观察池** 后，系统会扫描当前 Wiki 项目中的：

```text
raw/
wiki/
collab/
```

把最近的 Markdown / TXT 资料导入 StockMonitor 私有知识库，并进入：

```text
StockMonitor -> AI观察池
StockMonitor -> 观点验证
StockMonitor -> 明日观察
```

这适合你每天把大家的复盘、资料、小作文、公告线索放到 Wiki 后，再让 StockMonitor 自动提炼：

```text
标的
题材
观察原因
验证条件
证伪条件
跟进动作
```

### 3. StockMonitor 报告回写 Trading Review Wiki

点击 **报告回写Wiki** 后，系统会把 StockMonitor 生成的报告复制回当前 Wiki 项目：

```text
raw/StockMonitor报告/
wiki/复盘/StockMonitor报告索引.md
```

回写范围包括：

```text
reports/daily_visual/
reports/event_backtest/
reports/ai_review/
reports/daily/
```

这样你以后在 Trading Review Wiki 的知识库、检索、图谱里，也能找到每天的盯盘报告、事件回测、视觉日报。

### 4. 一键互通

点击 **一键互通** 会依次执行：

```text
保存当前Wiki项目路径
同步AI配置
导入Wiki资料到StockMonitor观察池
回写StockMonitor报告到Wiki
刷新Wiki文件树
```

## 主要新增文件

```text
src/lib/stockmonitor-bridge.ts
src/components/stockmonitor/stockmonitor-bridge-panel.tsx
stockmonitor_embedded/stockmonitor/v20/trw_bridge.py
README_STOCKMONITOR_DEEP_INTEROP_CN.md
INTEGRATION_DEEP_TEST_REPORT_CN.md
```

## 推荐使用流程

### 每天晚上

1. 把别人的复盘、资料、公告线索放进 Trading Review Wiki。
2. 进入左侧 **盯盘系统**。
3. 点 **一键互通**。
4. 在 StockMonitor 的 **明日观察 / AI观察池 / 事件回测** 里看第二天观察标的。

### 每天收盘

1. StockMonitor 生成事件回测、AI复盘、视觉报告。
2. 点 **报告回写Wiki**。
3. Trading Review Wiki 自动沉淀到 `raw/StockMonitor报告/` 和 `wiki/复盘/StockMonitor报告索引.md`。

## 注意事项

- 互通桥只做本地文件和本地服务互通。
- 不会读取券商账户，不会自动下单。
- 第一次使用前建议先打开 Trading Review Wiki 设置，填好 AI Token 和模型。
- 如果 StockMonitor 没启动，进入“盯盘系统”时会自动尝试用 Python 3 启动。
