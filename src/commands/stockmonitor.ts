import { invoke } from "@tauri-apps/api/core"

export interface StockMonitorStatus {
  running: boolean
  url: string
  port: number
  root: string
  message_cn: string
}

export async function stockMonitorStatus(): Promise<StockMonitorStatus> {
  return invoke<StockMonitorStatus>("stockmonitor_status")
}

export async function startStockMonitor(): Promise<StockMonitorStatus> {
  return invoke<StockMonitorStatus>("start_stockmonitor")
}

export async function stopStockMonitor(): Promise<StockMonitorStatus> {
  return invoke<StockMonitorStatus>("stop_stockmonitor")
}
