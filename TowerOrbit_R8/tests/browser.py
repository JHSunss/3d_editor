"""End-to-end, network-disabled checks for the self-contained viewer."""
from pathlib import Path
import json,sys,csv,os,subprocess,time,math
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P.parent/"BlockR_OrbitLab/.qa"))
from playwright.sync_api import sync_playwright
for x in ["logs","cache"]:(P/x).mkdir(exist_ok=True)
def ready(p,plan=None):
    p.wait_for_function("window.lab&&lab.M.answer&&!lab.M.busy&&lab.M.answer.route.id===lab.M.route.id",timeout=180000)
    if plan:assert p.evaluate("lab.M.answer.route.id")==plan
    p.wait_for_timeout(180)
def valid(p,width):
    assert p.evaluate("document.documentElement.scrollWidth")<=width, (width,p.evaluate("document.documentElement.scrollWidth"))
    bug=p.evaluate("document.body.innerText.split('\\n').filter(v=>/NaN|undefined|Infinity/.test(v))")
    assert not bug,bug
def snap(p,key):
    p.screenshot(path=str(P/"logs"/(key+".png")))
def select(p,loc,v):
    p.select_option("#"+loc,str(v))
def click(p,sel):
    p.locator(sel).first.click(timeout=30000)
def tab(p,id):
    click(p,"nav [data-tab='"+id+"']")
def grab(p,what):
    click(p,"#save")
    with p.expect_download(timeout=30000) as f:click(p,"#dialogBody button[data-export='"+what+"']")
    loc=P/"cache"/("web_"+what+Path(f.value.suggested_filename).suffix)
    f.value.save_as(loc)
    assert loc.stat().st_size>80
    click(p,"#close");return loc
def replay(p,g,i,pose,k,method,side="shell24",witness=True):
    tab(p,"experiment");select(p,"trialSet",g);select(p,"trialModel",i);select(p,"trialPose",pose)
    select(p,"trialRule",k);select(p,"trialMetric",method);select(p,"trialSide",side)
    click(p,"#start7");ready(p,k)
    val=p.evaluate("""()=>{let z=lab.M,a=z.answer;return {site:z.y.scene.id,rule:a.route.id,metric:a.metric,
       n:z.budget,probes:z.probes,angles:a.route.rings.length,power:a.energy,regions:a.groups.map(q=>[q.Gpct,q.Dpct]),
       area:a.complete,strict:a.strict,full:a.rigorous,boxes:a.extent.pass,total:a.extent.total,side:a.extent.which}}""")
    case=val["site"]+"-"+str(pose+1)
    assert val["n"]==2048 and val["probes"]==2048
    with (P/"results"/(g+"_cases.csv")).open(encoding="utf-8-sig",newline="") as f:
        r=next(q for q in csv.DictReader(f) if q["case"]==case and q["method"]==method and q["probes"]=="2048" and q["plan"]==k)
    for z,(a,b) in zip(["ground","cabinet","shaft","device","support","cable","crown"],val["regions"]):
        assert abs(a-float(r["G_"+z]))<1.e-8 and abs(b-float(r["D_"+z]))<1.e-8,(z,a,b,r)
    assert val["area"]==(r["complete"]=="True") and val["strict"]==(r["strict"]=="True")
    if side=="raw24":
        assert val["boxes"]==int(r["raw_full_boxes"]) and val["full"]==(r["legacy"]=="True")
    elif side=="shell24":
        assert val["boxes"]==int(r["complete_boxes"]) and val["full"]==(r["primary"]=="True"),(case,k,val,r)
    assert abs(val["power"]["root"]-float(r["sqrt"]))<1.e-8 and abs(val["power"]["linear"]-float(r["linear"]))<1.e-8
    for x in ["stops","photos"]:assert val["power"][x]==int(r[x])
    print("Replayed",case,k,val["power"]["stops"],val["full"],flush=True)
    return val
