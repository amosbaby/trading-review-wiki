import type { ReviewItem } from "@/stores/review-store"

/**
 * 解析 LLM 生成结果中的「文件块」与「review 块」。
 *
 * 支持两种格式（JSON 优先，分隔符回退）：
 *  1. 结构化 JSON：{ "files": [{ "path", "content" }], "reviews": [{ "type","title",... }] }
 *     —— 字符串转义后，连字符 / 分隔符 / 嵌套代码块都不会被误解析。
 *  2. 传统分隔符：---FILE: path--- ... ---END FILE--- / ---REVIEW: type | title--- ...
 *
 * prompt 当前仍以分隔符为主（多文件长 markdown 内容下分隔符比 JSON 转义更稳）；
 * 此处双格式让系统「能消费」结构化 JSON——将来把 prompt 切到 JSON 时无需改解析。
 */

export const FILE_BLOCK_REGEX = /---FILE:\s*([^\n]+?)\s*---\n([\s\S]*?)---END FILE---/g
export const REVIEW_BLOCK_REGEX =
  /---REVIEW:\s*(\w[\w-]*)\s*\|\s*(.+?)\s*---\n([\s\S]*?)---END REVIEW---/g

export interface ParsedFile {
  path: string
  content: string
}

export type RawReview = Omit<ReviewItem, "id" | "resolved" | "createdAt">

/**
 * 从文本里抠出第一个完整的 JSON 对象：按括号配对（跳过字符串内的括号），
 * 容忍 ```json 围栏与前后说明文字。失败或非对象返回 null。
 */
function extractJsonObject(text: string): unknown {
  const start = text.indexOf("{")
  if (start === -1) return null
  let depth = 0
  let inStr = false
  let escaped = false
  for (let i = start; i < text.length; i++) {
    const ch = text[i]
    if (inStr) {
      if (escaped) escaped = false
      else if (ch === "\\") escaped = true
      else if (ch === '"') inStr = false
      continue
    }
    if (ch === '"') inStr = true
    else if (ch === "{") depth++
    else if (ch === "}") {
      depth--
      if (depth === 0) {
        try {
          return JSON.parse(text.slice(start, i + 1))
        } catch {
          return null
        }
      }
    }
  }
  return null
}

/**
 * 解析文件块。
 * @returns files：{path, content} 列表；suspectedDropped：分隔符格式下「---FILE: 标记数 − 成功解析数」，
 *          >0 表示有块格式错误被丢弃（用于 fail-loud 告警）。JSON 格式恒为 0。
 */
export function parseFileBlocks(text: string): { files: ParsedFile[]; suspectedDropped: number } {
  const json = extractJsonObject(text)
  if (json && typeof json === "object" && Array.isArray((json as { files?: unknown }).files)) {
    const files: ParsedFile[] = []
    for (const f of (json as { files: unknown[] }).files) {
      if (
        f &&
        typeof (f as ParsedFile).path === "string" &&
        typeof (f as ParsedFile).content === "string" &&
        (f as ParsedFile).path.trim()
      ) {
        files.push({ path: (f as ParsedFile).path.trim(), content: (f as ParsedFile).content })
      }
    }
    if (files.length > 0) return { files, suspectedDropped: 0 }
    // JSON 有 files 字段但全部无效 → 落到分隔符兜底
  }

  const files: ParsedFile[] = []
  const re = new RegExp(FILE_BLOCK_REGEX.source, "g")
  let m: RegExpExecArray | null
  while ((m = re.exec(text)) !== null) {
    const path = m[1].trim()
    if (!path) continue
    files.push({ path, content: m[2] })
  }
  const markerCount = (text.match(/---FILE:/g) ?? []).length
  return { files, suspectedDropped: Math.max(0, markerCount - files.length) }
}

function toReviewType(raw: unknown): ReviewItem["type"] {
  const t = String(raw ?? "").toLowerCase()
  return (["contradiction", "duplicate", "missing-page", "suggestion"].includes(t)
    ? t
    : "confirm") as ReviewItem["type"]
}

const DEFAULT_OPTIONS = [
  { label: "Approve", action: "Approve" },
  { label: "Skip", action: "Skip" },
]

/** 解析 review 块。JSON（reviews 数组）优先，回退到 ---REVIEW:--- 分隔符格式。 */
export function parseReviewBlocks(text: string, sourcePath: string): RawReview[] {
  const json = extractJsonObject(text)
  if (json && typeof json === "object" && Array.isArray((json as { reviews?: unknown }).reviews)) {
    const out: RawReview[] = []
    for (const r of (json as { reviews: unknown[] }).reviews) {
      const obj = r as Record<string, unknown>
      if (!obj || typeof obj.title !== "string") continue
      const options =
        Array.isArray(obj.options) && obj.options.length > 0
          ? obj.options.map((o) => ({ label: String(o), action: String(o) }))
          : DEFAULT_OPTIONS
      out.push({
        type: toReviewType(obj.type),
        title: obj.title.trim(),
        description: typeof obj.description === "string" ? obj.description.trim() : "",
        sourcePath,
        affectedPages: Array.isArray(obj.pages) ? obj.pages.map((p) => String(p)) : undefined,
        searchQueries: Array.isArray(obj.search)
          ? obj.search.map((q) => String(q)).filter((q) => q.length > 0)
          : undefined,
        options,
      })
    }
    return out
  }

  const items: RawReview[] = []
  const re = new RegExp(REVIEW_BLOCK_REGEX.source, "g")
  let match: RegExpExecArray | null
  while ((match = re.exec(text)) !== null) {
    const title = match[2].trim()
    const body = match[3].trim()

    const optionsMatch = body.match(/^OPTIONS:\s*(.+)$/m)
    const options = optionsMatch
      ? optionsMatch[1].split("|").map((o) => {
          const label = o.trim()
          return { label, action: label }
        })
      : DEFAULT_OPTIONS

    const pagesMatch = body.match(/^PAGES:\s*(.+)$/m)
    const affectedPages = pagesMatch ? pagesMatch[1].split(",").map((p) => p.trim()) : undefined

    const searchMatch = body.match(/^SEARCH:\s*(.+)$/m)
    const searchQueries = searchMatch
      ? searchMatch[1].split("|").map((q) => q.trim()).filter((q) => q.length > 0)
      : undefined

    const description = body
      .replace(/^OPTIONS:.*$/m, "")
      .replace(/^PAGES:.*$/m, "")
      .replace(/^SEARCH:.*$/m, "")
      .trim()

    items.push({
      type: toReviewType(match[1]),
      title,
      description,
      sourcePath,
      affectedPages,
      searchQueries,
      options,
    })
  }
  return items
}
