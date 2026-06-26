# StockMonitor V20.2.11 手动记录编辑版

## 新增能力

V20.2.11 新增顶部菜单：**手动记录**。

你可以直接在网页里新增、编辑、删除：

- 自选股
- 个人持仓
- 交易计划
- 今日交易记录

不需要再进入文件夹手动改 JSON。

## 使用方式

1. 双击启动：

```bat
START_V20_2_11_RECOMMENDED_ASCII.bat
```

2. 打开：

```text
http://127.0.0.1:8186/?v=202110
```

3. 顶部点击：

```text
手动记录
```

4. 在页面表单里填写并保存。

## 保存位置

页面保存后仍然落地到本机文件，方便备份和复盘：

```text
configs/legacy_selected/watchlist.json
configs/legacy_selected/positions.json
configs/legacy_selected/trade_plans.json
data/personal_trades/YYYY-MM-DD.json
```

## 与系统联动

保存后自动进入：

- 自选持仓联动行情
- 盘前风险联动
- 闭环中心
- AI 复盘上下文
- 后续交易行为复盘样本

今日交易记录会按日期保存，适合盘后复盘“是否计划内、是否执行纪律、是否追高、是否右侧确认”。

## 安全边界

这个功能只保存本地手动记录：

- 不连接券商
- 不读取账户
- 不自动下单
- 不替代真实成交回报

真实持仓和成交请仍以券商软件为准。
