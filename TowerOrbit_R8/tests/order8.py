"""Compare all archived triangle permutations and coordinates' sampling face IDs, not just test scores."""
from pathlib import Path
import os,sys,json,hashlib
import numpy as np
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P.parent/"BlockR_OrbitLab"/".qa"))
from playwright.sync_api import sync_playwright
groups=["blind8","confirm8","frame8","twin8","tall8"]
def load(f):return json.loads((P/f).read_text(encoding="utf-8-sig"))
def digest(b):return hashlib.sha256(b).hexdigest()
def count():
    gold={(r["group"],r["site"]):r for r in load("reports/triangles8.json")}
    rows=[]
    with sync_playwright() as h:
        b=h.chromium.launch(executable_path=os.environ.get("ORBIT_CHROME","C:/Program Files/Google/Chrome/Application/chrome.exe"),headless=True,args=["--disable-background-networking","--disable-extensions"])
        p=b.new_page(offline=True)
        errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto((P/"index.html").as_uri());assert not errors,errors
        for g in groups:
            cases=load("data/"+g+".json")
            for i,q in enumerate(cases):
                sid=q["config"]["id"]
                obs=p.evaluate("""async ([g,i])=>{
                 const u=lab.DB.scenes[g][i],A=Tower,{scene,m,audit}=A.generate(u.config);
                 const f=A.prepareArea(scene,m);if(!f.ranks)throw Error("No tie rank for "+scene.id);
                 const order=new Uint32Array(f.ranks.length);f.ranks.forEach((r,k)=>order[r]=k);
                 const d=A.areaDraw(f,u.areaN,u.areaSeed,"macro");
                 const hash=async a=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a))).map(q=>q.toString(16).padStart(2,'0')).join("");
                 return {group:g,site:scene.id,faces:order.length,sha256:await hash(order),draw:await hash(d.face),samples:d.face.length,valid:audit.pass}
                }""",[g,i])
                assert sid==obs["site"] and obs["valid"],obs
                expected=gold[g,sid];obs["match"]=obs["sha256"]==expected["sha256"]
                path=P/"cache"/"targets"/g/(sid+"_"+str(q["areaSeed"])+"_2048_2048_2000.npz")
                with np.load(path) as a:
                    z=a["z"];face=a["face"]
                    ii=np.concatenate([np.flatnonzero(z==t)[:2048] for t in range(7)])
                    obs["draw_match"]=obs["draw"]==digest(np.asarray(face[ii],dtype="<i4").tobytes())
                rows.append(obs)
                if not obs["match"] or not obs["draw_match"]:print("different",obs,flush=True)
                if i%20==19:print(g,i+1,len(rows),flush=True)
        b.close()
    (P/"reports/browser_triangles8.json").write_text(json.dumps(rows,indent=2),encoding="utf8")
    print("Compared",len(rows),sum(r["faces"] for r in rows),sum(r["samples"] for r in rows))
    assert len(rows)==290 and not errors and all(x["match"] and x["draw_match"] for x in rows)
if __name__=="__main__":count()
