"""Visual proof sheets for QA, not distributed as final pages."""
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parents[1];D=R/'tmp/pdfs'
paths=sorted(D.glob('final-*.png'))
if len(paths)!=20:raise ValueError(len(paths))
for block in range(5):
    w,h=442,625
    sheet=Image.new('RGB',(2*w+8,2*h+8),'#829496')
    for j,file in enumerate(paths[block*4:block*4+4]):
        im=Image.open(file).convert('RGB');im.thumbnail((w,h),Image.Resampling.LANCZOS)
        sheet.paste(im,((j%2)*(w+8),(j//2)*(h+8)))
    sheet.save(D/f'sheet{block}.jpg',quality=92)
