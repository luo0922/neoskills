# Schema 设计原则

## 定位

研报 schema 是模板内容契约。

它只定义四类信息：

1. 模板需要哪些字段。
2. 每个字段的类型。
3. 每个字段的来源。
4. `source: report` 字段的提取指引。

## schema 负责什么

- 定义模板槽位需要的字段。
- 定义每个字段的 `type`。
- 定义每个字段的 `source`。
- 为 `source: report` 的字段提供 `prompt`。

## schema 不负责什么

- `report_language` 这类上游路由信息。
- 下游业务对象的完整定义。
- `*_generated` 这类运行时状态。
- 能由目录、文件名或稳定约定直接推出的信息。
- 模板以外的业务边界说明。

## 文件位置

放在neolyst_db的文件存储中：
```text
templates/{report_type}/{language}/schema.yaml
```

每个 `report_type × language` 组合各有一个 schema 文件。

## 字段定义

字段属性只保留最小集合。能由目录、命名或稳定约定直接推出的信息，不要重复写进 schema。

字段名必须全局唯一。出现重名就是 schema 设计错误。

| 属性 | 必填 | 说明 |
|------|------|------|
| `type` | 是 | `string`、`fragment`、`image` |
| `source` | 是 | 字段值来源，约定式插件名 |
| `required` | 否 | 字段是否必填；未声明时默认 `true` |
| `description` | 是 | 一句话说明字段含义 |
| `example` | 否 | 仅在示例值能帮助理解格式时使用 |
| `prompt` | `source: report` 时必填 | 给 Claude 的提取指引，允许多行 |

### `type`

`type` 决定 `report_composer` 如何把字段写进模板：

- `string`：替换普通文本占位符。
- `fragment`：插入 Word 片段。
- `image`：插入图片。

### `source`

`source` 表示字段值由谁提供。`report_generator` 会按 `source` 分组，再分派给对应 handler。

`report` 是特殊值，表示内容来自原始报告本身。其他值直接使用 skill 名。

| source | 含义 | 处理方 |
|--------|------|--------|
| `report` | 来自原始报告 | `report_extractor` / `report_writer` |
| `market_data` | 市场快照、行情数据来源与图表 | `market_refresh` |

新增 `source` 时：

- 在 schema 里直接写这个名称。
- 实现对应 handler。
- 不需要额外注册表。

### `required`

- 未声明时默认 `true`。
- 只有明确允许缺失的字段才写 `required: false`。
- 不同语言的 schema 不要求字段集合完全对称；是否可缺失，取决于该模板是否真的存在这个槽位。

### `description`

`description` 只回答一件事：这是什么。

不要在这里写位置、识别方式、布局特征或格式要求。

### `example`

只在示例值能帮助理解字段格式时使用。示例不能替代 `prompt`，也不能承担提取指引。

### `prompt`

`prompt` 只用于 `source: report` 的字段，用来告诉 Claude 去哪里找、识别什么特征、输出什么格式。

- 短指引用单行。
- 长指引用 `|` 多行写法。
- 写稳定锚点，不写模糊位置。
- 先写定位，再写识别特征，最后写输出要求。
- 不要把单一结构标记当成唯一前提。

#### `prompt` 的锚点顺序

写 `prompt` 时，优先组合多个锚点，保证某个锚点缺失时仍可识别：

1. 结构锚点：表格名、隐藏 caption、已知块标记。
2. 可见锚点：标签文字、标题文字、前后固定短语。
3. 布局锚点：页位置、左右区域、表格行列、是否整页。
4. 内容锚点：格式特征、语言特征、值域特征。

规则：

- 结构锚点优先，但不是必需。
- 原始文档里的结构标记可能被误删，`prompt` 必须保留可见锚点或布局锚点作为后备。
- 不要写成“通常在封面下方”这类无法操作的描述。

短示例：

