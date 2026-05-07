from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.issues import add_issue, new_payload


def _is_skill_payload(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and isinstance(value.get("results"), dict)
        and isinstance(value.get("issues"), list)
    )


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


_PATH_TYPE_ISSUES = {
    "fragment": ("fragment 路径不存在", "请确认子 skill 已生成该片段文件"),
    "image":    ("image 路径不存在",    "请确认子 skill 已生成该图片文件"),
}


def _accept_value(field: str, field_type: str, value: Any, payload: dict[str, Any]) -> bool:
    if field_type == "string":
        if isinstance(value, str):
            return True
        add_issue(payload, "string result 值必须是字符串", "请修正子 skill 输出类型", field=field)
        return False
    if field_type in _PATH_TYPE_ISSUES:
        if isinstance(value, str) and Path(value).exists():
            return True
        problem, suggestion = _PATH_TYPE_ISSUES[field_type]
        add_issue(payload, problem, suggestion, field=field)
        return False
    add_issue(payload, f"未知字段 type：{field_type}", "请修正 schema.yaml 中的 type", field=field)
    return False


def merge_child_payloads(
    schema: dict[str, dict[str, Any]],
    *child_payloads: dict[str, Any],
) -> dict[str, Any]:
    payload = new_payload()
    for child in child_payloads:
        if not _is_skill_payload(child):
            add_issue(payload, "子 skill 返回值不是 results/issues 结构", "请让子 skill 返回 {'results': {}, 'issues': []} 结构")
            continue
        payload["issues"].extend(child["issues"])
        for field, value in child["results"].items():
            if field not in schema:
                add_issue(payload, "result key 不在完整 schema 中", "请修正子 skill 输出，只返回 schema 中声明的字段", field=field)
                continue
            if field in payload["results"]:
                # 同一字段被两个子 skill 都返回了；值相同时幂等跳过，不同时才是错误。
                if payload["results"][field] != value:
                    add_issue(payload, "result key 被重复写入不同值", "请检查子 skill 分组，确保同一字段只由一个 source 负责", field=field)
                continue
            field_type = schema[field].get("type")
            if _accept_value(field, field_type, value, payload):
                payload["results"][field] = value
    return payload


def validate_required_results(
    schema: dict[str, dict[str, Any]],
    results: dict[str, Any],
) -> dict[str, Any]:
    payload = new_payload()
    payload["results"].update(results)
    for field, definition in schema.items():
        if definition.get("required", True) and _is_empty(results.get(field)):
            add_issue(payload, "required 字段缺少稳定值", "请补齐该字段后再生成正式 elements.yaml", field=field)
    return payload
