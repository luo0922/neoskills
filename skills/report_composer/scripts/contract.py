"""
Read schema.yaml and elements.yaml, validate them, and produce a CompositionContract
that compose.py can render against.

A composition contract has:
  field_types        : field_name → "string" | "fragment" | "image"
  required_values    : fields with a non-empty value, declared as required (or required-allow_empty)
  optional_values    : fields without a value (None) or optional fields

Schema validation rules:
- Every elements.yaml key must exist in schema.yaml
- Required fields must have a value unless allow_empty: true
- type must be one of string / fragment / image
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

VALID_FIELD_TYPES = {"string", "fragment", "image"}


class DuplicateFieldLoader(yaml.SafeLoader):
    source_label = "YAML"


@dataclass(frozen=True)
class CompositionContract:
    field_types: dict[str, str]
    required_values: dict[str, Any]
    optional_values: dict[str, Any | None]

    @property
    def values(self) -> dict[str, Any | None]:
        return {**self.required_values, **self.optional_values}


def _construct_mapping_without_duplicates(loader, node):
    """Reject YAML mappings with duplicate keys — they almost always mean a typo or merge bug."""
    explicit_keys: dict[Any, None] = {}
    for key_node, _ in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            continue
        key = loader.construct_object(key_node)
        try:
            is_duplicate = key in explicit_keys
        except TypeError as exc:
            raise ValueError(f"{loader.source_label} YAML key 无效：{key!r}。字段 key 必须可哈希。") from exc
        if is_duplicate:
            raise ValueError(f"{loader.source_label} 字段 {key!r} 重复。请删掉重复 field。")
        explicit_keys[key] = None

    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        try:
            mapping[key] = loader.construct_object(value_node)
        except TypeError as exc:
            raise ValueError(f"{loader.source_label} YAML key 无效：{key!r}。字段 key 必须可哈希。") from exc
    return mapping


DuplicateFieldLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping_without_duplicates,
)


def _load_yaml_without_duplicates(text: str, label: str) -> Any:
    class LabelledLoader(DuplicateFieldLoader):
        source_label = label

    return yaml.load(text, Loader=LabelledLoader)


def _read_yaml_mapping(path: Path, label: str) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"{label} 不存在：{path}。请传入可读取的 YAML 文件。")
    try:
        data = _load_yaml_without_duplicates(path.read_text(encoding="utf-8"), label)
    except yaml.YAMLError as exc:
        raise ValueError(f"{label} 无法解析：{path}。请检查 YAML 格式。") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{label} 必须是字段映射。请检查 {path}。")
    return data


def _validate_field_names(fields: dict[str, Any], label: str) -> None:
    for field_name in fields:
        if not isinstance(field_name, str) or field_name.strip() == "":
            raise ValueError(f"{label} field 必须是非空字符串。请检查字段名：{field_name!r}。")


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _bool_option(field_name: str, spec: dict[str, Any], option_name: str, default: bool) -> bool:
    if option_name not in spec:
        return default
    value = spec[option_name]
    if isinstance(value, bool):
        return value
    raise ValueError(f"{field_name} 的 {option_name} 必须是 bool。请改成 true 或 false。")


def _field_type(field_name: str, spec: Any) -> str:
    if not isinstance(spec, dict):
        raise ValueError(f"{field_name} 的 schema 必须是映射。请补 type。")
    field_type = spec.get("type")
    if field_type not in VALID_FIELD_TYPES:
        allowed = "、".join(sorted(VALID_FIELD_TYPES))
        raise ValueError(f"{field_name} 的 type 无效：{field_type!r}。只能是 {allowed}。")
    return str(field_type)


def load_composition_inputs(schema_path: str | Path, elements_path: str | Path) -> CompositionContract:
    schema = _read_yaml_mapping(Path(schema_path), "schema.yaml")
    elements = _read_yaml_mapping(Path(elements_path), "elements.yaml")
    _validate_field_names(schema, "schema")
    _validate_field_names(elements, "elements")

    field_types = {name: _field_type(name, spec) for name, spec in schema.items()}

    extra_fields = sorted(set(elements) - set(schema))
    if extra_fields:
        joined = ", ".join(extra_fields)
        raise ValueError(f"{joined} 是 schema 外字段。请删掉 elements.yaml 中未声明的字段。")

    required_values: dict[str, Any] = {}
    optional_values: dict[str, Any | None] = {}
    for field_name, spec in schema.items():
        required = _bool_option(field_name, spec, "required", True)
        allow_empty = _bool_option(field_name, spec, "allow_empty", False)
        value = elements.get(field_name)
        if field_name not in elements:
            if required:
                raise ValueError(f"{field_name} 缺失。这是 required 字段，请在 elements.yaml 中提供有效值。")
            optional_values[field_name] = None
            continue
        if _is_empty(value):
            if required:
                if allow_empty:
                    required_values[field_name] = value
                    continue
                raise ValueError(f"{field_name} 为空。这是 required 字段，请在 elements.yaml 中提供有效值。")
            optional_values[field_name] = None
            continue
        if required:
            required_values[field_name] = value
        else:
            optional_values[field_name] = value

    return CompositionContract(
        field_types=field_types,
        required_values=required_values,
        optional_values=optional_values,
    )
