# 设计决策记录（v2）

这份文档记录 v2 实现里每个非显然的选择，方便日后审稿和对比。

## 1. cell_path 的索引基数

**决策：** `cell_path = [(top_table_seq, row, col), (nested_seq, row, col), ...]`

- `top_table_seq` 是 body 里 `<w:tbl>` 元素按出现顺序的 0 起索引（第 1 个顶层表是 0）
- 后续 tuple 是该 cell 内嵌套表的同等索引
- **遍历用 raw XML（`tbl.findall("w:tr")[ri].findall("w:tc")[ci]`）**，不用 python-docx 的 `table.rows[ri].cells[ci]`

**为什么不用 python-docx 的 cells API：** python-docx 把合并单元格"消解"成 layout 视图——同一个 `<w:tc>` 可能映射到多个 `(row, col)` 坐标。模板里 `find_placeholder` 的结果用 raw XML 算，到 slicer 又得用 layout 视图取——两套基数对不上。**raw XML 一致到底，零陷阱。**

## 2. body 元素的"代表性文本"

锚点匹配在 body 顶层元素（`<w:p>` / `<w:tbl>` / `<w:sdt>` / `<w:bookmarkEnd>` / `<w:sectPr>`）层面发生。每种元素的代表性文本：

| 元素 | 代表性文本 |
|------|-----------|
| `<w:p>` | 段内所有 `<w:t>` 文本合并、归一化 |
| `<w:tbl>` | 第一行第一格第一段文本（归一化）|
| 其他（sdt / bookmarkEnd / sectPr） | 空字符串（不参与匹配） |

**为什么 tbl 用"第一段"而不是"全表合并"：** 真实样本里 cover table 合并文本可能上千字，几乎全是 schema 标识符 + 字段值 + 占位符。锚点要稳定就只看头部标识（如 `[Table_Main]`、`[Table_disclaimer]`）。

**为什么 sdt 不参与：** sdt 通常包目录或控件，文本不稳定（目录会随 body 变）。把它当透明元素，按位置算锚点，但不让它当锚点。

## 3. 锚点文本归一化

```
text = "".join(t.text for t in elem.iter("w:t"))
text = text.replace("\xa0", " ")     # 非断行空格 → 普通空格
text = " ".join(text.split())        # 折叠所有连续空白（含 tab、newline）
text = text.strip()
```

匹配是 `normalize(needle) == normalize(rep)` 严格相等。**不做子串匹配、不做模糊匹配。**

理由（同设计文档 §8.5）：宽松匹配易误命中长段子串。模板和报告锚点偏差通常意味着分析师改了结构 → L3 让 LLM 决断比悄悄拼凑安全。

## 4. sectPr 段的处理

**决策：保留段落，仅剥离 `<w:pPr><w:sectPr/>` 子元素。**

设计文档（template_pipeline.md §4.4）原文写"删除任何承载 sectPr 的段落"。但实际样本里发现：

- Vistra 报告 [212] 是带 sectPr 同时含正文 "Electricity demand is lower than expected; …" 的段落
- 删段会丢正文

**改进：** 不删段，只删段落里 `<w:pPr>` 下的 `<w:sectPr>` 子元素。结果：
- 段落和正文保留
- 节属性（页大小、页眉脚等）丢弃 → fragment 不带节属性 ✓
- composer 嵌入时不会带入异常分页 ✓

游离的 `<w:sectPr>`（body 末尾）不动，保留 docx 合法性。

## 5. 守卫推导

**决策：** 用 `jinja2.Environment().parse()` 拿 AST，遍历 `nodes.If`：

- 把 `If.test`（最常见是 `nodes.Name`）记成被守卫字段的 `guarded_by`
- 收集 `If` 的整个子树（含 elif、else）里所有 `nodes.Name`，作为该字段集合的 `co_guarded`
- 多个独立 `{%if X%}` 块出现同一字段时，`co_guarded` 合并
- 嵌套 `{%if%}` 把内层 `Name` 的 `guarded_by` 记成最近一层的守卫名

**预处理：** 必须先用 `DocxTemplate.patch_xml()` 修复跨 run 拆分，否则 `{{ a1_cn }}` 可能被 Word 拆成 `<w:r>{<w:r>{</w:r>...` 多 run，AST 解析会错。

## 6. fragment 切片产物形态

```
1. shutil.copyfile 整包复制（继承所有 OPC part：styles, charts, media, ...）
2. 锚点定位 → 计算保留窗口 [start, end]
3. 删窗口外的 body children
4. 剥离段落上的 sectPr 子元素（不删段）
5. strip 首尾空段（仅纯文本无 drawing/run 内容的 <w:p>）
6. 保留 body 末尾的游离 <w:sectPr>（不存在则补一个）
7. 保存
```

