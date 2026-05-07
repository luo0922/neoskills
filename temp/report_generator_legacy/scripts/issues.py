from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def new_payload() -> dict[str, Any]:
    return {"results": {}, "issues": []}


def add_issue(
    payload: dict[str, Any],
    problem: str,
    suggestion: str,
    *,
    field: str | None = None,
) -> None:
    issue = {"problem": problem, "suggestion": suggestion}
    if field is not None:
        issue = {"field": field, **issue}
    payload["issues"].append(issue)


def write_json(path: str | Path, payload: Any) -> str:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(output)
