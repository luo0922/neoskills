# 模板流水线

## 1. 定位

模板流水线指从「原始研报 docx + 模板 docx + schema」到「合成 docx」的运行时机制。它由两个 skill 串联：

- `report_extractor`：从原始报告里取字段值、切 fragment
- `report_composer`：把字段值与 fragment 写进模板，渲染输出 docx

本文档讲机制——切片语义、锚点抽象、Jinja2 守卫推导、降级策略、依赖库。

模板的字段类型与结构契约见 [template_schema.md](./template_schema.md)。
extractor 与 composer 各自的 CLI 命令、模块组织、对外契约见对应 skill 目录的 `SKILL.md` 与 `references/`。

## 2. 输入与输出

输入：

- 模板 `template.docx`：含 Jinja2 标签 `{{ field }}`、`{% if field %}...{% endif %}`、`{% for ... %}...{% endfor %}` 等
- 原始报告 `report.docx`：分析师写好的研报
- `schema.yaml`：每个字段的 `type` / `source` / `required` / `prompt`

中间产物：

- `elements.yaml`：所有字段的最终值（`type: string` 写文本，`type: fragment` 写 docx 路径，`type: image` 写图片路径）
- `fragments/<field>.docx`：每个 fragment 字段对应一份独立 docx

输出：

- 合成 `report_output.docx`

## 3. 依赖库

| 库 | 角色 |
|---|---|
| `python-docx` | 直接操作 docx OPC 结构（extractor 切片、低层 XML 读写） |
| `docxtpl` | 用 docx 作 Jinja2 模板渲染（composer 唯一渲染路径）|
| `jinja2` | 解析模板 AST 提取字段名、推导守卫关系（extractor 用） |
| `docxcompose` | docxtpl 的间接依赖；负责跨 docx 合并时的 OPC part 复制 |

`docxtpl` 是事实标准，覆盖：`{{}}` 占位符、`{%if%}` `{%for%}` 控制流、过滤器、跨 run 拆分修复、Word 专属段/行/列/run 删除标签 (`{%p%}` `{%tr%}` `{%tc%}` `{%r%}`)、InlineImage、Subdoc。

## 4. Fragment 切片机制：减法切片

### 4.1 统一语义

Fragment 字段的切片可以用一句话概括：

> **从模板里占位符所在的「容器」出发，到原报告对应容器内容里减去模板已经写好的固定部分，剩下的就是 fragment。**

容器有两种物理形式：

| 容器 | 物理位置 | 例子 |
|---|---|---|
| 节 | 两个分节符之间的 body 子序列 | `{{ body }}`（独占一节）；`{{ english_summary }}`（节里还有 "APPENDIX 1"、"Summary" 两段固定标题） |
| cell | 表格的某个单元格 | `{{ abstract }}`（封面表格的某个 cell） |

「模板已经写好的固定部分」就是模板里占位符容器内除占位符之外的段落和文字。当容器里只有占位符（如 `{{ body }}` 独占一节），固定部分为空集，切出来就是整节内容。

### 4.2 锚点四元组

切片定位用四个锚点，组合后能描述任意 fragment：

| 锚点 | 含义 |
|---|---|
| `outer_before` | 容器之前的最后一段文本（容器起点的外锚）|
| `outer_after` | 容器之后的第一段文本（容器终点的外锚）|
| `inner_before` | 容器内占位符前的固定段（切起点的内锚）|
| `inner_after` | 容器内占位符后的固定段（切终点的内锚）|

任一锚点为空表示退化到容器边界。三个常见字段套进去：

| 字段 | outer_before | outer_after | inner_before | inner_after |
|---|---|---|---|---|
| body | 封面节末标记 | 英文摘要节首段 | ∅ | ∅ |
| english_summary | 正文节末段 | 附录节首段 | `["APPENDIX 1", "Summary"]` | ∅ |
| abstract | （cell 容器，由 cell_path 直接定位）| — | cell 内提示语段 | ∅ |

cell 容器不需要 outer 锚点，由 `cell_path`（嵌套表坐标）直接定位；只用 inner 锚点扣掉 cell 内的固定提示语。

### 4.3 锚点匹配规则

锚点参数是纯字符串，匹配算法自动从段落 XML 中提取展示文本：

```
text = "".join(t.text for t in child.iter("w:t"))
text = text.replace("\xa0", " ")
text = " ".join(text.split()).strip()

匹配 = strip 后精确相等（==）
```

只支持精确匹配。原报告偏离模板时进入降级流程，不悄悄做模糊匹配。

### 4.4 切片的物理实现

