"""Strictly additive confirmation after R8 first test. No re-use of blind layouts for selection or inference."""
from short8 import *
import subprocess,copy
def lock():
    dest=RULES/"follow8.json"
    assert not dest.exists()
    assert not (OUT/"confirm8_cases.csv").exists() and not (OUT/"offset8_cases.csv").exists()
    m=read(RULES/"freeze8.json")["menu"]
    keep=["A","MixU","R7U","R7K","B8U","B8K","F8U","F8K","TiltU","TiltK"]
    lookup={r["id"]:r for r in m}
    bank=[lookup[k] for k in keep]
    for k in "UK":
        bank.append(proposal("C8"+k,lookup["F8U"]["rings7"],k,lookup["B8"+k]["alt"],44.))
    save(dest,dict(created=now(),reference=digest(RULES/"freeze8.json"),menu=bank,primary="C8U",known="C8K",
       status="Post-hoc hypothesis from the first 100 synthetic and BlockR response. Tested separately on 80 fresh towers and 24 fresh 1 m error poses per archival site. No new flight parameters, no optimization on these follow-ups. Do not pool this result into the locked test.",
       rule="Use F8U only if T<44, otherwise identical to frozen B8U (or B8K for known). Test both quality and average energy, including the fraction over budget. No requirement that all cases fall below 85 was met by design.",
       nuisance=digest(RULES/"offset8.json"),cohort=digest(DATA/"confirm8.json")))
def run():
    for op in sys.argv[1:]:
        if op=="lock":
            from anchor8 import reserve
            reserve();lock();continue
        f=read(RULES/"follow8.json")
        assert f["cohort"]==digest(DATA/"confirm8.json") and f["reference"]==digest(RULES/"freeze8.json")
        menu=f["menu"]
        if op=="confirm":runtable("confirm8",menu,"confirm8",units=True,bands=True)
        elif op=="offset":
            from anchor8 import replay
            assert f["nuisance"]==digest(RULES/"offset8.json")
            replay("offset8",menu)
        elif op=="energy":
            from economics7 import evaluate_cost
            evaluate_cost("confirm8",menu,"confirm8")
        elif op=="sizes":
            from size7 import run as fit
            fit("confirm8","follow8","confirm8",["A","MixU","R7U","B8U","B8K","F8U","F8K","C8U","C8K"])
        else:raise ValueError(op)
if __name__=="__main__":run()
