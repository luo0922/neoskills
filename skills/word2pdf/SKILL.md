---
name: word2pdf
description: 当需要通过 Word 转 PDF HTTP 服务把 .doc 或 .docx 转成 PDF 时使用。包括报告草稿转 PDF、模板输出转 PDF、批处理中的 Word 转 PDF。不要用于编辑 Word 内容，也不要实现本地渲染。
---

当你需要把 Word 文件转成 PDF 时，使用本 skill。

首次使用：在 skill 根目录执行 `uv sync`。所有 `uv run python` 命令从本 skill 根目录执行。

## 输入

- Word 文件：`.doc` 或 `.docx`
- 输出 PDF 路径，或输出目录
- host：`http://convert-pdf.opendeip.ai`

## 命令

```bash
uv run python scripts/cli.py convert --input-docx input.docx --output-pdf output.pdf
```

也可以用 `-o` 指定输出文件或目录。输出是目录时，生成同名 `.pdf`。

## 服务

调用 `POST /api/convert-pdf`，直接保存返回的 PDF。

## 失败

失败时返回 LLM 能看到的错误信息，并用非 0 退出码结束。

错误信息应包含路径、HTTP 状态码、服务端错误或输出 PDF 路径。
