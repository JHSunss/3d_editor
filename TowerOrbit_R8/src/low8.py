"""Second factorial ground sweep. Do not read hold-outs."""
from pilot8 import *
def register():
    q=historical(["R7U"])[0]
    menu=historical(["MixU","R7U"])
    for n,r in [(24,14.),(24,15.),(26,15.),(28,14.),(28,15.),(28,16.),(30,15.),(28,15.5)]:
        for z in [7.,7.5,8.]:
            for p in [-12.,-15.,-17.,-19.,-20.,-21.,-22.,-23.,-24.,-27.]:
                b=bottom(n,r,z,p)
                if b==q["rings7"][-1]:continue
                m=copyrule(q,"G8"+str(len(menu)).zfill(3));m["rings7"][-1]=b;menu.append(m)
    save(RULES/"low8.json",dict(menu=menu,reason="Does the bottom circle pitch also support the high shaft and cable? R7 upper geometry, lower counts and pitch crossed."))
def sweep():
    if not (RULES/"low8.json").exists():register()
    train7("low8",read(RULES/"low8.json")["menu"])
if __name__=="__main__":sweep()
