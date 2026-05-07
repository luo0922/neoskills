# 评级变动

本文件定义评级变动的计算逻辑和枚举表。report_maker 步骤 12a 使用此规则生成 `rating_change` 值，最终写入 elements.yaml 并渲染到页眉。

## 上一次评级获取

1. 从步骤 9 的 `coverage-list-history` 结果中，按 `published_at` 降序取第一条。
2. 过滤掉 `rating` 为 `NON_RATED` 或空的记录。
3. 无可用记录时，上一次评级为"无"。

## 评级枚举

| 代码 | 中文 | 英文 |
|------|------|------|
| OUTPERFORM | 优于大市 | OUTPERFORM |
| NEUTRAL | 中性 | NEUTRAL |
| UNDERPERFORM | 弱于大市 | UNDERPERFORM |
| NON_RATED | 无评级 | Non-rating |

## 变动矩阵

| 上一次评级 | 本次评级 | rating_change（中文） | rating_change（英文） |
|-----------|---------|----------------------|----------------------|
| 无 | OUTPERFORM | 首次覆盖优于大市 | Initiate with OUTPERFORM |
| 无 | NEUTRAL | 首次覆盖维持中性 | Initiate with NEUTRAL |
| 无 | UNDERPERFORM | 首次覆盖弱于大市 | Initiate with UNDERPERFORM |
| OUTPERFORM | OUTPERFORM | 维持优于大市 | Maintain OP |
| OUTPERFORM | NEUTRAL | 下调至中性 | DG to NEUTRAL |
| OUTPERFORM | UNDERPERFORM | 下调至弱于大市 | DG to UP |
| NEUTRAL | OUTPERFORM | 上调至优于大市 | UG to OP |
| NEUTRAL | NEUTRAL | 维持中性 | Maintain NEUTRAL |
| NEUTRAL | UNDERPERFORM | 下调至弱于大市 | DG to UP |
| UNDERPERFORM | OUTPERFORM | 上调至优于大市 | UG to OP |
| UNDERPERFORM | NEUTRAL | 上调至中性 | UG to NEUTRAL |
| UNDERPERFORM | UNDERPERFORM | 维持弱于大市 | Maintain UP |
| 任意 | NON_RATED | 无评级 | Non-rating |
