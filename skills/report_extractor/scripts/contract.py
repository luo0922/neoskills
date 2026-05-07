"""
extractor 的输出数据类，符合 skill_overview.md "报告字段处理 skill 返回内容规则"。

results: 已确认可直接使用的字段值
issues:  需要调用方处理的事项（错误、需要确认的项）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Issue:
    problem: str
    suggestion: str
    field: str | None = None  # 整次运行级问题可不写 field

    def to_dict(self) -> dict:
        d = {"problem": self.problem, "suggestion": self.suggestion}
        if self.field is not None:
            d["field"] = self.field
        return d


@dataclass
class ExtractionResult:
    results: dict[str, Any] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "results": dict(self.results),
            "issues": [i.to_dict() for i in self.issues],
        }
