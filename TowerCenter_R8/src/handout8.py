"""Export additional angle controls and the old exposure neighbourhood example."""
from base8 import *
import shutil
from brief8 import ledger
def main():
    out=ROOT/'examples';out.mkdir(exist_ok=True)
    for key in ['lower','same','return','world']:
        shutil.copyfile(C/f'native/turn/v/y060/{key}.jpg',out/(key+'.jpg'))
    for level in [0,2]:
        shutil.copyfile(C/f'localstress/f/c0_01/{level}.jpg',out/('local_'+str(level)+'.jpg'))
    data={}
    for name in ['same','world','reverse']:
        r=next(q for q in ledger(name)if q['arm']=='v'and q['id']=='y060')
        data[name]=dict(n=r['n'],pos=r['truth'],angle=r['alignment']['estimated_deg'],
           ranks=r['menus']['r8b'],first_err=r['cards'][r['menus']['r8b'][0]-1]['error_m'])
    save(out/'check.json',data)
    print(data)
if __name__=='__main__':main()
