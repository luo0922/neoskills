"""补验证：chart 的依赖链 (chart→colors→styles→embedded xlsx) 是否完整"""
import zipfile
from pathlib import Path

OUT = "/tmp/exp_venv/output.docx"
FRAG = "/tmp/exp_venv/fragment.docx"

print("=== fragment 包内含 chart 资源 ===")
with zipfile.ZipFile(FRAG) as z:
    for n in sorted(z.namelist()):
        if 'chart' in n.lower() or 'embed' in n.lower() or n.startswith('word/media/'):
            print(f"  {n}")

print()
print("=== output 包内含 chart 资源 ===")
with zipfile.ZipFile(OUT) as z:
    for n in sorted(z.namelist()):
        if 'chart' in n.lower() or 'embed' in n.lower() or n.startswith('word/media/'):
            print(f"  {n}")
    
    print()
    print("=== output 的 [Content_Types].xml 含 chart 注册 ===")
    ct = z.read('[Content_Types].xml').decode()
    for line in ct.split('>'):
        if 'chart' in line.lower():
            print(f"  ...>{line.strip()}>")
    
    print()
    print("=== output document.xml 中 chart 引用片段 ===")
    docxml = z.read('word/document.xml').decode()
    import re
    for m in re.finditer(r'<c:chart[^>]*r:id="[^"]+"[^>]*/?>', docxml):
        print(f"  {m.group(0)}")
    
    print()
    print("=== output document.xml.rels 中 chart 关系 ===")
    rels = z.read('word/_rels/document.xml.rels').decode()
    for m in re.finditer(r'<Relationship[^>]*chart[^>]*/>', rels):
        print(f"  {m.group(0)[:200]}")
    
    print()
    print("=== output chart1.xml.rels (chart 自己的依赖) ===")
    try:
        chart_rels = z.read('word/charts/_rels/chart1.xml.rels').decode()
        print(chart_rels[:600])
    except KeyError:
        # 列出所有 chart rels
        for n in z.namelist():
            if n.startswith('word/charts/_rels/'):
                print(f"  存在: {n}")
                print(z.read(n).decode()[:600])
                break
