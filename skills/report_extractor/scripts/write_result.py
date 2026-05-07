"""
读写 result.json 文件——extractor 的最终输出结构。

文件内容就是 ExtractionResult 的 JSON 序列化形式。
"""
from __future__ import annotations

import json
from pathlib import Path

from scripts.contract import ExtractionResult, Issue


def write_result(result: ExtractionResult, output_path: str | Path) -> str:
    """把 ExtractionResult 写到 JSON 文件，返回写入路径字符串。"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return str(out)


def read_result(path: str | Path) -> ExtractionResult:
    """从 JSON 文件加载回 ExtractionResult。"""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    issues = [Issue(**i) for i in data.get("issues", [])]
    return ExtractionResult(results=data.get("results", {}), issues=issues)
