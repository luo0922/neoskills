# Word2PDF Skill 实现计划

> **给执行 agent：** 实现时必须使用 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，并按任务逐项执行。步骤使用 checkbox 记录进度。

**目标：** 新增独立 `skills/word2pdf/` Claude skill，通过 `http://convert-pdf.opendeip.ai` 把 `.doc` 和 `.docx` 转成 PDF。

**架构：** 该 skill 是 Python HTTP 客户端，不负责 Word 渲染。`scripts/cli.py` 负责参数解析和用户可见输出；`scripts/client.py` 负责输入校验、输出路径解析、远程转换和 PDF 校验。测试使用 pytest 和假 HTTP server，不调用真实转换服务。

**技术栈：** Python 3.12、`requests`、pytest、`uv`、Claude Skill `SKILL.md` 格式。

---

## 范围

本计划只覆盖 `word2pdf` 这个独立 skill，不修改 `report_generator`。

`report_generator` 后续只通过 agent/skill 边界调用 `word2pdf`，传文件路径，不 import `word2pdf` 的 Python 代码。

## 文件结构

已创建或修改：

- 修改：`pyproject.toml` — 增加 `requests` 运行时依赖。
- 新建：`skills/word2pdf/SKILL.md` — 中文短提示词。
- 新建：`skills/word2pdf/scripts/client.py` — Word 转 PDF HTTP 客户端。
- 新建：`skills/word2pdf/scripts/cli.py` — CLI 入口和可见错误输出。
- 新建：`skills/word2pdf/tests/fixtures/sample.docx` — 测试样本。
- 新建：`skills/word2pdf/tests/fixtures/sample.doc` — 测试样本。
- 新建：`skills/word2pdf/tests/fixtures/not-word.txt` — 非法扩展名样本。
- 新建：`skills/word2pdf/tests/results/.gitkeep` — 保留测试输出目录。
- 新建：`skills/word2pdf/tests/test_client.py` — client 和假 HTTP server 测试。
- 新建：`skills/word2pdf/tests/test_cli.py` — CLI 测试。
- 新建：`skills/word2pdf/tests/evals/evals.json` — skill eval prompts。

---

### 任务 1：输入校验和输出路径解析

**文件：**
- `pyproject.toml`
- `skills/word2pdf/tests/fixtures/sample.docx`
- `skills/word2pdf/tests/fixtures/sample.doc`
- `skills/word2pdf/tests/fixtures/not-word.txt`
- `skills/word2pdf/tests/results/.gitkeep`
- `skills/word2pdf/tests/test_client.py`
- `skills/word2pdf/scripts/client.py`

- [x] **步骤 1：先写失败测试**

测试覆盖：

```python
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
```

- [x] **步骤 2：确认测试先失败**

观察到的失败：缺少 `skills.word2pdf.scripts.client`。

- [x] **步骤 3：增加依赖**

`pyproject.toml` 增加：

```toml
"requests>=2.31.0",
```

- [x] **步骤 4：实现最小 client 函数**

`skills/word2pdf/scripts/client.py` 提供：

```python
DEFAULT_HOST = "http://convert-pdf.opendeip.ai"
WORD_EXTENSIONS = {".doc", ".docx"}

class Word2PdfError(Exception):
    pass

def validate_input_file(input_path: str | Path) -> Path: ...
def resolve_output_pdf(input_path: str | Path, output_path: str | Path) -> Path: ...
```

- [x] **步骤 5：确认测试通过**

输入校验和输出路径测试通过。

---

### 任务 2：远程转换流程

**文件：**
- `skills/word2pdf/scripts/client.py`
- `skills/word2pdf/tests/test_client.py`

- [x] **步骤 1：先写失败测试**

测试覆盖：

```python
def test_remote_convert_pdf_success_writes_non_empty_pdf(monkeypatch, tmp_path): ...
def test_remote_convert_pdf_failure_reports_status_and_error(monkeypatch, tmp_path): ...
def test_default_host_is_remote():
    assert is_remote_host("http://convert-pdf.opendeip.ai")
```

HTTP 行为用假 server 覆盖，不调用真实转换服务。

- [x] **步骤 2：确认测试先失败**

观察到的失败：缺少 `convert_word_to_pdf`，之后缺少 `is_remote_host`。

