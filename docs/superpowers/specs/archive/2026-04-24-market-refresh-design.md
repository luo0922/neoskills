# market_refresh 重做设计

## 背景

`market_refresh` 负责处理 `source: market_data` 字段。它接收字段子集、`ticker`、历史推荐数据和输出目录，返回可以直接交给上游汇总的 `results/issues`。

本次重做从零实现。旧 `skills/report_maker/scripts` 只能作为需求理解参考；新代码不得 import、复制或迁移旧实现。

## 目标

- 新 skill 放在 `skills/market_refresh/`。
- `market_refresh` 只处理 `source: market_data` 字段。
- 文本字段写入最终展示字符串。
- `type: image` 字段写入图片路径。
- 不能稳定生成的字段写入 `issues`。
- 运行时默认用 `yfinance` 获取行情。
- 单元测试用 fake provider 和 fixture，不访问真实网络。

## 不做

- 不读取完整 schema。
- 不判断 report 流程继续、重试或终止。
- 不渲染模板。
- 不生成 Word 或 PDF。
- 不调用 `neolyst`。
- 不跨 skill import Python 代码。
- 不复用 `report_maker` 旧脚本。

## 目录

```text
skills/market_refresh/
├── SKILL.md
├── scripts/
│   ├── __init__.py
│   ├── cli.py
│   ├── contract.py
│   ├── formatting.py
│   ├── market_data.py
│   ├── refresh.py
│   └── charts.py
└── tests/
    ├── conftest.py
    ├── test_contract.py
    ├── test_formatting.py
    ├── test_refresh.py
    └── test_charts.py
```

`skills/market_refresh/` 使用项目文档中的概念名。`SKILL.md` 的触发描述同时包含 `market_refresh` 和 `market-refresh`，便于不同调用习惯触发。

## 输入

脚本层 API 接收下面的数据：

- `schema_fields`：已经由上游过滤出的 `source: market_data` 子集。
- `ticker`：证券代码。
- `history_recommendations`：历史推荐数据列表。
- `output_dir`：图表输出目录。
- `provider`：行情 provider，默认是 `yfinance` provider。

CLI 接收等价参数，用于黑盒测试和上游调用。

## 输出

输出结构固定为：

```json
{
  "results": {},
  "issues": []
}
```

`results` 只包含已完成字段。`issues` 每项必须包含 `problem` 和 `suggestion`；字段级问题必须包含 `field`。

## 数据模型

内部使用三个简单数据结构：

- `MarketSnapshot`：当前价、当前价日期、市值、发行股数、一年高点、一年低点。
- `PriceSeries`：日期、收盘价、成交量。
- `RecommendationPoint`：发布日期、评级、发布日价格、目标价。

这些结构只存在于 `market_refresh` 内部，不作为跨 skill 契约。

## 行情获取

默认 provider 使用 `yfinance`。

`ticker` 规范化规则：

- 已包含 `.` 或以 `^` 开头时保持原样。
- 4 位纯数字转换为 `<ticker>.HK`。
- 以空格加 `US` 结尾时去掉 `US`，例如 `VRT US` 转为 `VRT`。
- 其他输入去掉首尾空白后直接交给 provider。

Provider 负责返回：

- 当前市场快照。
- 股票近一年历史行情。
- 恒生指数近一年历史行情，基准代码固定为 `^HSI`。
- 推荐图所需的股票历史行情。

Provider 失败、返回空数据或缺少必要列时，调用层把对应字段写入 `issues`。

## 字段生成

字段处理只按 `type` 和字段属性分派，不读取 schema 外字段。

已知文本字段按设计文档映射：

- `report_date` 使用本次市场日期。
- `current_price` 使用当前市场快照。
- `current_price_date` 使用当前市场快照日期。
- `market_cap` 使用当前市场快照。
- `shares_in_issue` 使用当前市场快照。
- `one_year_high` 使用当前市场快照。
- `one_year_low` 使用当前市场快照。

未知 `type: string` 字段写入 issue，不猜测值。

`type: image` 字段只支持：

- `relative_chart`
- `recommendation_chart`

未知图片字段写入 issue。

## 格式

格式以 schema `example` 为准。

- 价格类字段默认保留 2 位小数。
- 市值字段默认输出 `bn`，保留 2 位小数。
- 股数字段默认输出 `mn`，保留 2 位小数。
- 日期字段根据 `example` 选择格式。`21 Oct 2025` 使用英文月份；`2026 年 01 月 15 日` 使用中文年月日。

格式函数不访问网络，不读文件，必须可独立测试。

## 图表

`relative_chart` 比较股票和恒生指数的相对收益，起点固定为 100。成功时输出 `relative_chart.png`。

`recommendation_chart` 展示股票价格、评级、目标价和当前价。历史推荐数据缺失时写 issue，不生成空图。成功时输出 `recommendation_chart.png`。

图表函数只接收已清洗的数据和输出路径，不直接调用 `yfinance`。

## 错误处理

`market_refresh` 不抛出业务异常给上游。字段级失败写入 `issues`，已生成字段保留在 `results`。

整次运行无法继续的情况也写入 `issues`，例如：

- `ticker` 为空。
- 输出目录不可写。
- 默认 provider 初始化失败。

## 测试

先按 TDD 写失败测试，再写实现。

定向测试覆盖：

- schema 子集过滤和返回契约。
- ticker 规范化。
- 价格、单位和日期格式。
- 快照字段成功写入 `results`。
- 单字段缺失写入 `issues`。
- 无效 ticker 写入运行级 issue。
- `relative_chart` 生成图片路径。
- `recommendation_chart` 在历史推荐缺失时写 issue。
- CLI 输出合法 JSON。

测试文件、fixture 和结果文件只放在 `skills/market_refresh/tests/`。

## 验证

完成实现前必须新跑：

- `uv run pytest skills/market_refresh/tests`
- skill 结构校验脚本

如果全仓库测试因既有无关模块失败，只记录失败命令和失败模块，不把它计入本任务失败。
