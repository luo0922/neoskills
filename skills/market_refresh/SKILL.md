---
name: market_refresh
description: |
  当 Codex 需要为研究报告模板生成 source: market_data 字段时使用。
  处理 market_refresh / market-refresh 工作流：现价、现价日期、市值、发行股数、
  一年高低价、相对收益图和推荐走势图。
  当 report_generator 传入 source: market_data schema 子集、ticker、历史推荐数据
  和输出目录时使用。
---

# market_refresh

## 职责范围

只处理 `source: market_data` 字段。

不要读取完整 schema。不要渲染模板。不要生成 Word 或 PDF。不要调用 `neolyst`。
不要 import 其他 skill 的 Python 代码。

首次使用：在 skill 根目录执行 `uv sync`。所有 `uv run python` 命令从本 skill 根目录执行。

## 输入

- `source: market_data` schema 子集
- `ticker`
  - 允许上游传展示态 ticker，不要求先适配某个数据源的命名规则
  - 调用默认 `yfinance` provider 前，必须先在本 skill 内标准化为 Yahoo Finance 可识别形式
  - 港股示例：`2507 HK` → `2507.HK`
- 历史推荐数据（每条字段：`date` / `rating` / `price` / `target`，可空）
- 输出目录
- 可选：报告日期 `YYYY-MM-DD`，未传则使用市场快照日期

## 输出

返回一个 JSON 对象：

```json
{"results": {}, "issues": []}
```

已经稳定生成的值写入 `results`。不稳定或缺失的字段写入 `issues`。

## 工作流

1. 只读取 `source` 为 `market_data` 的字段。
2. 在本 skill 内标准化 ticker；按标准化后的后缀识别市场（美股 / 港股 / A 股）。
   - 上游传 `2507 HK` 这类展示态时，先转成 `2507.HK` 再调用 `yfinance`
   - 上游 contract 保持宽松；若未来替换数据源，只在本 skill 调整标准化规则
3. 选择基准指数：美股 S&P 500，港股 恒生指数，A 股 上证指数。
4. 使用默认 `yfinance` provider 拉取市场快照、股票 1 年和 3 年历史、基准指数 1 年历史。
5. 生成 `string` 字段（按 schema `example` 格式化）。
6. 生成 `image` 字段：`relative_chart`（1 年双面板：上方相对收益 + 下方成交量）、
   `recommendation_chart`（3 年股价 + 推荐标记 + 文字摘要）。
7. 返回 `results / issues`。

## CLI

在 skill 根目录运行：

```bash
uv run python scripts/cli.py refresh \
  --schema <schema.yaml> \
  --ticker <ticker> \
  --output-dir <output-dir> \
  [--history-json <history.json>] \
  [--report-date YYYY-MM-DD]
```

CLI 输出 JSON 到 stdout：

```json
{"ok": true, "results": {...}, "issues": []}
```

`history.json` 文件内容形如：

```json
[
  {"date": "2025-07-25", "rating": "OUTPERFORM", "price": 9.49, "target": 10.00}
]
```

## 检查项

在确认一次运行成功前：

- 确认顶层 JSON `ok` 为 `true` 且 `issues` 为空。
- 确认每个 `results` key 都来自输入的 market schema。
- 确认图片结果路径存在。
- 确认 `relative_chart` 图例中的基准指数名与 ticker 所属市场一致
  （美股 `S&P 500` / 港股 `Hang Seng Index` / A 股 `SSE Composite`）。
- 确认每个 issue 都包含 `problem` 和 `suggestion`。
