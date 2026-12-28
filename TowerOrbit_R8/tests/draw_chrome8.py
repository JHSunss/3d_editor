"""Audit browser-produced sample positions for the same geometry before/after stable-order normalization."""
from pathlib import Path
import sys,os,json
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P.parent/"BlockR_OrbitLab"/".qa"))
from playwright.sync_api import sync_playwright
with sync_playwright() as h:
    b=h.chromium.launch(executable_path=os.environ.get("ORBIT_CHROME","C:/Program Files/Google/Chrome/Application/chrome.exe"),headless=True,args=["--disable-background-networking","--disable-extensions"])
    page=b.new_page(offline=True)
    page.goto((P/("logs/draft.html" if "--draft" in sys.argv else "index.html")).as_uri())
    data=page.evaluate("""()=>{const A=Tower,v=lab.DB.scenes.blind8[49],q=lab.DB.policies.find(q=>q.id==="R7U");
    const s=A.generate(v.config),tree=A.makeBVH(s.m),basis=A.prepareArea(s.scene,s.m),draw=A.areaDraw(basis,2048,v.areaSeed,"macro");
    const outer=A.areaDomain(s.scene,draw,tree,2048),pose=A.scenario(s.scene,v.poses[2]),r=A.scheduled(q,A.observation(pose.T));
    const report=A.evaluate(s.scene,tree,draw,outer,r,pose);
    return {P:Array.from(draw.P),face:Array.from(draw.face),mask:Array.from(outer),state:Array.from(report.result),score:report.groups[2]}}""")
    print(data["score"]);(P/"cache/ChromeDraw8.json").write_text(json.dumps(data),encoding="utf8")
    b.close()
