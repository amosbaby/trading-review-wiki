import { useEffect, useMemo, useState } from "react"
import { ExternalLink, RefreshCcw, Square, Play, ShieldCheck } from "lucide-react"
import { startStockMonitor, stockMonitorStatus, stopStockMonitor, type StockMonitorStatus } from "@/commands/stockmonitor"
import { Button } from "@/components/ui/button"
import { StockMonitorBridgePanel } from "./stockmonitor-bridge-panel"

export function StockMonitorView() {
  const [status, setStatus] = useState<StockMonitorStatus | null>(null)
  const [message, setMessage] = useState("正在接入盯盘系统...")
  const [frameKey, setFrameKey] = useState(0)
  const [loading, setLoading] = useState(false)
  const [frameNotice, setFrameNotice] = useState("内嵌页会自动重试；盘中若偶发请求取消，系统会保留上一份快照。")

  const url = useMemo(() => status?.url || "http://127.0.0.1:8186/?v=202180&embedded=trading-review-wiki", [status])

  async function refreshStatus() {
    try {
      const s = await stockMonitorStatus()
      setStatus(s)
      setMessage(s.message_cn)
      return s
    } catch (err) {
      setMessage(String(err))
      return null
    }
  }

  async function start() {
    setLoading(true)
    try {
      const s = await startStockMonitor()
      setStatus(s)
      setMessage(s.message_cn)
      setTimeout(refreshStatus, 2500)
    } catch (err) {
      setMessage(String(err))
    } finally {
      setLoading(false)
    }
  }

  async function stop() {
    setLoading(true)
    try {
      const s = await stopStockMonitor()
      setStatus(s)
      setMessage(s.message_cn)
    } catch (err) {
      setMessage(String(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      const s = await refreshStatus()
      if (!cancelled && !s?.running) {
        await start()
      }
    })()
    const timer = window.setInterval(refreshStatus, 60000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [])

  return (
    <div className="flex h-full min-h-0 flex-col bg-background">
      <div className="flex shrink-0 flex-wrap items-center gap-3 border-b bg-muted/30 px-4 py-3">
        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex items-center gap-2 text-base font-semibold">
            <ShieldCheck className="h-5 w-5 text-primary" />
            盯盘系统
            <span className={`rounded-full px-2 py-0.5 text-xs ${status?.running ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300" : "bg-amber-500/15 text-amber-600 dark:text-amber-300"}`}>
              {status?.running ? "已运行" : "未启动"}
            </span>
          </div>
          <div className="truncate text-xs text-muted-foreground">
            {message} {status?.root ? `｜目录：${status.root}` : ""}
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={start} disabled={loading}>
          <Play className="mr-1 h-4 w-4" /> 启动/接入
        </Button>
        <Button variant="outline" size="sm" onClick={() => { setFrameNotice("已手动重载内嵌页；若盘中求稳，可继续用桌面内嵌，不必反复互通。"); setFrameKey((n) => n + 1) }}>
          <RefreshCcw className="mr-1 h-4 w-4" /> 刷新嵌入页
        </Button>
        <Button variant="outline" size="sm" onClick={() => { setFrameNotice("已请求独立打开；若系统拦截弹窗，内嵌页仍会自动重载一次。"); window.open(url, "_blank"); setFrameKey((n) => n + 1) }}>
          <ExternalLink className="mr-1 h-4 w-4" /> 独立打开
        </Button>
        <Button variant="outline" size="sm" onClick={stop} disabled={loading}>
          <Square className="mr-1 h-4 w-4" /> 停止
        </Button>
      </div>

      <StockMonitorBridgePanel />

      <div className="border-b bg-emerald-500/5 px-4 py-2 text-xs text-muted-foreground">
        {frameNotice}
      </div>

      {!status?.running && (
        <div className="m-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-700 dark:text-amber-200">
          盯盘系统会自动用本机 Python 启动。若这里一直未运行，请确认电脑已安装 Python 3，或设置环境变量
          <code className="mx-1 rounded bg-background px-1 py-0.5">TRW_STOCKMONITOR_PYTHON</code>
          指向 python.exe。
        </div>
      )}

      <div className="min-h-0 flex-1 bg-[#07111f]">
        {status?.running ? (
          <iframe
            key={frameKey}
            title="StockMonitor Embedded"
            src={url}
            className="h-full w-full border-0"
            sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-downloads"
            onLoad={() => setFrameNotice("盯盘页已载入。盘中只看职业驾驶舱/常用风控/现买盯盘；资料互通建议盘后做。")}
          />
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
            等待盯盘系统启动...
          </div>
        )}
      </div>
    </div>
  )
}