```
1. shutil.copyfile 原 docx → fragment.docx        # 整包复制，所有 OPC part 继承
2. 打开副本，按容器 + 四锚点算出保留的 body children 范围 [start, end]
3. 删除范围外的所有 body children
4. 删除任何承载 sectPr 的段落（fragment 不带节属性）
5. 末尾保留一个游离 sectPr（继承自原 docx）以满足 docx 文件合法性
6. strip 首尾空段，保存
```

### 4.5 切片产物形态

Fragment 是「**纯段落 + 纯表格 + 末尾一个游离 sectPr** 的独立可打开 docx」。

- 不含分节符段落、不含节级页面属性
- 末尾游离 sectPr 是 docx 文件合法性需要，不是 fragment 内容；composer 复制段落到模板时会跳过它
- 整包复制天然继承 styles、numbering、theme、fontTable、settings、media、charts、embeddings 等所有关联 part；不做 GC，少量冗余换简洁
- 节属性（页大小、页边距、页眉脚）归模板所有，不进 fragment

## 5. Jinja2 守卫推导

### 5.1 模板里的守卫

Jinja2 的 `{% if X %}...{% endif %}` 守卫块在模板里表达两类语义：

- **条件渲染**：守卫字段为空时整块不渲染
- **字段绑定**：同一守卫块里的多个字段绑在一起，要么一起出现要么一起不出现

例：分析师 8 字段在模板里是 4×2 排版，每个 cell 里若干字段被 `{%if aN_cn%}...{%endif%}` 包住，cn 缺失时整个 cell 不渲染。

### 5.2 用 `jinja2.meta` 提取

模板字段名和守卫关系都从 Jinja2 AST 推导，不靠正则：

```python
from jinja2 import Environment, meta
from docxtpl import DocxTemplate

tpl = DocxTemplate(template_path)
xml = tpl.patch_xml(tpl.get_docx().element.body.xml)   # 修复跨 run 拆分
ast = Environment().parse(xml)

fields = meta.find_undeclared_variables(ast)           # 模板用了哪些字段名
```

守卫关系从 AST 的 `nodes.If` 节点收集：每个 `Name` 节点记录所在的最近 `If`，同一 `If` 里的所有 `Name` 收集为该字段的 `co_guarded`。

### 5.3 给字段附加的元信息

`find_placeholder` 工具的返回值除了物理位置（body_index / cell_path），还附带：

```json
{
  "field": "a1_en",
  "guarded_by": "a1_cn",
  "co_guarded": ["a1_cn", "a1_en", "a1_sfc"]
}
```

### 5.4 守卫一致性校验

字段提取完成后，对每个字段做二次校验：

| 情况 | 处理 |
|---|---|
| 字段为空 + 守卫字段也为空 | 一致缺失，不写 results、不写 issue |
| 字段为空 + 守卫字段或 co_guarded 字段已有值 | 绑定不一致，写 issue |
| 字段有值 + 守卫字段为空 | 不应该出现的字段，写 issue |

这是纯结构判断，不依赖 LLM，能捕获分析师常见的人为遗漏。

### 5.5 对未来 Jinja2 语法的开放

模板可以自由使用 `{%for%}` 循环、过滤器、自定义函数。`jinja2.meta` 自动覆盖这些语法。Schema 不需要新增字段类型来表达这些语义。

## 6. 降级模型

切片和取值的成功率不是百分百。模板和原报告对不上时分三级处理：

```
L1  结构性精确切片 / 取值
    ── 锚点精确匹配 / cell 路径直接定位
    └─ 失败时 ↓

L3  LLM 语义降级
    ── 输入: schema.prompt + 原报告 inspect 结构 + 可疑区域文本
    ── 输出（强约束 JSON）:
        fragment 字段: { before_anchor, after_anchor, container_hint, confidence, rationale }
        string 字段:   { value, source_text_excerpt, confidence, rationale }
    ── extractor 拿到后:
        fragment: 仍用切片函数验证 + 切片
        string:   assert value in original_report_text（防幻觉）
    └─ 失败 / 低置信度时 ↓

L4  写 issue, 询问用户
    ── problem 描述: 已经走过哪几级、each tried what
    ── suggestion: 可操作的下一步
    ── 由 report_generator 与用户交互
```

### 6.1 触发降级的信号

| 触发 | 走到 |
|---|---|
| 模板锚点在原报告精确匹配失败 | L1 → L3 |
| 锚点匹配多处（ambiguous） | L1 → L3（LLM 选哪个）|
| 切片产物长度异常（0 段 / 远超合理范围） | L1 → L3（LLM 复核） |
| string 字段 cell 为空但守卫字段有值 | L1 → L3（LLM 全局扫描） |
| L3 结果 confidence=low / 验证失败 | L3 → L4 |

### 6.2 关键约束

