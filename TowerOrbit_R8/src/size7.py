"""Measure the observed box geometry independently on frozen schedules, keeping noise paired."""
from dimensions import *
import sys
def run(group,lockfile,out,keys=None,n=640,noise=.75,maxsites=999):
    selected=read(RULES/(lockfile+".json"))
    bank=selected["menu"] if isinstance(selected,dict) else selected
    if keys is None:
        keys=["MixU","A","Swap10","Plus10","N72","R7U","R7K","Q7U","Q7K","CapU","CapK","F72U","F64U","F56U"]
    chosen=[q for q in bank if q["id"] in keys]
    stamp=dict(actual=[k["id"] for k in chosen],sigma=noise,n=n,group=group,freeze=digest(RULES/(lockfile+".json")),
        code=digest(ROOT/"src/dimensions.py"),scope="All visible physical surfaces, known pose and correspondence. Independent free oriented fits. Shared observation noise keyed on extrinsic camera pose.")
    file=REPORT/(out+"_dimension_inputs.json")
    if file.exists():assert read(file)==stamp
    save(file,stamp)
    print(out,stamp["actual"],flush=True)
    run_study(group,chosen,n,noise,maxsites,out)
if __name__=="__main__":
    for group in sys.argv[1:]:
        if group=="reference":run("archive","freeze7","reference",["A","MixU","N72","R7U","R7K","Q7U","Q7K","Swap10"])
        else:run(group,"freeze7",group)
