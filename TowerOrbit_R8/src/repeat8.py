"""Independent panel changes, selected by tower index before scoring."""
from study7 import *
def scope():
    names=[q["config"]["id"] for q in read(DATA/"blind8.json") if int(q["config"]["id"].split("-")[-1]) in [1,4,8,11,15,20]]
    assert len(names)==30
    return dict(sites=names,plans=["MixU","R7U","B8U","B8K","Q8U","Q8K","F8U","F8K"],probes=[2048,512],shift=8729453,n=4096,
               source=digest(DATA/"blind8.json"),notes="Six indices from each family. If roles coincide, replay unique names once. Fixed shell candidates. No use in candidate selection.")
def run():
    p=RULES/"repeat8.json"
    if not p.exists():save(p,scope())
    else:assert read(p)==scope()
    if "--reserve" in sys.argv:return
    lock=read(RULES/"freeze8.json");spec=scope()
    pool=[q for q in lock["menu"] if q["id"] in spec["plans"]]
    runtable("blind8",pool,"repeat8",units=False,bands=False,redraw=True,secondary=True,subset_names=spec["sites"])
if __name__=="__main__":run()
