import { describe, it, expect } from "vitest"
import { parseFileBlocks, parseReviewBlocks } from "../ingest-parse"

describe("parseFileBlocks", () => {
  it("分隔符格式：解析多个文件块（含连字符路径）", () => {
    const text = `preamble
---FILE: wiki/概念/mean-reversion.md---
# 均值回归
body
---END FILE---
---FILE: wiki/index.md---
idx
---END FILE---`
    const { files, suspectedDropped } = parseFileBlocks(text)
    expect(files).toHaveLength(2)
    expect(files[0].path).toBe("wiki/概念/mean-reversion.md")
    expect(files[0].content).toContain("# 均值回归")
    expect(files[1].path).toBe("wiki/index.md")
    expect(suspectedDropped).toBe(0)
  })

  it("分隔符格式：缺 END 的坏块计入 suspectedDropped", () => {
    const text = `---FILE: wiki/a.md---
ok
---END FILE---
---FILE: wiki/broken.md---
no end marker here`
    const { files, suspectedDropped } = parseFileBlocks(text)
    expect(files).toHaveLength(1)
    expect(files[0].path).toBe("wiki/a.md")
    expect(suspectedDropped).toBe(1)
  })

  it("JSON 格式：解析 files 数组，正文含分隔符串也不受影响", () => {
    const text = `\`\`\`json
{"files":[{"path":"wiki/x.md","content":"内容里有 ---END FILE--- 也没事"}]}
\`\`\``
    const { files, suspectedDropped } = parseFileBlocks(text)
    expect(files).toHaveLength(1)
    expect(files[0].path).toBe("wiki/x.md")
    expect(files[0].content).toContain("---END FILE---")
    expect(suspectedDropped).toBe(0)
  })

  it("正文含花括号但用分隔符格式 → 不被误判为 JSON", () => {
    const text = `---FILE: wiki/code.md---
示例：{ "k": 1 }
---END FILE---`
    const { files } = parseFileBlocks(text)
    expect(files).toHaveLength(1)
    expect(files[0].path).toBe("wiki/code.md")
  })
})

describe("parseReviewBlocks", () => {
  it("分隔符格式：解析 type/title/OPTIONS/PAGES/SEARCH", () => {
    const text = `---REVIEW: suggestion | 值得深挖的方向---
描述文字
OPTIONS: Create Page | Skip
PAGES: wiki/a.md, wiki/b.md
SEARCH: q1 | q2
---END REVIEW---`
    const items = parseReviewBlocks(text, "src.pdf")
    expect(items).toHaveLength(1)
    expect(items[0].type).toBe("suggestion")
    expect(items[0].title).toBe("值得深挖的方向")
    expect(items[0].sourcePath).toBe("src.pdf")
    expect(items[0].affectedPages).toEqual(["wiki/a.md", "wiki/b.md"])
    expect(items[0].searchQueries).toEqual(["q1", "q2"])
    expect(items[0].description).toBe("描述文字")
  })

  it("JSON 格式：解析 reviews 数组", () => {
    const text = `{"files":[{"path":"wiki/x.md","content":"c"}],"reviews":[{"type":"duplicate","title":"可能重复","description":"d","options":["Create Page","Skip"],"pages":["wiki/x.md"]}]}`
    const items = parseReviewBlocks(text, "s.md")
    expect(items).toHaveLength(1)
    expect(items[0].type).toBe("duplicate")
    expect(items[0].title).toBe("可能重复")
    expect(items[0].options.map((o) => o.label)).toEqual(["Create Page", "Skip"])
  })
})
