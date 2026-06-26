# TRW083 R9 全球宏观七日雷达 + 花旗观点权重版

## 核心升级

R9 在 R8 早盘验证器基础上新增：

1. **全球宏观七日雷达**
   - 关注 FOMC、美联储利率决议、点阵图、鲍威尔发布会。
   - 关注 CPI、PCE、非农、失业率、美债收益率、美元指数、人民币。
   - 关注美股核心科技财报/指引对 A 股 AI 算力、CPO、半导体、机器人、消费电子的映射。

2. **花旗/Citi 观点高权重输入**
   - 支持导入 `data_sources/citi_views.json` 或 `broker_views.auto.json`。
   - 花旗/Citi 观点会在系统中作为高权重线索进入早盘验证和 AI 过滤。
   - 仍必须经过 A 股市场反馈、主桶、竞价和 9:35 承接验证，不会直接生成买卖指令。

3. **早盘验证器接入宏观门禁**
   - 9:27 竞价验证会读取全球宏观等级和花旗观点命中题材。
   - 宏观红灯时追高和打板降权。
   - 宏观黄灯时提高承接要求。
   - 花旗观点命中题材时只提升观察权重，不直接晋级买点。

4. **常用页新增“全球宏观”**
   - 职业驾驶舱、常用风控、早盘验证、市场日历均可看到全球宏观/花旗摘要。

## 推荐使用流程

盘后：

```text
AI过滤器 -> 明日观察 -> 生成计划
```

早上 8:30-9:10：

```text
早盘验证 -> 保存早盘资料
全球宏观 -> 查看FOMC/CPI/PCE/非农/美股科技/花旗观点
```

9:27：

```text
早盘验证 -> 9:27 AI竞价验证
```

9:35：

```text
早盘验证 -> 9:35 AI开盘确认
```

盘中：

```text
职业驾驶舱 -> 常用风控 -> 现买盯盘 -> 专业图表
```

盘后：

```text
盘后完整互通 -> 报告回写Wiki
```

## 数据导入口径

R9 不会冒充真实全球财经日历。你可以把可靠资料导入以下文件：

```text
stockmonitor_embedded/data_sources/global_macro_calendar.json
stockmonitor_embedded/data_sources/citi_views.json
stockmonitor_embedded/data_sources/broker_views.auto.json
stockmonitor_embedded/data_sources/us_market_snapshot.json
```

示例模板：

```text
stockmonitor_embedded/data_sources/global_macro_calendar.example.json
stockmonitor_embedded/data_sources/citi_views.example.json
stockmonitor_embedded/data_sources/us_market_snapshot.example.json
```

## 启动方式

解压后直接运行：

```text
START_FOR_LIVE_TRADING_ASCII.bat
```

或：

```text
START_HERE_ASCII.bat
```

然后选择：

```text
1. Stable desktop mode R9
```

## 安全边界

- 不连接券商。
- 不自动下单。
- 不读取账户资金。
- FOMC、点阵图、CPI/PCE、非农、美股财报和花旗观点只作为市场环境、风控门禁和观察权重。
- 真正盘中执行仍以 A 股市场反馈、主桶、竞价、承接和个人交易计划为准。
