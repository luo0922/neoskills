# market_refresh

## 1. 定位

`market_refresh` 负责处理 `source: market_data`。

它根据本次运行的市场快照生成价格类字段和图表字段，返回可以直接写入模板的最终值。

## 2. 输入

- `source: market_data` 子集 schema
- `ticker`
- 历史推荐数据

它不读取完整 schema，也不负责判断流程是否继续。

## 3. 输出

统一返回值契约以 [skill_overview.md](/C:/_code/neoskills/docs/project/skill_overview.md) 为准。

`market_refresh` 的返回值示意：

```json
{
  "results": {
    "report_date": "21 Oct 2025",
    "current_price": "60.40",
    "current_price_date": "2026 年 01 月 15 日",
    "market_cap": "22.11bn",
    "shares_in_issue": "365.99mn",
    "one_year_high": "73.40",
    "one_year_low": "20.50",
    "data_source": "Yahoo Finance",
    "relative_chart": "C:/work/run_01/relative_chart.png",
    "recommendation_chart": "C:/work/run_01/recommendation_chart.png"
  },
  "issues": [
    {
      "field": "relative_chart",
      "problem": "历史行情数据不足，无法生成相对收益图",
      "suggestion": "请确认 ticker 和行情时间范围，或允许跳过该图表"
    }
  ]
}
```

输出约束：

- `results` 只包含 `source: market_data` 中已经生成完成的字段。
- 文本字段在 `results` 中写入最终展示值。
- `type: image` 字段在 `results` 中写入图片文件路径。
- 不能稳定生成的字段直接写入 `issues`。

## 4. 字段来源

| 字段 | 数据来源 |
|------|----------|
| `report_date` | 本次运行使用的市场日期 |
| `current_price` | 市场快照 |
| `current_price_date` | 市场快照 |
| `market_cap` | 市场快照 |
| `shares_in_issue` | 市场快照 |
| `one_year_high` | 市场快照 |
| `one_year_low` | 市场快照 |
| `data_source` | 行情数据提供方；默认填写 `Yahoo Finance` |
| `relative_chart` | 市场快照 + 基准指数历史数据（基准按 `ticker` 所属市场选择） |
| `recommendation_chart` | 市场快照 + 历史推荐数据（字段：`date` / `rating` / `price` / `target`） |

## 5. schema 的用法

`market_refresh` 只读取 `source: market_data` 的字段。

它会使用以下 schema 属性：

- `type`：决定字段按文本字段处理，还是按 `image` 处理
- `description`：帮助理解字段含义
- `example`：帮助对齐输出格式

本文件只定义 `string` 和 `image` 的处理。

## 6. 格式规则

- 价格字段输出字符串，格式与 schema 的 `example` 对齐
- 市值和股数字段输出带单位的字符串，格式与 schema 的 `example` 对齐
- 日期字段输出字符串，格式与 schema 的 `example` 对齐
- `data_source` 输出行情数据提供方名称；使用默认 yfinance provider 时，固定输出 `Yahoo Finance`
- 图表字段输出图片文件路径

## 7. 图表规则

### 7.1 `relative_chart`

- 比较股票与基准指数的相对收益。
- 基准指数按 `ticker` 所属市场选择：
  - 美股：S&P 500
  - 港股：恒生指数
  - A 股：上证指数
- 起点固定为 100。
- 时间范围：最近 1 年。
- 输出双面板图：上面板为相对收益曲线（股票 + 基准指数），下面板为成交量。
- 顶部居中图例文字使用 `Price Return` 和基准指数名（`S&P 500` / `Hang Seng Index` / `SSE Composite`）。

### 7.2 `recommendation_chart`

- 时间范围：最近 3 年。
- 标题格式：`{longName} - {ticker_display}`。
  - `longName` 来自 yfinance `Ticker.info`；缺失时回退到 `ticker_display`。
  - `ticker_display` 为去掉 yfinance 后缀的展示形式，例如 `3393.HK → 3393 HK`、`BE → BE US`。
- 主曲线为股票收盘价。
- 历史推荐数据每条记录使用以下字段：
  - `date`：`YYYY-MM-DD`
  - `rating`：评级文字
  - `price`：推荐时的现价
  - `target`：目标价
- 每条推荐在图上同时展示：评级日期处的垂直标记、序号、目标价水平线段。
- 图下方按顺序列出推荐文字摘要（日期、评级、`price`、`target`）。

## 8. 工作内容

1. 读取 `market_data` 子集 schema。
2. 基于 `ticker` 获取本次运行需要的市场快照。
3. 读取历史推荐数据。
4. 生成文本字段。
5. 生成图片字段。
6. 返回最终可渲染值和需要上游处理的事项。

## 9. 常见 `issues`

- `ticker` 无效或不属于已知市场（无法选择基准指数）
- 市场数据拉取失败
- 基准指数行情拉取失败
- 历史推荐数据缺失
- 历史行情数据不足，无法生成图表

## 10. 不负责

- 原始报告字段提取
- 报告类型判断
- 模板渲染
- 最终 Word / PDF 输出
- draft 保存与提交

## 11. 设计边界

- `market_refresh` 负责生成当前市场快照，不负责解释原始报告内容。
- 它的产物是最终字段值和需要上游处理的事项，不是流程日志。

## 12. 参考文档

- [skill_overview.md](/C:/_code/neoskills/docs/project/skill_overview.md)：定义整条 report 链路的共享边界，以及子 skill 的统一返回值契约。
- [skill_report_generator.md](/C:/_code/neoskills/docs/project/skill_report_generator.md)：定义 `market_refresh` 的上游调用方式、输入上下文和 `issues` 的消费方式。
