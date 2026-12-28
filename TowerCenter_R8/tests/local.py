"""Exercise every orientation entry point using local, exported image pairs."""
from pathlib import Path
import sys,math,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from pair import evaluate,load_image,confirm
from twist8 import rotation,corrections,degrees
import numpy as np
def main():
    ex=root/'examples'
    args=[np.array([962.0527272727272,536.329090909091]),1350.2872727272727,2.]
    x=load_image(ex/'lower.jpg')
    for i in [-1.5,-.7,0.,.9,1.5]:
        B=rotation([.28,i,0.])
        for theta in [177,179.2,180,180.8,183]:
            Z=rotation([0.,0.,theta])
            Q,S=corrections(B@Z@B.T)
            assert degrees(Q@B)<5.e-6 and degrees(S@B@Z)<5.e-6
    for key in ['same','reverse','world']:
        y=load_image(ex/(('return'if key=='reverse'else key)+'.jpg'))
        im,out,info=evaluate(x,y,*args,mode='parallel' if key=='same'else 'opposite')
        est=confirm(out,1);expected=json.loads((ex/'check.json').read_bytes())[key]
        assert expected['ranks']==[z['box']['rank']for z in out]
        assert abs(expected['first_err']-math.dist(est['first'],expected['pos']))<.0002
        print(key,expected['first_err'],'m',flush=True)
    ex1=load_image(ex/'local_0.jpg');ex2=load_image(ex/'local_2.jpg')
    _,orig,_=evaluate(ex1,ex2,*args)
    _,adj,info=evaluate(ex1,ex2,*args,multi_review=True)
    assert info['review'] and info['review']['peak']==orig[0]['box']['rank']
    assert all(z['box']['rank']!=info['review']['peak']for z in adj)
    print('Optional review example OK',len(orig),len(adj),flush=True)
    assert confirm(orig,0)is None
    for cmd in [lambda:evaluate(x,x,*args),lambda:evaluate(x,y,*[args[0],0.,2.]),lambda:evaluate(x,y,*[args[0],args[1],0.]),lambda:evaluate(x,y,*args,mode='aligned',plumb=(.1,.2)),lambda:confirm(orig,len(orig)+1)]:
        try:cmd()
        except ValueError:pass
        else:raise ValueError('Invalid input accepted')
    _,nothing,_=evaluate(np.zeros_like(x),np.ones_like(x)*127,*args)
    assert not nothing
    print('Calibrated pairs, no selection, invalid input and blank observations OK',flush=True)
if __name__=='__main__':main()
