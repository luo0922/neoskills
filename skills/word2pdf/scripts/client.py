from pathlib import Path
from time import sleep
from urllib.parse import urljoin

import requests

DEFAULT_HOST = "http://convert-pdf.opendeip.ai"
WORD_EXTENSIONS = {".doc", ".docx"}
REQUEST_TIMEOUT_SECONDS = 180
POLL_INTERVAL_SECONDS = 2
MAX_STATUS_POLLS = 300


class Word2PdfError(Exception):
    pass


def validate_input_file(input_path: str | Path) -> Path:
    path = Path(input_path)
    if not path.exists():
        raise Word2PdfError(f"输入文件不存在: {path}")
    if not path.is_file():
        raise Word2PdfError(f"输入路径不是文件: {path}")
    suffix = path.suffix.lower()
    if suffix not in WORD_EXTENSIONS:
        raise Word2PdfError(f"输入文件扩展名错误: {suffix}，只支持 .doc 或 .docx")
    return path


def resolve_output_pdf(input_path: str | Path, output_path: str | Path) -> Path:
    input_file = Path(input_path)
    output = Path(output_path)
    if output.exists() and output.is_dir():
        return output / f"{input_file.stem}.pdf"
    if output.suffix.lower() == ".pdf":
        return output
    return output / f"{input_file.stem}.pdf"


def convert_word_to_pdf(input_path: str | Path, output_path: str | Path, host: str = DEFAULT_HOST) -> Path:
    input_file = validate_input_file(input_path)
    output_pdf = resolve_output_pdf(input_file, output_path)
    output_pdf.parent.mkdir(parents=True, exist_ok=True)

    task_id = _submit_task(input_file, host)
    _wait_for_task(host, task_id)
    _download_result(host, task_id, output_pdf)

    verify_pdf(output_pdf)
    return output_pdf


def _submit_task(input_file: Path, host: str) -> str:
    url = _service_url(host, "api/submit")
    with input_file.open("rb") as file_obj:
        response = requests.post(
            url,
            files={"file": (input_file.name, file_obj, "application/octet-stream")},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    if response.status_code >= 400:
        raise Word2PdfError(f"submit 失败: HTTP {response.status_code}，{_response_error(response)}")
    data = _json_response(response, "submit")
    task_id = data.get("taskId")
    if not task_id:
        raise Word2PdfError(f"submit 响应缺少 taskId: {data}")
    return str(task_id)


def _wait_for_task(host: str, task_id: str) -> None:
    url = _service_url(host, f"api/status/{task_id}")
    for _ in range(MAX_STATUS_POLLS):
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        if response.status_code >= 400:
            raise Word2PdfError(f"status 查询失败: taskId={task_id}, HTTP {response.status_code}，{_response_error(response)}")
        data = _json_response(response, "status")
        status = data.get("status")
        if status == "done":
            return
        if status == "error":
            raise Word2PdfError(f"任务转换失败: taskId={task_id}, error={data.get('error', '未知错误')}")
        sleep(POLL_INTERVAL_SECONDS)
    raise Word2PdfError(f"任务超时: taskId={task_id}, polls={MAX_STATUS_POLLS}")


def _download_result(host: str, task_id: str, output_pdf: Path) -> None:
    url = _service_url(host, f"api/result/{task_id}")
    response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    if response.status_code >= 400:
        raise Word2PdfError(f"result 下载失败: taskId={task_id}, HTTP {response.status_code}，{_response_error(response)}")
    if not response.content:
        raise Word2PdfError(f"result 返回空 PDF: taskId={task_id}, HTTP {response.status_code}")
    output_pdf.write_bytes(response.content)


def verify_pdf(output_pdf: str | Path) -> None:
    path = Path(output_pdf)
    size = path.stat().st_size if path.exists() else 0
    if not path.exists() or size <= 0:
        raise Word2PdfError(f"输出 PDF 验证失败: path={path}, size={size}")


def _service_url(host: str, path: str) -> str:
    return urljoin(host.rstrip("/") + "/", path)


def _json_response(response: requests.Response, label: str) -> dict:
    try:
        data = response.json()
    except ValueError as exc:
        raise Word2PdfError(f"{label} 响应不是 JSON: HTTP {response.status_code}，{response.text[:200]}") from exc
    if not isinstance(data, dict):
        raise Word2PdfError(f"{label} 响应不是对象: {data}")
    if data.get("error") and label != "status":
        raise Word2PdfError(f"{label} 返回错误: {data.get('error')}")
    return data


def _response_error(response: requests.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return response.text.strip() or "无错误正文"
    if isinstance(data, dict) and data.get("error"):
        return str(data["error"])
    return str(data)