- L3 的 LLM **永远不直接产出 fragment 文件**。它只输出位置描述，由 extractor 复用 L1 的切片函数。这样保证产物可审计、不会幻觉内容。
- L3 的 string 值必须能在原报告中找到原文 substring，否则视为幻觉，转 L4。
- L3 的执行权归 extractor skill。report_generator 只承担 L4 时与用户交互的职责。

### 6.3 降级痕迹可观测

切片与字段提取的返回值携带元信息：

```json
{
  "out_path": "...",
  "level": "L1" | "L3",
  "anchors_used": { "outer_before": [...], ... },
  "warnings": [...]
}
```

`level=L3` 的产物建议人工抽查。

## 7. Composer 渲染机制

### 7.1 三种字段，三种渲染方式

```python
from docxtpl import DocxTemplate, InlineImage
from docx.shared import Mm

doc = DocxTemplate(template_path)

context = {}
for field, value in elements.items():
    t = field_types[field]
    if t == "string":
        context[field] = value
    elif t == "image":
        context[field] = InlineImage(doc, value, width=Mm(80))
    elif t == "fragment":
        context[field] = doc.new_subdoc(value)   # value 是 fragment.docx 路径

doc.render(context)
doc.save(output_path)
```

Jinja2 的所有控制流（守卫、循环、过滤器）和跨 run 拆分修复由 `docxtpl` 内部处理，composer 不需要任何自写逻辑。

### 7.2 Fragment 嵌入与 chart 处理

`docxtpl.Subdoc` 嵌入含 chart 的 fragment 时自动复制完整关系链：

- chart.xml 及其依赖（colors.xml、style.xml、themeOverride.xml、外部 OLE 链接）
- `[Content_Types].xml` 自动注册
- `word/_rels/document.xml.rels` 自动建立 chart 关系
- 按需复制：fragment 内未被实际引用的 chart 不会被带进输出

实验验证见 [temp/extractor_composer_redesign_experiment/](../../temp/extractor_composer_redesign_experiment/)。

### 7.3 Cell 内嵌 fragment

模板的某个 cell 里写 `{{ abstract }}` 时，`docxtpl.Subdoc` 自动把 fragment 的段落插入到该 cell。前提是 fragment 不含分节符段落——这是 extractor 已经保证的。

## 8. 设计取舍记录

### 8.1 为什么不分 block / page 两种 fragment

最初的设计想区分"局部块（不接管页面）"与"整页（接管页面、含 chart）"。深入分析后发现两种本质上是同一种切片：都是减法切片，都不带分节符。"是否含 chart"是 OPC part 复制问题，与切片语义无关，由 docxtpl Subdoc 解决。引入 `fragment_mode` 是过度建模。

### 8.2 为什么不自己写 OPC part 递归合并

原计划是自己实现 chart 关系递归复制（取代 composer 当前 `_relationship_id_map` 函数对 chart 的拒绝处理）。实验确认 `docxtpl.Subdoc` 已完整覆盖该能力，自写代码是重新发明轮子。

### 8.3 为什么不用 jinja2 渲染做反向提取

`jinja2.meta` 只负责模板侧的字段名和 AST 解析。从渲染后的原报告反向提取字段值是另一个问题——`docxtpl` / `jinja2` 都不支持。这部分由 extractor 自己用切片 + LLM 完成，与 jinja2.meta 协作。

### 8.4 为什么 fragment 末尾保留一个游离 sectPr

docx 规范要求 body 必须以 sectPr 结尾。完全去掉 sectPr 的 docx 在 Word 中表现不可预测（部分版本拒绝打开，部分自动补一个默认 sectPr）。保留一个游离 sectPr 让 fragment 是合法独立 docx，便于审稿和单独预览；composer 端复制段落时跳过即可。

### 8.5 为什么扣件锚点只支持精确匹配

宽松匹配（normalize 后子串包含、正则）能处理一些边角情况，但容易误命中长段里的子串。现实中模板锚点和原报告偏差通常意味着分析师改了结构——这种情况应该走 L3 让 LLM 判断，而不是默默拼凑。精确匹配 + L3 降级比"L1 + L2 + L3"三级更清晰。

## 9. 不在本文档范围

- **每个 skill 的对外契约（输入/输出/不负责什么）**：见 [skill_report_extractor.md](./skill_report_extractor.md) 与 [skill_report_composer.md](./skill_report_composer.md)
- **字段类型系统与 schema 结构规则**：见 [template_schema.md](./template_schema.md)
- **整体业务流（含 market_data、PDF、提交等）**：见 [skill_report_generator.md](./skill_report_generator.md)
- **CLI 命令与模块组织**：见各 skill 目录的 `SKILL.md` 和 `references/`
