"""Export allow-listed files; verify the digest and the independent reader on the extracted archive."""
from pathlib import Path
import json,hashlib,subprocess,sys,re,zipfile,tempfile
P=Path(__file__).resolve().parents[1];R=P/"releases";R.mkdir(exist_ok=True)
def digest(b):return hashlib.sha256(b).hexdigest()
def selected():
    include=set(P.glob("*.md"))
    for k in ["index.html","requirements.txt","requirements-qa.txt",".gitignore"]:include.add(P/k)
    for k in ("models","renders","app","src","data","origin","assets","rules","results","reference","reports","tools","tests","examples"):
        for p in (P/k).rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts:continue
            if p.name in {"build7.py","cohort7.js"}:continue
            if p.name.startswith("pilot_obbs_") or p.name=="surface_preview.csv":continue
            if not p.suffix.lower() in {".png",".js",".py",".css",".html",".json",".csv",".ifc",".glb",".webp",".npz"}:continue
            assert p.resolve().is_relative_to(P.resolve())
            include.add(p)
    files={p.relative_to(P).as_posix():p for p in sorted(include)}
    for p in P.glob("*.md"):
        for u in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding="utf8")):
            if "://" in u:continue
            f=u.split("#")[0]
            assert f in files or any(k.startswith(f.rstrip("/")+"/") for k in files),(p.name,f)
    return files
def archive(files,name):
    hashes={k:digest(v.read_bytes()) for k,v in files.items()}
    check="".join(v+"  "+k+"\n" for k,v in hashes.items()).encode()
    target=R/(name+".zip");tmp=R/(name+".building.zip")
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for k,file in files.items():
            z.write(file,name+"/"+k,compress_type=zipfile.ZIP_STORED if file.suffix in {".webp",".png",".npz"} else zipfile.ZIP_DEFLATED)
        z.writestr(name+"/SHA256SUMS.txt",check)
    with zipfile.ZipFile(tmp) as z:
        assert len(z.namelist())==len(files)+1
        assert z.read(name+"/SHA256SUMS.txt")==check
        for k,h in hashes.items():
            assert digest(z.read(name+"/"+k))==h,k
    tmp.replace(target)
    if name=="TowerOrbit_R8":(P/"SHA256SUMS.txt").write_bytes(check)
    print(name,len(files),target.stat().st_size,flush=True)
    return dict(file=target.name,bytes=target.stat().st_size,files=len(files)+1,sha256=digest(target.read_bytes()),readback=True)
def main():
    if not __debug__:raise SystemExit("Omit -O.")
    subprocess.run([sys.executable,"-B","-X","utf8","tests/verify_release.py","--save"],check=True,cwd=P)
    files=selected()
    raw=archive(files,"TowerOrbit_R8")
    model=archive({k:v for k,v in files.items() if k.startswith(("models/","examples/")) or
                 k in ("index.html","data/example_index.json","reports/exchange.json","rules/evidence.json")},"TowerOrbit_R8_views")
    brief=archive({k:v for k,v in files.items() if k=="index.html" or k.startswith("examples/") or k in
                ("results/cabinet_stability8.csv","results/方案对比.csv","results/C8U分圈参数.csv","results/overview.csv","results/paired_cost.csv","results/size_summary.csv","results/size_paired.csv","results/bottom8_summary.csv",
                "results/energy_split.csv","results/paired.csv","results/sampling8.csv","results/thresholds.csv","results/by_zone.csv","results/failed_retentions.csv",
                "results/blind8_motion_summary.csv","results/support_summary.csv","results/frame_effect8.csv","results/branches8.csv","results/adverse8.csv","results/switch8.csv","rules/freeze8.json","rules/follow8.json","results/support_stability8.csv","results/common_effect8.csv","results/confirm_dimensions_delta8.csv","results/sequence8.csv","results/association_delta8.csv","results/guide8.csv","results/turns8.csv","results/endpoints_summary8.csv","results/prior_effect8.csv","results/energy_clusters8.csv","results/confirm8_motion_summary.csv","results/fleet8.csv","results/ground_trade8.csv","results/confirm8_limits.csv","results/confirm_energy_split.csv","data/example_index.json")},"TowerOrbit_R8_quick")
    (P/"cache").mkdir(exist_ok=True)
    extract=Path(tempfile.mkdtemp(dir=P/"cache",prefix="release-qa-")).resolve()
    with zipfile.ZipFile(R/raw["file"]) as z:
        assert all((extract/f).resolve().is_relative_to(extract) for f in z.namelist())
        z.extractall(extract)
    t=extract/"TowerOrbit_R8"
    audit=subprocess.run([sys.executable,"-I","-S","-B","-X","utf8","tests/verify_release.py","--hashes"],cwd=t,check=True,capture_output=True)
    assert json.loads(audit.stdout)["passed"]
    assert (t/"index.html").read_bytes()==(P/"index.html").read_bytes()
    for p in t.rglob("*.py"):compile(p.read_text(encoding="utf-8-sig"),str(p),"exec")
    meta=[raw,model,brief];(R/"files.json").write_text(json.dumps(dict(archives=meta,verified_extraction=True,standard_library=True),indent=2),encoding="utf8")
    (R/"SHA256SUMS.txt").write_bytes("".join(x["sha256"]+"  "+x["file"]+"\n" for x in meta).encode())
    print("Verified offline copy",t,flush=True)
if __name__=="__main__":main()
