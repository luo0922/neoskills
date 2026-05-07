from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from scripts.client import (
    Word2PdfError,
    convert_word_to_pdf,
    resolve_output_pdf,
    validate_input_file,
)

FIXTURES = Path(__file__).parent / "fixtures"
PDF_BYTES = b"%PDF-1.4\n% fake pdf\n"


def test_missing_input_file_reports_path():
    missing = FIXTURES / "missing.docx"

    with pytest.raises(Word2PdfError) as exc_info:
        validate_input_file(missing)

    assert str(missing) in str(exc_info.value)
    assert "不存在" in str(exc_info.value)


def test_invalid_input_extension_reports_extension():
    invalid = FIXTURES / "not-word.txt"

    with pytest.raises(Word2PdfError) as exc_info:
        validate_input_file(invalid)

    assert ".txt" in str(exc_info.value)
    assert ".doc" in str(exc_info.value)
    assert ".docx" in str(exc_info.value)


def test_output_directory_generates_same_name_pdf(tmp_path):
    input_docx = FIXTURES / "sample.docx"

    output_pdf = resolve_output_pdf(input_docx, tmp_path)

    assert output_pdf == tmp_path / "sample.pdf"


class FakeWord2PdfServer:
    def __init__(self, handler_cls):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    @property
    def host(self):
        host, port = self.server.server_address
        return f"http://{host}:{port}"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class LocalSuccessHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/api/submit":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"taskId":"task-123"}')

    def do_GET(self):
        if self.path == "/api/status/task-123":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"done"}')
            return
        if self.path == "/api/result/task-123":
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.end_headers()
            self.wfile.write(PDF_BYTES)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        return


class LocalStatusErrorHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"taskId":"task-error"}')

    def do_GET(self):
        if self.path == "/api/status/task-error":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"error","error":"conversion failed"}')
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        return


class LocalResultFailureHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"taskId":"task-result-failure"}')

    def do_GET(self):
        if self.path == "/api/status/task-result-failure":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"done"}')
            return
        if self.path == "/api/result/task-result-failure":
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":"download failed"}')
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        return


def test_local_submit_status_result_success(tmp_path):
    input_docx = FIXTURES / "sample.docx"
    output_pdf = tmp_path / "local.pdf"

    with FakeWord2PdfServer(LocalSuccessHandler) as server:
        result = convert_word_to_pdf(input_docx, output_pdf, host=server.host)

    assert result == output_pdf
    assert output_pdf.exists()
    assert output_pdf.read_bytes() == PDF_BYTES


def test_local_status_error_reports_task_id_and_error(tmp_path):
    input_docx = FIXTURES / "sample.docx"
    output_pdf = tmp_path / "local.pdf"

    with FakeWord2PdfServer(LocalStatusErrorHandler) as server:
        with pytest.raises(Word2PdfError) as exc_info:
            convert_word_to_pdf(input_docx, output_pdf, host=server.host)

    message = str(exc_info.value)
    assert "task-error" in message
    assert "conversion failed" in message


def test_local_result_download_failure_reports_task_id_and_status(tmp_path):
    input_docx = FIXTURES / "sample.docx"
    output_pdf = tmp_path / "local.pdf"

    with FakeWord2PdfServer(LocalResultFailureHandler) as server:
        with pytest.raises(Word2PdfError) as exc_info:
            convert_word_to_pdf(input_docx, output_pdf, host=server.host)

    message = str(exc_info.value)
    assert "task-result-failure" in message
    assert "503" in message
    assert "download failed" in message
