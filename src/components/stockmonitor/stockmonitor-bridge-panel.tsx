import { useEffect, useState } from "react"
import { DatabaseZap, FileInput, FileOutput, KeyRound, RefreshCcw, Link2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useWikiStore } from "@/stores/wiki-store"
import { listDirectory } from "@/commands/fs"
import {
  exportStockMonitorReportsToWiki,
  importWikiToStockMonitor,
  saveStockMonitorBridgeConfig,
  stockMonitorBridgeStatus,
  syncStockMonitorAiConfig,
  syncStockMonitorAll,
  syncStockMonitorLight,
  type BridgeStatus,
  type BridgeSyncResult,
} from "@/lib/stockmonitor-bridge"

function prettyResult(result: BridgeSyncResult | BridgeStatus | null): string {
  if (!result) return ""
  const parts: string[] = []
  if ((result as BridgeSyncResult).message_cn || (result as BridgeStatus).message_cn) {
    parts.push(String((result as BridgeSyncResult).message_cn || (result as BridgeStatus).message_cn))
  }
  const sync = result as BridgeSyncResult
  if (sync.knowledge) {
    parts.push(`知识导入：新增 ${sync.knowledge.imported_count ?? 0}，跳过 ${sync.knowledge.skipped_count ?? 0}，错误 ${sync.knowledge.error_count ?? 0}`)
  }
  if (sync.reports) {
    parts.push(`报告回写：${sync.reports.copied_count ?? 0} 个文件`)
  }
  if ((result as BridgeStatus).ai_key_masked) {
    const s = result as BridgeStatus
    parts.push(`AI：${s.ai_configured ? "已配置" : "未配置"}｜来源 ${s.ai_key_source || "-"}｜${s.ai_key_masked || ""}`)
  }
  if ((result as BridgeStatus).imported_file_count !== undefined) {
    const s = result as BridgeStatus
    parts.push(`项目：${s.project_exists ? s.project_path : "未绑定"}`)
    parts.push(`已导入资料：${s.imported_file_count ?? 0}｜可回写报告：${s.stockmonitor_report_count ?? 0}`)
  }
  if ((result as BridgeSyncResult).error) parts.push(`错误：${(result as BridgeSyncResult).error}`)
  return parts.join("\n")
}

export function StockMonitorBridgePanel() {
  const project = useWikiStore((s) => s.project)
  const llmConfig = useWikiStore((s) => s.llmConfig)
  const setFileTree = useWikiStore((s) => s.setFileTree)
  const [status, setStatus] = useState<BridgeStatus | null>(null)
  const [result, setResult] = useState<BridgeSyncResult | BridgeStatus | null>(null)
  const [busy, setBusy] = useState<string | null>(null)

  async function refreshStatus(): Promise<BridgeStatus> {
    try {
      const s = await stockMonitorBridgeStatus()
      setStatus(s)
      setResult(s)
      return s
    } catch (err) {
      const failed: BridgeStatus = { ok: false, version: "", message_cn: "互通状态读取失败", recent_logs: [{ error: String(err) }] }
      setResult(failed)
      return failed
    }
  }

  async function run(label: string, fn: () => Promise<BridgeSyncResult | BridgeStatus>, refreshTree = false) {
    if (!project) return
    setBusy(label)
    try {
      const out = await fn()
      setResult(out)
      await refreshStatus().catch(() => undefined)
      if (refreshTree) {
        const tree = await listDirectory(project.path)
        setFileTree(tree)
      }
    } catch (err) {
      setResult({ ok: false, error: String(err), message_cn: `${label}失败` })
    } finally {
      setBusy(null)
    }
  }

  useEffect(() => {
    refreshStatus().catch(() => undefined)
  }, [])

  if (!project) return null

  return (
    <div className="border-b bg-blue-500/5 px-4 py-3">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
        <span className="inline-flex items-center gap-1 font-semibold text-blue-700 dark:text-blue-200">
          <Link2 className="h-4 w-4" /> 知识中台 / 盯盘桥
        </span>
        <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">
          Wiki 项目：{project.name}
        </span>
        <span className={`rounded-full px-2 py-0.5 text-xs ${status?.ai_configured ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300" : "bg-amber-500/15 text-amber-700 dark:text-amber-300"}`}>
          AI {status?.ai_configured ? "已共享" : "未共享"}
        </span>
        <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">
          已导入资料 {status?.imported_file_count ?? 0}
        </span>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" disabled={!!busy} onClick={() => run("保存绑定", () => saveStockMonitorBridgeConfig(project))}>
          <Link2 className="mr-1 h-4 w-4" /> 绑定当前Wiki
        </Button>
        <Button variant="outline" size="sm" disabled={!!busy} onClick={() => run("共享AI配置", () => syncStockMonitorAiConfig(llmConfig))}>
          <KeyRound className="mr-1 h-4 w-4" /> 共享AI Token
        </Button>
        <Button variant="outline" size="sm" disabled={!!busy} onClick={() => run("导入Wiki资料", () => importWikiToStockMonitor(project, 120))}>
          <FileInput className="mr-1 h-4 w-4" /> Wiki资料入观察池
        </Button>
        <Button variant="outline" size="sm" disabled={!!busy} onClick={() => run("报告回写", () => exportStockMonitorReportsToWiki(project, 80), true)}>
          <FileOutput className="mr-1 h-4 w-4" /> 报告回写Wiki
        </Button>
        <Button variant="outline" size="sm" disabled={!!busy} onClick={() => run("盘中轻互通", () => syncStockMonitorLight(project, llmConfig), false)}>
          <DatabaseZap className="mr-1 h-4 w-4" /> 盘中轻互通
        </Button>
        <Button size="sm" disabled={!!busy} onClick={() => run("盘后完整互通", () => syncStockMonitorAll(project, llmConfig), true)}>
          <DatabaseZap className="mr-1 h-4 w-4" /> 盘后完整互通
        </Button>
        <Button variant="ghost" size="sm" disabled={!!busy} onClick={() => run("刷新状态", refreshStatus)}>
          <RefreshCcw className="mr-1 h-4 w-4" /> 状态
        </Button>
      </div>
      <pre className="mt-2 max-h-24 overflow-auto whitespace-pre-wrap rounded-md bg-background/70 p-2 text-xs text-muted-foreground">
        {busy ? `${busy}中...` : prettyResult(result) || "建议：盘中只点“盘中轻互通”同步Token/绑定；盘后再点“Wiki资料入观察池”或“盘后完整互通”。Wiki是长期知识库，StockMonitor只做盯盘和观察池验证。"}
      </pre>
    </div>
  )
}
