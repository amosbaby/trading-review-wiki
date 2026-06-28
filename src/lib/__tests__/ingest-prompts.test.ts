import { describe, it, expect } from "vitest"
import { buildWriteInstructions } from "../ingest-prompts"

describe("buildWriteInstructions", () => {
  const withSource = buildWriteInstructions({
    sourceFileName: "report.pdf",
    wikiDirs: ["wiki/股票/", "wiki/策略/"],
  }).join("\n")
  const generic = buildWriteInstructions({}).join("\n")

  it("autoIngest 变体：注入源文件名与真实目录", () => {
    expect(withSource).toContain("wiki/sources/report.md")
    expect(withSource).toContain('sources: ["report.pdf"]')
    expect(withSource).toContain("wiki/股票/, wiki/策略/")
    expect(withSource).toContain('The `sources` field MUST always contain "report.pdf"')
  })

  it("两个变体都包含全部关键规则（交互路径此前缺失，本次修复）", () => {
    for (const text of [withSource, generic]) {
      expect(text).toContain("## Confidence Rules")
      expect(text).toContain("| A | 3+ independent sources")
      expect(text).toContain("confidence_grade")
      expect(text).toContain("## Review Items")
      expect(text).toContain("---REVIEW: type | Title---")
      expect(text).toContain("## OPTIONS Rules")
      expect(text).toContain("CRITICAL RULES")
    }
  })

  it("无源文件名时 sources 为空、不强加 source-MUST 行", () => {
    expect(generic).toContain("sources: []")
    expect(generic).not.toContain("MUST always contain")
  })
})
