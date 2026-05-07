# Docxtpl Subdoc + Chart 实验

验证 `docxtpl` 的 `Subdoc` 类能否处理含 chart 的 docx fragment——这是 [docs/project/template_pipeline.md](../../docs/project/template_pipeline.md) 的关键依据。

## 结论

**可以**。Subdoc 自动复制完整 chart 关系链：

- `chart{N}.xml` + `colors{N}.xml` + `style{N}.xml` + 各自 `_rels`
- `[Content_Types].xml` 注册项
- `word/_rels/document.xml.rels` 关系条目
- chart 自己的依赖（themeOverride、外部 OLE 链接）

按需复制：fragment 内未被实际引用的 chart 不会被带进输出。

## 复现

需要 Python 3.12 + 一个能访问 PyPI 的环境。

```bash
python3 -m venv /tmp/exp_venv
python3 -m venv --without-pip /tmp/exp_venv  # 如果 ensurepip 不可用
curl -sS https://bootstrap.pypa.io/get-pip.py | /tmp/exp_venv/bin/python
/tmp/exp_venv/bin/pip install docxtpl docxcompose python-docx

cp exp.py /tmp/exp_venv/exp.py
cp verify.py /tmp/exp_venv/verify.py
/tmp/exp_venv/bin/python /tmp/exp_venv/exp.py
/tmp/exp_venv/bin/python /tmp/exp_venv/verify.py
```

`exp.py` 做的事：

1. 从 `samples/样例报告/规范报告/EN-Vistra+Corp20260104_AutoRefresh.docx` 切出含 chart 的 3 段作为 "fragment"
2. 用 python-docx 创建一个含 `{{ frag }}` 占位符的空模板
3. 用 `DocxTemplate.new_subdoc(fragment_path)` 嵌入并渲染
4. 验证输出 docx 的 chart 数量、Content_Types、关系完整性

`verify.py` 进一步罗列 fragment 与 output 包内 chart 资源的对比、chart 自己 `_rels` 的依赖。

## 关键观察

| 项 | fragment | output |
|---|---|---|
| chart{N}.xml | 4 (整包继承) | 2 (按需复制) |
| 媒体文件 (image*.png) | 38 (整包继承) | 0 (本 fragment 段未引用任何 image) |
| Content_Types 注册 | 4 chart + 4 colors + 4 styles | 2 chart + 2 colors + 2 styles |
| document.xml `<c:chart` | — | 2 处, r:id="rId9", "rId10" |
| chart1.xml.rels 内容 | themeOverride + chartStyle + 外部 OLE | 完整保留 |