```yaml
prompt: 封面页公司名称行中，括号内的股票代码
prompt: 首页右侧摘要区域的完整摘要块，不跨页
prompt: 作者表第 2 行第 3 列的人名单元格，提取 “SFC:” 后的执照号
```

## fragment 设计

`type: fragment` 表示字段值是一个 `.docx` 内容块路径。`report_extractor` 用减法切片从原始报告里切出 fragment；`report_composer` 通过 docxtpl Subdoc 将其写入模板，chart 等 OPC part 随整包复制一并保留。

### 减法切片

Fragment = 容器内容 − 模板固定文字。容器是模板里占位符所在的物理区域；从原报告对应区域里减去模板已写好的固定段落，剩下的就是 fragment。

容器有两种形式：

| 容器 | 定位方式 | 典型字段 |
|------|---------|---------|
| cell | `cell_path`（顶层表格顺序索引 × 行 × 列，从 0 计） | `abstract` |
| 节 | `outer_before` / `outer_after` 锚定两端 | `body`、`english_summary` |

### 锚点四元组

切片用四个纯文本锚点定位：

| 锚点 | 含义 |
|------|------|
| `outer_before` | 容器之前的最后一段文本（节容器起点的外锚）|
| `outer_after` | 容器之后的第一段文本（节容器终点的外锚）|
| `inner_before` | 容器内、片段正文之前的固定段（切起点的内锚，可多个）|
| `inner_after` | 容器内、片段正文之后的固定段（切终点的内锚，可多个）|

任一锚点为空表示退化到容器边界。cell 容器不需要 outer 锚点，只用 inner 锚点扣掉固定提示语。

锚点匹配规则：合并所有 `w:t` 文本、将 `\xa0` 替换为空格、折叠空白后精确匹配（`==`）。

详细机制见 [template_pipeline.md §4](./template_pipeline.md)。

### fragment 的 `prompt`

fragment 字段的 `prompt` 供 `report_extractor` 的 L3 LLM 降级流程使用，必须说明：

- 容器类型（cell 或节）。
- 节容器的 `outer_before` / `outer_after` 描述。
- 需要用 `inner_before` 删掉哪些固定模板文字。
- 明确排除哪些内容。

## 模板优先，不追求业务对称

schema 的主语是模板，不是业务对象。

因此：

- 字段是否存在，取决于模板是否有对应槽位。
- 字段是否可缺失，取决于该模板是否允许留空。
- 同一 `report_type` 的不同语言模板，不要求字段集合完全一致。
- 如果模板引擎不支持循环或嵌套，schema 可以使用扁平字段设计。

不要为了“看起来对称”而添加模板根本不会消费的字段。

## 特殊结构：分析师槽位

分析师信息不是普通重复字段，而是模板中的固定槽位组。

因此：

- schema 不使用 `analysts[]` 这类嵌套结构。
- schema 使用扁平字段 `a1_*` 到 `a8_*` 表达分析师槽位。
- `a1_*` 是必填槽位。
- `a2_*` 到 `a8_*` 是可选槽位。
- 同一槽位内的四个字段必须作为一组理解，不能按互不相关的单字段解释。
- 槽位四个字段全有值：该槽位按字段分别成功。
- 槽位四个字段全为空：
  - `a1_*` 全部失败，错误为 `required_missing`
  - `a2_*` 到 `a8_*` 全部成功，`value` 为空字符串
- 槽位部分有值、部分为空：该槽位全部失败，错误为 `slot_incomplete`

这里“可选槽位整组留空算成功”是 schema 语义的一部分，后续 handler 不得重解释。

## 模板特定规则放在哪里

这份文档定义通用原则，也记录会影响 schema 建模方式的特殊结构约定；不记录某一种报告模板的具体字段集、页布局或表格映射。

模板特定规则应放在各自的 schema 中，通过字段名、`required`、`description` 和 `prompt` 表达，例如：

- 某个报告类型是否存在双语公司名。
- 某种语言模板是否存在额外 fragment。
- 某张作者表的实际行列映射。
- 某类附录或披露页的边界。