- [x] **步骤 3：实现远程转换**

实现函数：

```python
def convert_word_to_pdf(input_path: str | Path, output_path: str | Path, host: str = DEFAULT_HOST) -> Path: ...
def is_remote_host(host: str) -> bool: ...
def _convert_remote(input_file: Path, output_pdf: Path, host: str) -> None: ...
def verify_pdf(output_pdf: str | Path) -> None: ...
```

- [x] **步骤 4：确认远程转换测试通过**

远程成功、远程失败和默认 host 判定测试通过。

---

### 任务 3：CLI 和可见错误

**文件：**
- `skills/word2pdf/scripts/cli.py`
- `skills/word2pdf/tests/test_cli.py`

- [x] **步骤 1：先写失败测试**

测试覆盖：

```python
def test_cli_uses_convert_pdf_host_by_default(): ...
def test_cli_missing_input_returns_nonzero_and_visible_error(capsys): ...
def test_cli_invalid_extension_returns_nonzero_and_visible_error(capsys, tmp_path): ...
def test_cli_subprocess_stderr_is_utf8_decodable(tmp_path): ...
```

- [x] **步骤 2：确认测试先失败**

观察到的失败：缺少 `skills.word2pdf.scripts.cli`。

- [x] **步骤 3：实现 CLI**

实现函数：

```python
def build_parser() -> argparse.ArgumentParser: ...
def main(argv: list[str] | None = None) -> int: ...
```

CLI 在 Python 支持 `reconfigure` 时，把 stdout 和 stderr 固定为 UTF-8，避免 Windows 下中文错误输出变成乱码。

- [x] **步骤 4：确认 CLI 测试通过**

CLI 测试通过。

---

### 任务 4：中文 SKILL.md 和 eval prompts

**文件：**
- `skills/word2pdf/SKILL.md`
- `skills/word2pdf/tests/evals/evals.json`

- [x] **步骤 1：写中文短提示词**

`SKILL.md` 说明：

- 需要把 `.doc` 或 `.docx` 转成 PDF 时使用本 skill。
- host 是 `http://convert-pdf.opendeip.ai`。
- 命令是 `uv run python scripts/cli.py convert --input-docx input.docx --output-pdf output.pdf`。
- 可用 `-o` 指定输出文件或目录。
- 失败时必须返回 LLM 能看到的信息，并用非 0 退出码结束。

- [x] **步骤 2：写 eval prompts**

Eval prompts 覆盖：

- Word 文件转指定 PDF 路径。
- Word 文件转输出目录下的同名 PDF。
- `report_generator` 通过 skill 边界调用，不 import Python 代码。

---

### 任务 5：验证和合并

**文件：**
- `skills/word2pdf/scripts/client.py`
- `skills/word2pdf/scripts/cli.py`
- `skills/word2pdf/SKILL.md`

- [x] **步骤 1：运行全部 word2pdf 测试**

命令：

```bash
"C:/_code/neoskills/.venv/Scripts/python.exe" -m pytest skills/word2pdf/tests -v
```

观察结果：

```text
13 passed in 3.07s
```

- [x] **步骤 2：检查 word2pdf 文件没有本地服务 host 字符串**

观察结果：`skills/word2pdf` 中没有本地服务 host 字符串。

- [x] **步骤 3：合并到 main**

功能分支已 fast-forward 合并到 `main`。

提交：

```text
e2d7868 新增 word2pdf skill
```

---

## 最终状态

- Skill 路径：`skills/word2pdf/`
- CLI 用法：

```bash
uv run python skills/word2pdf/scripts/cli.py convert --input-docx final.docx --output-pdf final.pdf
```

- 输出目录用法：

```bash
uv run python skills/word2pdf/scripts/cli.py convert --input-docx final.docx -o out/
```

- Host：`http://convert-pdf.opendeip.ai`
- `report_generator` 后续应通过 agent/skill 边界调用本 skill，传输入 Word 路径和输出 PDF 路径，不 import `word2pdf` Python 代码。

## 自检

- 无占位内容。
- 文档使用中文。
- 文档符合最终要求：`word2pdf` 文档和 skill 文件不再暴露本地服务 host。
- 文档记录的是已验证结果，不是过时计划。
