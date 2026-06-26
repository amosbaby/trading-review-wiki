import type { LlmConfig } from "@/stores/wiki-store"
import type { WikiProject } from "@/types/wiki"
import { startStockMonitor, stockMonitorStatus } from "@/commands/stockmonitor"

const DEFAULT_BASE = "http://127.0.0.1:8186"

function isAbortLike(err: unknown): boolean {
  const s = String(err || "")
  return s.includes("AbortError") || s.includes("signal is aborted") || s.includes("request_aborted")
}

async function wait(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

async function ensureBaseUrl(): Promise<string> {
  try {
    let status = await stockMonitorStatus()
    if (!status.running) {
      status = await startStockMonitor()
      await new Promise((resolve) => setTimeout(resolve, 1200))
    }
    const u = new URL(status.url || `${DEFAULT_BASE}/`)
    return `${u.protocol}//${u.host}`
  } catch {
    return DEFAULT_BASE
  }
}

async function postJson<T>(path: string, payload: unknown, timeoutMs = 60000, retries = 1): Promise<T> {
  const base = await ensureBaseUrl()
  let lastErr: unknown = null
  for (let attempt = 0; attempt <= retries; attempt++) {
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), timeoutMs)
    try {
      const res = await fetch(`${base}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: controller.signal,
      })
      const text = await res.text()
      let data: unknown = {}
      try { data = text ? JSON.parse(text) : {} } catch { data = { ok: false, error: text } }
      if (!res.ok) throw new Error((data as any)?.error || `HTTP ${res.status}`)
      return data as T
    } catch (err) {
      lastErr = err
      if (attempt < retries && isAbortLike(err)) {
        await wait(500)
        continue
      }
      break
    } finally {
      window.clearTimeout(timer)
    }
  }
  throw lastErr instanceof Error ? lastErr : new Error(String(lastErr))
}

async function getJson<T>(path: string, timeoutMs = 15000, retries = 1): Promise<T> {
  const base = await ensureBaseUrl()
  let lastErr: unknown = null
  for (let attempt = 0; attempt <= retries; attempt++) {
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), timeoutMs)
    try {
      const res = await fetch(`${base}${path}`, { signal: controller.signal })
      const text = await res.text()
      let data: unknown = {}
      try { data = text ? JSON.parse(text) : {} } catch { data = { ok: false, error: text } }
      if (!res.ok) throw new Error((data as any)?.error || `HTTP ${res.status}`)
      return data as T
    } catch (err) {
      lastErr = err
      if (attempt < retries && isAbortLike(err)) {
        await wait(400)
        continue
      }
      break
    } finally {
      window.clearTimeout(timer)
    }
  }
  throw lastErr instanceof Error ? lastErr : new Error(String(lastErr))
}

export interface BridgeStatus {
  ok: boolean
  version: string
  config?: Record<string, unknown>
  project_exists?: boolean
  project_path?: string
  imported_file_count?: number
  stockmonitor_report_count?: number
  ai_configured?: boolean
  ai_key_source?: string
  ai_key_masked?: string
  message_cn?: string
  safety_cn?: string
  recent_logs?: Array<Record<string, unknown>>
}

export interface BridgeSyncResult {
  ok: boolean
  version?: string
  message_cn?: string
  error?: string
  ai?: unknown
  knowledge?: { imported_count?: number; skipped_count?: number; error_count?: number; message_cn?: string }
  reports?: { copied_count?: number; message_cn?: string }
  config?: Record<string, unknown>
}

export async function stockMonitorBridgeStatus(): Promise<BridgeStatus> {
  return getJson<BridgeStatus>("/api/trw-bridge/status")
}

export async function syncStockMonitorAiConfig(llmConfig: LlmConfig): Promise<BridgeSyncResult> {
  return postJson<BridgeSyncResult>("/api/trw-bridge/sync-ai", llmConfig, 30000)
}

export async function saveStockMonitorBridgeConfig(project: WikiProject): Promise<BridgeSyncResult> {
  return postJson<BridgeSyncResult>("/api/trw-bridge/config", { project_path: project.path, enabled: true }, 30000)
}

export async function importWikiToStockMonitor(project: WikiProject, limit = 120): Promise<BridgeSyncResult> {
  return postJson<BridgeSyncResult>("/api/trw-bridge/import-wiki", { project_path: project.path, limit }, 120000)
}

export async function exportStockMonitorReportsToWiki(project: WikiProject, limit = 80): Promise<BridgeSyncResult> {
  return postJson<BridgeSyncResult>("/api/trw-bridge/export-reports", { project_path: project.path, limit }, 90000)
}

export async function syncStockMonitorLight(project: WikiProject, llmConfig: LlmConfig): Promise<BridgeSyncResult> {
  return postJson<BridgeSyncResult>("/api/trw-bridge/sync-all", {
    project_path: project.path,
    llm_config: llmConfig,
    sync_knowledge: false,
    export_reports: false,
    limit: 1,
    enabled: true,
  }, 30000, 1)
}

export async function syncStockMonitorAll(project: WikiProject, llmConfig: LlmConfig): Promise<BridgeSyncResult> {
  return postJson<BridgeSyncResult>("/api/trw-bridge/sync-all", {
    project_path: project.path,
    llm_config: llmConfig,
    sync_knowledge: true,
    export_reports: true,
    limit: 120,
    enabled: true,
  }, 150000)
}
