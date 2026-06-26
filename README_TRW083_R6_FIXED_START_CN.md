# R6 稳定启动修复版说明

本版修复 R5 菜单中选项 1 调用不存在脚本的问题。R5 中 `START_HERE_ASCII.bat` 会调用 `START_STABLE_DESKTOP_NO_FLASH_R5_ASCII.bat`，但包内实际只有 R4 脚本，导致输入 1 回车后“闪一下没反应”。

## 推荐启动

解压到短路径，例如：

```bat
D:\TRW083_R6\
```

双击：

```bat
START_FOR_LIVE_TRADING_ASCII.bat
```

或者双击：

```bat
START_HERE_ASCII.bat
```

然后选择：

```text
1. Stable desktop mode R6
```

## 运行时窗口

正常会出现三个黑色窗口，请不要关闭：

- StockMonitor Backend 8186
- TRW Static Preview 1420
- R6 Stable Desktop 主窗口

桌面程序会读取 `http://127.0.0.1:1420` 的稳定静态服务，不使用 Vite HMR，所以不应该再因为热更新闪白。

## 盯盘后端健康检查

```bat
curl http://127.0.0.1:8186/api/health
```

## Wiki 静态服务检查

```bat
curl http://127.0.0.1:1420/
```
