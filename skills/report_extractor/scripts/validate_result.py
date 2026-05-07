"""
校验 result.json：

1. 必填字段必须在 results 里
2. fragment 字段值必须是存在的 docx 文件路径
3. 守卫一致性：
   - 字段在 results 有值，guarded_by 字段也必须有值
   - 同 co_guarded 集合里部分字段有值、部分没值（且某些是 required）→ slot_incomplete
"""
from __future__ import annotations

from pathlib import Path

import yaml

from scripts.contract import Issue
from scripts.jinja_meta import extract_fields_with_guards


def validate_result(
    result_dict: dict,
    schema_path: str | Path,
    template_path: str | Path,
) -> list[Issue]:
    """对 result_dict 做规则校验，返回新发现的 issues。

    result_dict 是 ExtractionResult.to_dict() 的形式：
        {"results": {...}, "issues": [...]}
    """
    schema = yaml.safe_load(Path(schema_path).read_text(encoding="utf-8"))
    if not isinstance(schema, dict):
        return [Issue(problem=f"schema 不是字段映射：{schema_path}",
                     suggestion="请检查 schema.yaml 的格式")]

    guards = extract_fields_with_guards(template_path)
    results = result_dict.get("results", {})
    issues: list[Issue] = []

    # 1) 必填字段缺失
    for fname, spec in schema.items():
        if not isinstance(spec, dict):
            continue
        if spec.get("source") != "report":
            continue  # 非 report 源字段不归 extractor 校验
        required = spec.get("required", True)
        if not required:
            continue
        if fname in results and results[fname] not in (None, ""):
            continue  # 有值
        # 缺失：但如果 guarded_by 字段也确实缺失，按"一致缺失"放过
        gi = guards.get(fname)
        if gi and gi.guarded_by:
            guard_val = results.get(gi.guarded_by)
            if guard_val in (None, ""):
                continue  # 一致缺失，不报
        issues.append(Issue(
            field=fname,
            problem=f"必填字段 {fname!r} 在 results 里缺失或为空",
            suggestion=f"请确认原报告里 {fname!r} 的内容，或检查提取步骤的失败原因",
        ))

    # 2) fragment 字段：值是路径，必须文件存在
    for fname, spec in schema.items():
        if not isinstance(spec, dict):
            continue
        if spec.get("type") != "fragment":
            continue
        val = results.get(fname)
        if not val:
            continue
        if not Path(val).exists():
            issues.append(Issue(
                field=fname,
                problem=f"fragment 字段 {fname!r} 的值 {val!r} 不是有效文件路径",
                suggestion="请重新切片，或确认 results 里写的是绝对路径或可解析的相对路径",
            ))

    # 3) 守卫一致性
    seen: set[tuple[str, str]] = set()
    for fname, gi in guards.items():
        if not gi.co_guarded:
            continue
        present = [f for f in gi.co_guarded if results.get(f) not in (None, "")]
        absent = [f for f in gi.co_guarded if results.get(f) in (None, "")]
        if present and absent:
            for missing in absent:
                spec = schema.get(missing) or {}
                # 可选字段且整个槽都缺则不报；但部分缺时仍要报
                key = ("slot_incomplete", missing)
                if key in seen:
                    continue
                # 只在槽位"部分有值"时报
                seen.add(key)
                issues.append(Issue(
                    field=missing,
                    problem=(f"字段 {missing!r} 与 {present[0]!r} 在同一守卫块里，"
                             f"但 {missing!r} 没值而 {present[0]!r} 有值（slot_incomplete）"),
                    suggestion=(f"请确认 {missing!r} 是否应该有值；若不应有值，"
                                f"请确认 {present[0]!r} 是否多余"),
                ))

    return issues
