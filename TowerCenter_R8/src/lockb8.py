"""No changes to R8-A. One specified repair, a separate confirmation batch."""
from protocol8 import *
B=A/'policy8b.json'
def locked_b():
    locked()
    return check(B)
def freeze():
    if B.exists():return locked_b()
    assert not (C/'reviewed/repeat8').exists()
    files=[A/'policy8.json',A/'repeat8.json']+[ROOT/'src'/f for f in ('consensus8.py','repeat8.py','lockb8.py','review8.py','attitude8.py','tables8.py','cross8.py')]
    save(B,dict(version='r8-b',utc=utc(),sources=codehash(files),
       reason='R8-A showed one risky option on f z8107 and one on V8-T4-22 u1. In both, an unsupported small foreground hypothesis defeated two independently measured primary candidates. Their reuse is diagnostic only.',
       test='216 additional sealed poses, 864 exposures pairs across four renderings with +2m vertical and unknown .15m horizontal. Scores for R7, A, B on the same starts. No new estimators or menu thresholds, just prefer an independently supported scale over a higher isolated one. Primary endpoint is risk and all-start hit difference relative to R7, A vs B reported separately. Other cohorts are supplementary and are never pooled as independent sites.',
       rule='Distinct low/high first detections with individual evidence, same type, opposite-view fit <=.15, measured centre discrepancy <=.12 m, log contraction dissimilarity <=.03, polygon displacement <=.20 m. Ignore scales exceeding this consensus divided by .94 only in the absence of another mutually supported higher scale. No substitution of reference coordinates.'))
    print('Locked B',locked_b()['utc'])
if __name__=='__main__':freeze()
