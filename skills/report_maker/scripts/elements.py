from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from scripts.issues import new_payload, write_json


def finalize_elements(
    schema: dict[str, dict[str, Any]],
    results: dict[str, Any],
    issues: list[dict[str, Any]],
    run_dir: str | Path,
) -> dict[str, Any]:
    payload = new_payload()
    if issues:
        payload["issues"].extend(issues)
        return payload

    elements = {field: results.get(field, "") for field in schema}
    output = Path(run_dir) / "elements.yaml"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(yaml.safe_dump(elements, allow_unicode=True, sort_keys=False), encoding="utf-8")
    payload["results"]["elements_yaml"] = str(output)
    return payload


def write_stop_files(
    run_dir: str | Path,
    report_extractor_payload: dict[str, Any],
    market_refresh_payload: dict[str, Any],
    issues: list[dict[str, Any]],
) -> dict[str, str]:
    root = Path(run_dir)
    return {
        "report_extractor_result": write_json(root / "report_extractor_result.json", report_extractor_payload),
        "market_refresh_result": write_json(root / "market_refresh_result.json", market_refresh_payload),
        "issues": write_json(root / "issues.json", issues),
    }
