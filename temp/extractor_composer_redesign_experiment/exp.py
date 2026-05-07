"""
实验：docxtpl Subdoc 能否处理含 chart 的 fragment
"""
from pathlib import Path
import shutil, zipfile, sys, traceback

# 1. 准备 fragment：从样本里切出含 chart 的几段
from docx import Document
from docx.oxml.ns import qn
import copy

SOURCE = "/home/jarvis/neoskills/samples/样例报告/规范报告/EN-Vistra+Corp20260104_AutoRefresh.docx"
FRAG = "/tmp/exp_venv/fragment.docx"

# 用最简单的方式：整包拷贝 + 删 body 中除 chart 以外的多数内容
shutil.copyfile(SOURCE, FRAG)
doc = Document(FRAG)
body = doc.element.body

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
DRAWING = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
C = '{http://schemas.openxmlformats.org/drawingml/2006/chart}'

def has_chart(elem):
    for d in elem.iter(f'{{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}}inline'):
        for c in d.iter(f'{C}chart'):
            return True
    for c in elem.iter(f'{C}chart'):
        return True
    return False

# 找前几个含 chart 的元素 + 简单的过渡段
kept_indices = []
all_children = list(body.iterchildren())
for i, ch in enumerate(all_children):
    tag = ch.tag.rsplit('}', 1)[-1]
    if tag == 'sectPr':
        continue
    if has_chart(ch) and len(kept_indices) < 3:
        kept_indices.append(i)
        # 把前后各保留 1 个段落作为上下文
        if i > 0:
            kept_indices.append(i - 1)
        if i + 1 < len(all_children):
            kept_indices.append(i + 1)

kept = set(kept_indices)
print(f"含 chart 的位置: {[i for i in kept_indices if has_chart(all_children[i])]}")
print(f"保留 body_index: {sorted(kept)}")

# 删除其他
for i, ch in enumerate(all_children):
    tag = ch.tag.rsplit('}', 1)[-1]
    if tag == 'sectPr':
        continue
    if i not in kept:
        # 检查段落里有没有 sectPr (承载分节符的段落), 跳过
        if tag == 'p':
            pPr = ch.find(f'{W}pPr')
            if pPr is not None and pPr.find(f'{W}sectPr') is not None:
                continue
        body.remove(ch)

doc.save(FRAG)
print(f"fragment 已存到 {FRAG}")

# 验证 fragment 含 chart
with zipfile.ZipFile(FRAG) as z:
    charts = [n for n in z.namelist() if 'word/charts/chart' in n and n.endswith('.xml')]
    print(f"fragment 内 chart 文件: {len(charts)} 个")

# 2. 用 python-docx 创建一个空模板含 {{ frag }} 占位符
TPL = "/tmp/exp_venv/template.docx"
tdoc = Document()
tdoc.add_paragraph("=== 模板开头 ===")
tdoc.add_paragraph("{{ frag }}")
tdoc.add_paragraph("=== 模板结尾 ===")
tdoc.save(TPL)
print(f"模板已存到 {TPL}")

# 3. 用 docxtpl Subdoc 嵌入
from docxtpl import DocxTemplate

tpl = DocxTemplate(TPL)
sub = tpl.new_subdoc(FRAG)
context = {"frag": sub}

OUT = "/tmp/exp_venv/output.docx"
try:
    tpl.render(context)
    tpl.save(OUT)
    print(f"渲染成功 → {OUT}")
except Exception as e:
    print(f"渲染失败: {type(e).__name__}: {e}")
    traceback.print_exc()
    sys.exit(1)

# 4. 验证输出
print()
print("=== 验证输出 docx ===")
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
    out_charts = [n for n in names if 'word/charts/chart' in n and n.endswith('.xml')]
    out_media = [n for n in names if n.startswith('word/media/')]
    out_embed = [n for n in names if n.startswith('word/embeddings/')]
    print(f"charts: {len(out_charts)}")
    print(f"media: {len(out_media)}")
    print(f"embeddings: {len(out_embed)}")
    print(f"全部 names 共 {len(names)} 项")
    
    # 检查 document.xml.rels 是否引用了 chart
    rels = z.read('word/_rels/document.xml.rels').decode()
    chart_refs = rels.count('chart')
    print(f"document.xml.rels 含 'chart' 字样: {chart_refs} 处")
    
    # 检查 document.xml 是否含 c:chart 元素
    docxml = z.read('word/document.xml').decode()
    print(f"document.xml 含 <c:chart: {docxml.count('<c:chart')} 处")
    print(f"document.xml 含 <w:drawing: {docxml.count('<w:drawing')} 处")

# 5. 用 Word 验证文件合法性 (libreoffice headless 转 pdf 看能不能打开)
import subprocess
print()
print("=== 用 libreoffice 验证文件能否打开 ===")
r = subprocess.run(["which", "libreoffice"], capture_output=True, text=True)
if r.stdout.strip():
    r = subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", "/tmp/exp_venv", OUT],
        capture_output=True, text=True, timeout=60
    )
    print(f"stdout: {r.stdout[-300:]}")
    print(f"stderr: {r.stderr[-300:]}")
    pdf = OUT.replace('.docx', '.pdf')
    if Path(pdf).exists():
        print(f"PDF 生成成功: {pdf}, 大小 {Path(pdf).stat().st_size} bytes")
    else:
        print(f"PDF 未生成")
else:
    print("没有 libreoffice, 跳过此步")
