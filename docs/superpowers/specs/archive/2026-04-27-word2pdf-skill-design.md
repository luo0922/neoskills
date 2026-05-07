# word2pdf skill 设计

## 背景

`temp/word2pdf` 里原有 Node CLI。它不是本机转换器，而是 Word 转 PDF HTTP 服务的客户端。

新实现已迁移为独立 Claude skill，路径为 `skills/word2pdf/`。它使用 Python 和 `requests`，不依赖 Node 或 npm。

## 目标

`word2pdf` skill 负责通过 `http://convert-pdf.opendeip.ai` 把 `.doc` 或 `.docx` 文件转成 PDF。

成功标准：

- CLI 默认使用 `http://convert-pdf.opendeip.ai`。
- CLI 能上传 Word 文件并保存返回的 PDF。
- 输出路径可以是 PDF 文件，也可以是目录。
- 输出是目录时，生成与输入同名的 `.pdf`。
- 成功后确认 PDF 文件存在且非空。
- 失败时输出 LLM 能看到的错误信息，并用非 0 退出码结束。
- 测试不访问真实转换服务。

## 目录

```text
skills/word2pdf/
  SKILL.md
  scripts/
    cli.py
    client.py
  tests/
    evals/
    fixtures/
    results/
    test_cli.py
    test_client.py
```

## SKILL.md

`SKILL.md` 用中文，保持简短。它只写运行时指令，不写开发过程。

它说明：

- 什么时候使用本 skill。
- 输入是 Word 文件和输出 PDF 路径，或输出目录。
- host 是 `http://convert-pdf.opendeip.ai`。
- 命令用法。
- 失败时必须返回 LLM 能看到的信息。

## CLI 契约

主命令：

```bash
uv run python skills/word2pdf/scripts/cli.py convert --input-docx final.docx --output-pdf final.pdf
```

输出目录：

```bash
uv run python skills/word2pdf/scripts/cli.py convert --input-docx final.docx -o out/
```

规则：

- `--input-docx` 是输入 Word 文件路径。`.doc` 和 `.docx` 都允许。
- `--output-pdf` 是输出 PDF 文件路径。
- `-o` 可指向 PDF 文件或目录。
- 如果输出是目录，生成 `<输入文件名去扩展名>.pdf`。
- 不传 `--host` 时使用 `http://convert-pdf.opendeip.ai`。

## 客户端流程

转换前先检查：

- 输入文件存在。
- 输入扩展名是 `.doc` 或 `.docx`。
- 输出路径可解析。

转换流程：

1. 调用 `POST /api/convert-pdf` 上传 Word 文件。
2. 服务直接返回 PDF 二进制。
3. 写入输出路径。
4. 验证 PDF 存在且非空。

## 错误处理

失败时必须输出 LLM 能看到的信息。CLI 把错误写到 stderr，并用非 0 退出码结束。

错误信息至少包含：

- 输入文件不存在：输入路径。
- 扩展名错误：实际扩展名。
- 远程 convert-pdf 失败：HTTP 状态码和服务端错误。
- 输出验证失败：输出路径和文件大小。

## 测试设计

使用 pytest。测试文件、样本和结果都放在 `skills/word2pdf/tests/` 下。

测试用假 HTTP server 覆盖 HTTP 边界，不访问真实转换服务。

覆盖范围：

1. 输入文件不存在时报错。
2. 输入扩展名不是 `.doc/.docx` 时报错。
3. 输出路径是目录时自动生成同名 `.pdf`。
4. 远程 convert-pdf 成功。
5. 远程 convert-pdf 失败。
6. 成功后确认 PDF 文件真实存在且非空。
7. CLI 不传 `--host` 时使用 `http://convert-pdf.opendeip.ai`。
8. CLI 失败信息可被 LLM 读取，不出现编码乱码。

定向测试命令：

```bash
uv run pytest skills/word2pdf/tests
```

## 后续 report_generator 调用方式

`report_generator` 不 import `word2pdf` 的 Python 代码。

后续只通过 agent/skill 边界调用 `word2pdf`，传入：

- 输入 Word 文件路径。
- 输出 PDF 文件路径或目录。

`word2pdf` 返回成功或失败信息。失败信息必须让上游 LLM 能直接看到并判断下一步。