**"空段"判定：** 段内 `<w:t>` 合并文本归一化后为空 **且** 段内不含 `<w:drawing>` / `<w:pict>` / `<w:object>`（图片、图形）。否则段虽然没文字也得保留。

## 7. CLI 命令集

每个命令做一件原子事，schema 字段无关，只接受 field name / 锚点字符串 / 路径。

| 命令 | 用途 |
|------|------|
| `inspect-docx <path>` | dump body 结构 JSON，给 LLM 看（L3 用） |
| `scan-template <template>` | 列模板字段名 + 守卫关系 + 物理位置 |
| `read-cell <docx> --cell-path <json>` | 取指定 cell 的纯文本（string 字段 L1 用） |
| `slice <report> --out <path> --cell-path/--outer-before/...` | 减法切片（fragment 字段 L1 + L3 共用） |
| `validate-fragment <path>` | 校验 fragment 产物形态（无中间 sectPr 段、有内容） |
| `write-result --output <path>` | 把 stdin JSON 写到 result.json |
| `validate-result --result-json <path> --schema <path> --template <path>` | 校验 result.json：必填字段、守卫一致性 |

**没有 `find-anchor`、没有 `find-placeholder`：** find-anchor 的工作 LLM 直接传锚点给 slice，slice 失败时返回精确的失败原因（"not_found"/"ambiguous_n"），LLM 据此决策。find-placeholder 的工作并入 scan-template（一次返回所有字段位置）。**减少命令数 = 减少认知负担。**

## 8. L3 的边界

L3 的 LLM 调用归 SKILL.md 工作流（上层 Claude Code）调度，**不**在 extractor skill 内部。理由：

- 保持 skill 不依赖外部 API key
- skill 内只做确定性切片
- L3 流程是 "slice 失败 → 上层 LLM 看 inspect-docx 给新锚点 → 重调 slice"

`slice` 命令的失败 JSON 必须包含足够信息让上层 LLM 重试：

```json
{"ok": false, "error": "...", "diagnosis": {
  "phase": "outer_before|outer_after|inner_before|inner_after|cell_path|empty_fragment",
  "anchor_text": "...",
  "match_count": 0|1|N
}}
```

`scan-template` 提供模板侧的"参考锚点"——LLM 也会用 schema.prompt 来生成新候选。

## 9. 字符串字段提取（L1 优先）

设计文档对 string 字段的 L1 路径含糊。schema.prompt 写得详细但是自然语言。

**决策：v2 提供 `read-cell` 工具：**

- 上层工作流先用 scan-template 拿到每个 string 字段的物理位置（cell_path 或 body_index）
- 调 read-cell 拿 cell 文本
- 文本恰好就是字段值（如 "BSQ313"） → 直接 L1 成功
- 文本含多字段或需要解析（如 "西锐飞机 Cirrus (2507 HK)" 拆 ticker / company_cn / company_en） → 上层 LLM 拆分（仍算 L1，因为 cell 文本是确定的，LLM 只做格式拆分）
- cell 不存在或文本为空且字段非可选 → 上层 LLM 用 schema.prompt + inspect-docx 全局扫（L3）

**为什么不在 read-cell 里做拆分：** 拆分逻辑是 schema.prompt 描述的，每个字段不同，让 SKILL.md 工作流的 LLM 处理才符合"skill 不写字段名分支"的原则。

## 10. 守卫一致性校验（含分析师槽位）

`validate-result` 步骤：

1. 用 jinja_meta 拿到每个字段的 `guarded_by` / `co_guarded`
2. 对每个字段判定：
   - 字段在 results 有值，guarded_by 字段在 results 也有值 ✓
   - 字段在 results 有值，guarded_by 字段在 results 缺失 → 写 issue（"guard_missing"）
   - 字段在 results 缺失，guarded_by 字段也缺失 → 一致缺失，不报
   - 字段在 results 缺失，guarded_by 字段有值 → 同槽部分缺失（"slot_incomplete"），写 issue（除非该字段 schema 标 `required:false` 且整个 co_guarded 都缺失）

3. 分析师槽位（template_schema.md §特殊结构）的 a1_* 必填，其他 aN_* 可选——靠 schema.required 字段自动得出，不写槽位特判代码。

## 11. 测试目标

- 每个模块（anchor / jinja_meta / template_scan / slicer / contract / write_result / validate_result）至少 5 个单测 = 35+
- 集成测试：4 个真实样本（zh×2 + en×2）端到端跑 slice + validate
- 错误路径：anchor 找不到、找到多处、空 fragment、cell 不存在、cell_path 越界
- 目标：≥45 个测试，全部 ≤ 5s 跑完