def run():
    state=[];tested=[];errorlog=[]
    with sync_playwright() as h:
        b=h.chromium.launch(executable_path=os.environ.get("ORBIT_CHROME","C:/Program Files/Google/Chrome/Application/chrome.exe"),
                   headless=True,args=["--disable-background-networking","--disable-extensions"])
        for w,y,cpu in [(1500,984,False),(1280,800,False),(1024,768,False),(820,920,True),(390,844,False),(320,720,False)]:
            errors=[];net=[]
            p=b.new_page(viewport={"width":w,"height":y},offline=True,accept_downloads=True,reduced_motion="reduce")
            p.set_default_timeout(45000)
            p.on("pageerror",lambda e:errors.append(str(e)))
            p.on("console",lambda e:errors.append(e.text[:260]) if e.type=="error" else None)
            p.on("request",lambda r:net.append(r.url[:90]) if r.url.startswith(("http://","https://")) else None)
            if cpu:p.add_init_script("let get=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(id,...a){return id==='webgl2'?null:get.call(this,id,...a)}")
            p.goto((P/("logs/draft.html" if "--draft" in sys.argv else "index.html")).as_uri());assert not errors,errors;p.wait_for_function("window.lab&&document.querySelector('#research').children.length>4")
            valid(p,w);assert not errors,errors
            assert p.evaluate("lab.view.webgl")!=cpu
            print("opened",w,flush=True)
            if w in (1500,390):snap(p,"front_"+str(w))
            assert p.locator("#cloudCase8 option").count()==72
            p.locator("#evidence8").evaluate("e=>e.scrollIntoView({block:'start'})")
            p.wait_for_timeout(145)
            assert "BlockR_N02" in p.locator("#cloudTag8").text_content()
            assert "79.24" in p.locator("#cloudScore8").text_content() or "全站未过" in p.locator("#cloudScore8").text_content()
            assert p.evaluate("document.getElementById('cloudCanvas8').width>150")
            if w in (1500,390):snap(p,"cloud8_"+str(w))
            click(p,"#from7to8");select(p,"cloudCase8",54);select(p,"measure8",4);click(p,"#keys8 [data-slot='0']")
            assert "5406_N19" in p.locator("#cloudTag8").text_content()
            click(p,"#restorePose8");click(p,"#from8toF")
            select(p,"cloudCase8",1);select(p,"measure8",3)
            extra=p.locator("#goConfirm8").count()>0
            assert extra or "--draft" in sys.argv
            if extra:
                p.locator("#ratio8").fill("100")
                assert "平均上端超过" in p.locator("#fleetResult8").text_content()
                p.locator("#ratio8").fill("0")
                assert "平均上端超过" not in p.locator("#fleetResult8").text_content()
                click(p,"#goConfirm8");assert p.locator("#dataset7").input_value()=="confirm8"
                assert p.locator("#matrix7 [data-sample]").count()==240
                click(p,"#goC8");assert p.locator("#simPlan8").input_value()=="C8U"
                select(p,"simPlan8","B8U")
                select(p,"sizeGroup8","confirm8");assert "C8U" in p.locator("#sizeTable7").text_content()
                select(p,"sizeGroup8","all")
            for group,n in [("blind8",300),("frame8",120),("twin8",120),("tall8",90)]:
                select(p,"dataset7",group)
                assert p.locator("#candidates7 tbody tr").count()>=5
                click(p,"#candidates7 tbody tr:nth-child(2) button")
                assert p.locator("#focus7 .zones6>div").count()==7
                assert p.locator("#matrix7 [data-sample]").count()==n
                select(p,"metric7","robust");select(p,"metric7","pass_all");valid(p,w)
            select(p,"fin7","no_fin_matches");select(p,"kind7","radio")
            assert "R7U" in p.locator("#sizeTable7").text_content()
            click(p,'[data-height="43.9"]');assert p.locator("#schedule8 tbody tr").count()==4
            click(p,'[data-height="44"]');assert p.locator("#schedule8 tbody tr").count()==3
            select(p,"simPlan8","F8U");assert p.locator("#schedule8 tbody tr").count()==4
            select(p,"simPlan8","B8K");assert p.locator("#aux8").is_visible()
            click(p,"button[data-lower='B8018']");assert "161" in p.locator("#lowerDetail8").text_content()
            select(p,"sizeGroup8","BlockR");assert "B8U" in p.locator("#sizeTable7").text_content()
            select(p,"modelHero7",2);click(p,'#heroPolicy7 [data-show=B8K]');p.locator("#pathStop").fill("41")
            assert "41 / 74" in p.locator("#shotMeta7").text_content()
            if w==1500:
                with p.expect_download() as save0:click(p,"#save")
                assert save0.value.suggested_filename.endswith(".csv")
                click(p,"#jumpHero7");ready(p,"B8K")
                assert p.evaluate("lab.M.y.scene.id")=="S09"
                click(p,"#showProgram")
                assert p.locator("#dialogBody tbody tr").count()==74
                assert "NaN" not in p.locator("#dialogBody").text_content()
                with p.expect_download() as d:click(p,"#shotsCSV7")
                assert len(Path(d.value.path()).read_text(encoding="utf-8-sig").splitlines())==103
                click(p,"#goEdit7")
                assert p.locator("fieldset.turnForm7").count()==3
                snap(p,"edit7")
                field=p.locator("fieldset.turnForm7 [data-opt=r]").first
                field.fill("2");assert p.locator("#apply7").is_disabled()
                field.fill("13");assert not p.locator("#apply7").is_disabled()
                click(p,"#newTurn7");assert p.locator("fieldset.turnForm7").count()==4
                click(p,"#drop7");click(p,"#apply7");ready(p,"CUSTOM7")
                assert p.evaluate("lab.M.route.rings[0][0]") == 13
                local=grab(p,"state")
                subprocess.run(["node","tools/cameras.js",str(local),"cache/webmanual"],cwd=P,check=True)
                select(p,"preset","S03");ready(p,"C8U")
                p.locator("#file").set_input_files(str(local));ready(p,"CUSTOM7")
                assert p.evaluate("lab.M.route.rings[0][0]")==13
                select(p,"budget",192);ready(p)
                click(p,"#compareScore")
                p.wait_for_function("lab.M.comparison?.length===3",timeout=100000)
                assert p.evaluate("lab.M.comparison.map(x=>x.metric)")==["macro","raw","unit"]
                click(p,"#compareBtn");p.wait_for_function("lab.M.comparison?.length===5&&!lab.M.busy")
                select(p,"recipe","A");ready(p,"A");assert p.evaluate("lab.M.answer.energy.max")==100
                tested.append(replay(p,"blind8",3,2,"B8U","macro"))
                statepath=grab(p,"state")
                for k in ("report","camera","glb","ifc","table","semantic"):grab(p,k)
                subprocess.run(["node","tools/cameras.js",str(statepath),"cache/webcli"],cwd=P,check=True)
                web=json.loads((P/"cache/web_camera.json").read_text(encoding="utf8"));cli=json.loads((P/"cache/webcli/cameras.json").read_text(encoding="utf8"))
                print("Web vs CLI",len(web["poses"]),flush=True)
                assert len(web["poses"])==len(cli["poses"])==tested[0]["power"]["photos"]
                assert all(abs(u-v)<1e-8 for m,n in zip(web["poses"],cli["poses"]) for u,v in zip(m["center"],n["center"]))
                select(p,"preset","S03");ready(p)
                p.locator("#file").set_input_files(str(statepath));ready(p,"B8U")
                assert p.evaluate("lab.M.y.scene.id")==tested[0]["site"]
                for seq in [("blind8",94,1,"B8K"),("frame8",23,2,"B8U"),("twin8",23,2,"B8U"),("tall8",22,0,"F8U"),("blind8",49,2,"R7U"),("blind8",75,0,"PitchB8U")]:
                    tested.append(replay(p,*seq,"macro"))
                tested.append(replay(p,"blind8",40,1,"MixU","macro","raw24"))
                if extra:
                    tested.append(replay(p,"confirm8",38,0,"C8U","macro"))
                    tested.append(replay(p,"confirm8",71,1,"C8K","macro"))
                tab(p,"experiment")
                select(p,"dataset7","blind8");click(p,"#matrix7 [data-sample='7']");click(p,"#send7")
                ready(p)
                assert p.evaluate("lab.M.y.scene.id==='B8-A3-03'&&lab.M.replica.includes('扰动 2')")
                (P/"reports/browser_replay.json").write_text(json.dumps(tested,indent=2),encoding="utf8")
            else:
                tab(p,"library");click(p,"[data-load='S03']");ready(p,"C8U")
            assert p.evaluate("document.querySelector('#sight').clientHeight>185")
            valid(p,w)
            click(p,"#modes [data-value='1']");click(p,"#views [data-value='base']")
            click(p,"#modes [data-value='2']");click(p,"#slices [data-seg='4']")
            assert p.evaluate("lab.view.v.view")=="band"
            click(p,"#resetView");click(p,"#modes [data-value='0']")
            click(p,"#browseParts");p.locator("#searchPart").fill("ANT-");click(p,"#partList .unit-button")
            click(p,"#focusPart");assert p.evaluate("lab.view.v.view")=="object"
            click(p,"#resetView");click(p,"#largeCam");click(p,"#largeCam")
            tab(p,"qa");valid(p,w)
            tab(p,"experiment");valid(p,w)
            assert not errors and not net,(errors,net)
            state.append(dict(width=w,height=y,fallback=cpu,errors=errors,external=net,ok=True))
            print("viewport",w,"passed",flush=True)
            p.close()
        b.close()
    (P/"reports/browser.json").write_text(json.dumps(state,indent=2),encoding="utf8")
if __name__=="__main__":run()
