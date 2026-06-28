import type { FileNode } from "@/types/wiki"

/**
 * 共享的 wikilink 工具：链接提取、文件遍历、id 推断、归一化与解析。
 * 此前这些函数在 wiki-graph.ts / graph-relevance.ts / search.ts 各有一份逐字拷贝，
 * 一旦其中一份改动（尤其 resolveTarget），图谱边与相关性权重就会对不上。统一到此处。
 */

/** Wikilink 正则：[[target]] 或 [[target|alias]]，捕获 target。 */
export const WIKILINK_REGEX = /\[\[([^\]|]+?)(?:\|[^\]]+?)?\]\]/g

/** 递归收集所有 .md 文件节点。 */
export function flattenMdFiles(nodes: readonly FileNode[]): FileNode[] {
  const files: FileNode[] = []
  for (const node of nodes) {
    if (node.is_dir && node.children) {
      files.push(...flattenMdFiles(node.children))
    } else if (!node.is_dir && node.name.endsWith(".md")) {
      files.push(node)
    }
  }
  return files
}

/** 文件名 → 节点 id（去掉 .md 后缀）。 */
export function fileNameToId(fileName: string): string {
  return fileName.replace(/\.md$/, "")
}

/** 提取页面内所有 [[wikilink]] 目标（已 trim）。 */
export function extractWikilinks(content: string): string[] {
  const links: string[] = []
  const regex = new RegExp(WIKILINK_REGEX.source, "g")
  let match: RegExpExecArray | null
  while ((match = regex.exec(content)) !== null) {
    links.push(match[1].trim())
  }
  return links
}

/** 从 frontmatter title → 一级标题 → 文件名 推断标题。 */
export function extractTitle(content: string, fileName: string): string {
  const frontmatterMatch = content.match(/^---\n[\s\S]*?^title:\s*["']?(.+?)["']?\s*$/m)
  if (frontmatterMatch) return frontmatterMatch[1].trim()
  const headingMatch = content.match(/^#\s+(.+)$/m)
  if (headingMatch) return headingMatch[1].trim()
  return fileName.replace(/\.md$/, "").replace(/-/g, " ")
}

/**
 * 链接 key 归一化：NFKC（折叠全角→半角，如 ＡＩ→AI、１２３→123）+ 小写 + 空白转连字符。
 * 注：未做繁→简转换——本库是简体 A 股资料，繁简混用概率极低，不值得为此引入 opencc 依赖；
 * 若将来确需，可在此末尾追加一步 opencc t2s。
 */
export function normalizeKey(s: string): string {
  return s.normalize("NFKC").toLowerCase().replace(/\s+/g, "-")
}

/**
 * 把一个 wikilink 目标解析到已知节点 id。
 * 顺序：直配 → 去掉目录前缀后直配 → 归一化（NFKC/大小写/空格↔连字符）匹配。
 * 返回命中的 id，未命中返回 null。
 */
export function resolveTarget(raw: string, nodeIds: ReadonlySet<string>): string | null {
  if (nodeIds.has(raw)) return raw

  // 处理带前缀的链接，如 "股票/英维克" → "英维克"
  const basename = raw.includes("/") ? raw.split("/").pop()! : raw
  if (nodeIds.has(basename)) return basename

  const target = normalizeKey(basename)
  for (const id of nodeIds) {
    if (normalizeKey(id) === target) return id
  }
  return null
}
