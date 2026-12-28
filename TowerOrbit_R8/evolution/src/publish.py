from pathlib import Path
import os,sys,shutil,json,subprocess
from report import render, D, ROOT, make_inputs
sys.path.insert(0,str(ROOT/"BlockR_OrbitLab"/".qa"))
from playwright.sync_api import sync_playwright
work=D/'tmp'/'pdfs'
out=D/'output'/'pdf'
work.mkdir(exist_ok=True,parents=True);out.mkdir(exist_ok=True,parents=True)
def main():
    render()
    chrome=os.getenv("ORBIT_CHROME","C:/Program Files/Google/Chrome/Application/chrome.exe")
    with sync_playwright() as h:
        b=h.chromium.launch(executable_path=chrome,headless=True,args=["--disable-background-networking","--disable-extensions"])
        p=b.new_page(offline=True,viewport={"width":1320,"height":970},reduced_motion="reduce")
        errors=[];external=[]
        p.on("pageerror",lambda e: errors.append(str(e)))
        p.on("request",lambda v:external.append(v.url) if v.url.startswith(("http:","https:")) else None)
        p.goto((D/"index.html").as_uri());p.evaluate("document.fonts.ready")
        assert not errors,errors
        assert p.locator(".step").count()==8 and p.locator(".routepic svg").count()==2
        assert p.locator(".chosen td").nth(2).inner_text()=="215 / 240"
        p.emulate_media(media='print')
        boxes=p.evaluate("""()=>Array.from(document.querySelectorAll(".paper"),p=>{
            const r=p.getBoundingClientRect(),ft=p.querySelector('.foot').getBoundingClientRect(),prev=p.querySelector('.foot').previousElementSibling.getBoundingClientRect();
            return [r.width,r.height,p.scrollWidth,p.scrollHeight,ft.top-prev.bottom,r.bottom-ft.bottom]})""")
        print("Print bounds, footer gap & margin",boxes,flush=True)
        print("Steps",p.evaluate("""()=>Array.from(document.querySelectorAll(".step")).map(q=>[q.clientHeight,q.querySelector('.detail').clientHeight])"""))
        pdf=out/"TowerOrbit_R1-R8.pdf"
        p.pdf(path=str(pdf),prefer_css_page_size=True,print_background=True,display_header_footer=False,tagged=True)
        p.emulate_media(media='screen')
        for i in range(8):
            p.locator(".step").nth(i).click()
            assert p.locator("dialog#info").is_visible()
            assert p.locator("#round").inner_text().startswith("R"+str(i+1))
            assert p.locator("#info a").count()==3
            for u in p.locator('#info a').evaluate_all("a=>a.map(x=>x.getAttribute('href'))"):assert (D/u).resolve().is_file()
            p.keyboard.press("Escape")
        p.locator('[data-sim]').first.click()
        assert p.locator('#sim').is_visible()
        d=make_inputs()
        for i,t in enumerate(sorted(map(float,d))):
            key=f'{t:g}';s=d[key]
            p.locator("#markT").fill(str(i))
            assert p.locator("#simH").inner_text()==f"{len(s[5])} 圈 · {s[0]} 站 · {s[1]} 张"
            assert s[3] in p.locator("#simCost").inner_text()
            assert p.locator("#simFigure svg circle").count()==s[0]+len(s[5])+1
        p.locator("#sim [data-t='43.9']").click();p.locator("#sim").screenshot(path=str(work/"selector.png"))
        p.locator("#sim [data-t='44']").click();assert "3 圈" in p.locator('#simH').inner_text()
        p.keyboard.press("Escape")
        for width in [1280,780,640,390,320]:
            p.set_viewport_size({"width":width,"height":850})
            a=p.evaluate("[document.documentElement.scrollWidth,document.querySelector('.tableflow').scrollWidth,/NaN|undefined|Infinity/.test(document.body.innerText)]")
            print('screen',width,a)
            assert a[0]<=width and not a[2],a
            if width in (390,1280):p.screenshot(path=str(work/f'screen{width}.png'))
            if width<=390:
                p.locator("[data-sim]").first.click()
                assert p.locator("#sim").evaluate("e=>e.scrollWidth<=e.clientWidth")
                p.keyboard.press('Escape')
        b.close()
        assert not external and not errors,(errors,external)
    print('Verified all rounds, local evidence links, 46 mark values, 5 screen sizes.')
    tool=shutil.which("pdftoppm")
    subprocess.run([tool,'-r','118','-png',str(pdf),str(work/"paper")],check=True)
    import pymupdf as fitz
    with fitz.open(pdf) as m:
        print("Pages",len(m),[list(p.rect)[2:] for p in m])
        print("Text lengths", [len(p.get_text()) for p in m])
        (work/"pdf-text.txt").write_text("\n".join(p.get_text() for p in m),encoding='utf8')
if __name__=='__main__':main()
