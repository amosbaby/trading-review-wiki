import { describe, it, expect } from "vitest"
import { normalizeKey, resolveTarget, fileNameToId, extractWikilinks } from "../wiki-link"

describe("normalizeKey", () => {
  it("折叠全角到半角（NFKC）", () => {
    expect(normalizeKey("ＡＩ")).toBe("ai")
    expect(normalizeKey("１２３")).toBe("123")
  })
  it("小写化并把空白转连字符", () => {
    expect(normalizeKey("Mean Reversion")).toBe("mean-reversion")
  })
})

describe("resolveTarget", () => {
  const ids = new Set(["英维克", "mean-reversion", "沃格光电", "ai测试"])

  it("直接命中", () => {
    expect(resolveTarget("英维克", ids)).toBe("英维克")
  })
  it("去掉目录前缀后命中", () => {
    expect(resolveTarget("股票/英维克", ids)).toBe("英维克")
  })
  it("大小写 / 空格↔连字符 不敏感", () => {
    expect(resolveTarget("Mean Reversion", ids)).toBe("mean-reversion")
    expect(resolveTarget("MEAN-REVERSION", ids)).toBe("mean-reversion")
  })
  it("全角字符经 NFKC 后命中（修复点）", () => {
    expect(resolveTarget("ＡＩ测试", ids)).toBe("ai测试")
  })
  it("无匹配返回 null", () => {
    expect(resolveTarget("不存在的页面", ids)).toBeNull()
  })
})

describe("fileNameToId / extractWikilinks", () => {
  it("fileNameToId 去掉 .md", () => {
    expect(fileNameToId("英维克.md")).toBe("英维克")
  })
  it("extractWikilinks 提取目标，支持别名语法", () => {
    expect(extractWikilinks("见 [[英维克]] 和 [[股票/沃格光电|沃格]]。")).toEqual([
      "英维克",
      "股票/沃格光电",
    ])
  })
})
