# 锚点定位规则

## 锚点是什么

锚点就是一段从原报告里复制出来的可见文本。它的目的是在 body 顶层元素列表里精确定位某个段或表。

**好锚点**：唯一、长度适中、不含频繁变动的字段值。
**差锚点**：常见短词（"摘要"、"风险"）、含分析师替换文本（公司名、ticker）、跨段文字。

## 匹配规则

1. 归一化：NBSP（`\xa0`）→ 普通空格；折叠所有连续空白；去首尾空白
2. 然后严格 `==`

**不支持**：
- 子串匹配（"alp" 不会匹配 "alpha"）
- 模糊匹配（"hellow" 不会匹配 "hello"）
- 正则
- 大小写折叠

设计原则：宁可显式失败让 LLM 重选锚点，也不要悄悄匹配错位置。

## body 顶层元素的代表性文本

| 元素 | 代表性文本 |
|------|-----------|
| `<w:p>` | 段内所有 `<w:t>` 合并、归一化 |
| `<w:tbl>` | 第一行第一格的第一段（归一化） |
| `<w:sdt>` / `<w:sectPr>` / 其他 | 空（不参与匹配） |

表用"第一格第一段"是因为合并整张表会拿到大量字段值和占位符，锚点不稳定。
模板表通常在第一格写标识符（如 `[Table_Main]`），稳定且足够区分。

## 失败 diagnosis

`slice` 失败返回：

```json
{
  "ok": false,
  "error": "...",
  "diagnosis": {
    "phase": "outer_before|outer_after|inner_before|inner_after|cell_path|window_empty",
    "anchor_text": "...",
    "match_count": 0|1|N
  }
}
```

各 phase 的处理建议：

- **outer_before / outer_after** match_count=0 → 报告里没这段文字。用 inspect-docx 重选
- **outer_before / outer_after** match_count>1 → 锚点歧义。换更长的、上下文更独特的文字
- **inner_before** 不匹配 → 容器开头实际不是这段。检查容器边界对不对
- **cell_path** 越界 → cell 索引错。用 inspect-docx 看实际有几张表 / 表有几行
- **window_empty** → outer_before 在 outer_after 之后，逻辑反了

## 何时切到 L3

- 锚点失败 1-2 次仍无法定位
- schema.prompt 描述的位置在样本里被分析师改过
- 报告结构跟模板预期偏差较大

L3 流程：调用方拿 inspect-docx 的 JSON 给 LLM，让 LLM 看 body 结构后挑新锚点重试。

## 节容器 vs cell 容器选择

- 取段范围（多段、可能跨页、含表）→ 节容器
- 取单格内容（封面表 abstract / 作者表 cell）→ cell 容器

cell 容器只取 cell 直属段，不递归嵌套表。schema 里规定为 cell-fragment 的字段都是纯文本段，这个简化够用。
