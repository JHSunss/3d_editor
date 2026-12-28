"""Additional full-circle R8 controls. Fixed menu, no equipment locations, no station-wise choices."""
from pilot8 import *
def gen():
    # Base load controls: repeat the identical upper camera rays and vary the last ring only.
    base=historical(["R7U"])[0];out=[]
    for alt in [4.5,5.5,6.5,7.5,8.5,9.5,10.5]:
        for pitch in [-20,-24,-27,-30,-33,-36]:
            b=bottom(28,15,alt,pitch)
            if b==base["rings7"][-1]:continue
            q=copyrule(base,"B8"+str(len(out)).zfill(3));q["rings7"][-1]=b
            out.append(q)
    save(RULES/"bottom8.json",dict(menu=historical(["MixU","R7U"])+out,scope="Same 74 stops, 102 frames, 15 m base radius and -0.5 station phase. Change base relative height and pitch only."))
    # Crest options designed to lift the high-geometry deficit while keeping the middle's descending sweep.
    heads=[(12,10.,3,-39,4),(14,11.,3,-42,4),(14,12.,3,-40,4),(16,14.,5,-44,0),(12,12.,4,-42,4),
              (12,11.,3,-41,4),(12,10.,3,-36,4),(12,12.,4,-46,4)]
    sides=[(20,12.,-6.5,-11,2,0),(20,12.,-6.5,-14,2,.5),(18,13.,-6,-16,4,0),
           (20,13.,-6.5,-12,2,0),(18,12.,-5.5,-11,2,0),(18,11.,-5.5,-11,2,0),
           (18,12.,-6,-14,2,.5),(16,12.,-6,-16,2,0)]
    mids=[(20,14,-13.5,7,-2,-.88,-49),(22,14,-13,9,-4,-.88,-49),(24,14,-13.5,10,-4,-.9,-49),
          (22,14,-13,8,-2,-.94,-48),(24,14,-13,10,-2,-1.2,-48),(24,14,-14,9,-2,-1.06,-52),
          (22,13,-13.5,5,-2,-.88,-49),(20,13,-13,6,-2,-.88,-51)]
    def unite(i,j,k,mode,base,variant):
        a,b,c,d,e=heads[i];head=layer(a,b,c,d,span=e)
        a,b,c,d,e,f=sides[j];side=layer(a,b,c,d,span=e,phase=f)
        if variant=="paired":
            # One extra downward exposure at uniform angular intervals at the side sweep.
            side.update(every=a//4 if a%4==0 else a//3,second=-45,start=0)
        if variant=="taper":side.update(dr=-2)
        n,r,z,sp,dr,x,p=mids[k]
        mid=core(n,r,z,sec=p,span=sp,dr=dr,gx=x)
        if mode=="K":
            mid.update(gh=-.56,gx=.30*x,bx=-.075,ph=-.294)
            if variant=="follow":side.update(gh=-.18,ph=-.5)
        bank=[head,side,mid,base]
        return bank
    menu=[];seen=set()
    rng=np.random.default_rng(8155234)
    def make(i,j,k,mode,base,v):
        a=unite(i,j,k,mode,base,v)
        h=json.dumps(a,sort_keys=True)
        if h in seen:return
        seen.add(h);menu.append(proposal("C8"+mode+str(len(menu)).zfill(4),a,mode))
    for mode in "UK":
        for i,j,k in [(1,0,1),(2,0,1),(0,1,1),(5,1,0),(1,1,3),(2,2,2),(4,0,3),(6,3,0),(5,4,1),(7,4,2),(3,2,2),(4,5,6)]:
            for v in ["plain","paired","taper","follow"]:
                for n in [24,28]:make(i,j,k,mode,bottom(n),v)
        for _ in range(200):
            i,j,k=map(int,rng.integers(0,8,3))
            n=int(rng.choice([24,26,28]))
            make(i,j,k,mode,bottom(n),str(rng.choice(["plain","taper","paired","follow"])))
    picked,budget=viability(menu,93.5,lo=24.5)
    save(RULES/"crest8.json",dict(menu=ctrl()+picked,aim="compact, full, tapered or shared cadence upper view and R7 descending mid. No hardware input."))
    table(OUT/"crest8_budget.csv",budget);print("Generated",len(out),len(picked),flush=True)
if __name__=="__main__":
    if not (RULES/"crest8.json").exists():gen()
    for s in sys.argv[1:]:
        if s=="base":runtable("learn7",read(RULES/"bottom8.json")["menu"],"base8",units=False,bands=False)
        if s=="study":runtable("study8",read(RULES/"bottom8.json")["menu"],"basecheck8",units=False,bands=False)
        if s=="archive":probe("crest8",quota=640,boost=1152)
        if s=="learn":train7("crest8",read(RULES/"crest8.json")["menu"])
