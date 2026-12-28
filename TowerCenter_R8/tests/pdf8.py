"""Confirm that Chinese text is selectable and the printed report uses A4 pages."""
from pathlib import Path
import re,sys
from pypdf import PdfReader
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
files=list((root/'output/pdf').glob('*.pdf'))
if len(files)!=1:raise ValueError('Expected a single historical report')
book=PdfReader(files[0]);assert len(book.pages)==20
terms=['从四圈航线到一次选框','失败推动','停点','新塔','承重围框','复核','尺度','匹配钢梁','第二张图之后','试算一次','小方框',
       '重新检验','同样的收益','小幅移动','同一批照片','没有答案','相机自身','正确选框之后','真人','复核本报告']
for i,(page,term)in enumerate(zip(book.pages,terms),1):
    w=float(page.mediabox.width);h=float(page.mediabox.height)
    assert abs(w-595)<2 and abs(h-842)<2,(w,h)
    txt=re.sub(r'\s+','',page.extract_text())
    assert term in txt,(i,term,txt[:132])
    for label in ['等待补充','待核验','草稿页','__TOTAL__','�','nan%']:assert label not in txt,(i,label)
    if i>1:assert f'{i:02d}/20' in txt,(i,txt[-48:])
    print(i,len(txt),term)
print('Chinese text, dimensions, titles and page numbers OK')
