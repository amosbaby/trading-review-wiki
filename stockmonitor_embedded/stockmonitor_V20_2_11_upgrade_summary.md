# V20.2.11 升级摘要

本次在 V20.2.10 自动快照 + 事件回测基础上，新增 **页面手动记录编辑器**。

## 解决的问题

之前个人自选、持仓、交易计划只能通过编辑本地 JSON 文件维护；现在可以直接在系统页面中维护。

## 新增菜单

顶部核心菜单新增：

```text
手动记录
```

## 可编辑内容

- 自选股：代码、名称、分组、计划、备注
- 个人持仓：代码、名称、数量、成本、备注
- 交易计划：方向、触发条件、失效条件、备注
- 今日交易记录：时间、代码、名称、买卖方向、数量、成交价、理由、结果/复盘、标签

## 新增接口

```text
GET  /api/personal-editor-suite
POST /api/personal-editor/save
POST /api/personal-editor/delete
```

## 数据路径

```text
configs/legacy_selected/watchlist.json
configs/legacy_selected/positions.json
configs/legacy_selected/trade_plans.json
data/personal_trades/YYYY-MM-DD.json
```

## 启动入口

```bat
START_V20_2_11_RECOMMENDED_ASCII.bat
```

URL：

```text
http://127.0.0.1:8186/?v=202110
```

## 安全说明

仍然是本地研究系统：不连接券商、不读取账户、不自动下单。
