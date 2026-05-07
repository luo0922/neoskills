# 提取工作流

调用方按下面步骤跑，每个字段的层级降级有清楚边界。

## 总流程

```
1. scan-template <template>
   → 拿到所有字段的 placeholder 位置 + 守卫关系

2. 对每个 source: report 字段：
   2a. 模板里有 placeholder 吗？
       否 → 跳过（字段不在本模板）
       是 → 进 2b
   2b. type=string：
       L1: read-cell 取 cell 文本（如果 placeholder 在 cell）
           → 文本就是字段值 → 直接进 results
           → 文本含多字段 → LLM 按 schema.prompt 拆出本字段值 → 进 results
       L3: cell 不存在或 placeholder 在 body 段，调用 LLM
           用 inspect-docx 全局扫 + schema.prompt → 进 results 或 issues
   2c. type=fragment：
       L1: slice 直接尝试已知锚点（schema.prompt 提示 + scan-template 提示）
           → 成功 → results.field = out_path
           → 失败带 diagnosis → 进 L3
       L3: LLM 看 inspect-docx 重新选锚点 → 重 slice
           → 成功 → 进 results
           → 仍失败 → 进 issues

3. validate-fragment 每个 fragment 文件

4. write-result 写出 result.json

5. validate-result 校验 result.json 和模板的一致性
```

## L1 vs L3 边界

- **L1**：锚点已知或可通过 schema.prompt 直接得出 → CLI 可独立完成
- **L3**：锚点不在 schema.prompt 描述中（分析师改了结构），需要 LLM 全局看 docx 重选锚点

L1 失败时 `slice` 返回的 `diagnosis` 字段告诉 LLM 失败原因和已用锚点，LLM 据此调整重试。

## scan-template 输出片段

```json
{
  "fields": {
    "body": {
      "guarded_by": null,
      "co_guarded": [],
      "placeholders": [
        {"body_index": 4, "cell_path": null,
         "neighbor_before": "...", "neighbor_after": "..."}
      ]
    },
    "abstract": {
      "guarded_by": null,
      "co_guarded": [],
      "placeholders": [
        {"body_index": null, "cell_path": [[0, 8, 1]], ...}
      ]
    },
    "a1_en": {
      "guarded_by": "a1_cn",
      "co_guarded": ["a1_cn", "a1_en", "a1_email", "a1_sfc"],
      "placeholders": [...]
    }
  }
}
```

## 守卫与槽位

模板里 `{% if a1_cn %}{{a1_cn}}{{a1_en}}{% endif %}` 表示：
- `a1_en` 被 `a1_cn` 守卫——`a1_cn` 没值时整块不渲染
- 所以 results 里 `a1_cn` 缺失时不必填 `a1_en`
- 但 `a1_cn` 有值时，`a1_en` 缺失会被 validate-result 报 `slot_incomplete`

槽位填法：分析师 1（a1_*）必填；分析师 2-5 可选，按"整组要么全填要么全缺"原则。

## fragment 字段切片提示

模板每个 fragment 字段在 `schema.prompt` 里写明：
- 容器：节容器还是 cell 容器
- 锚点候选：`outer_before` / `outer_after` 的典型文字
- 边缘剥离：`inner_before` / `inner_after` 的典型文字（如 "APPENDIX 1"、"Summary"）

调用方先按 schema.prompt 直接喂给 slice。失败时看 diagnosis 决定重试策略。

### cell 容器 fragment 的 L1 切片

当 scan-template 输出的 `cell_path` 非 null 且 schema.prompt 标注为 cell 容器时，L1 切片步骤：

1. 将 scan-template 返回的 `cell_path`（如 `[[0, 8, 1]]`）写入临时 JSON 文件
2. 调用 `slice <report.docx> --out <fragments_dir>/<field>.docx --cell-path-json <cellpath.json>`，按需加 `--inner-before`
3. 成功 → `results.field = out_path`；失败 → 进 L3

示例（abstract 字段，cell_path = `[[0, 8, 1]]`）：
```bash
echo '[[0, 8, 1]]' > /tmp/abstract_cellpath.json
uv run python scripts/cli.py slice <report.docx> \
  --out <fragments_dir>/abstract.docx \
  --cell-path-json /tmp/abstract_cellpath.json
```

## 验证步骤

`validate-result` 只检查机器规则，不替代人工 review：

- 必填字段在 `results` 是否有值
- fragment 字段路径是否真存在
- 守卫一致性：同守卫块内字段全有或全无；部分缺失时报 issue

报告内容质量（拆分对不对、英文摘要选段对不对）需要外部 review。
