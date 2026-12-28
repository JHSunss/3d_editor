"""Final R8 prediction policy fixed after development on archived R7 cases.
Aggregate outputs and evaluation scripts are not part of the estimator.
"""
from base8 import *
LOCK=A/'policy8.json'
def locked():
    legacy_ok()
    return check(LOCK)
def seal():
    legacy_ok()
    if LOCK.is_file():return locked()
    assert not (C/'reviewed').exists() and not (C/'oriented').exists()
    files=list(BL.rglob('*.py'))+[ROOT/'src'/(x+'.py')for x in (
       'base8','ground8','probe8','support8','budget8','contour8','pool8','retry8','center8','twist8','axis8',
       'fresh8','guard_infer','scenes8','native8','planning8','protocol8')]
    files+=[A/f for f in ('capture.json','geometry.json','native_protocol.json','R7_MANIFEST.txt')]
    save(LOCK,dict(version='r8-a',utc=utc(),sources=codehash(files),
         development='R7 confirm (864), edge_hold (288), external (720 positive + 144 pole). R7 images also rotated to diagnose estimator conditioning. Native R8 pixels, initial contours and R7 registrations were prepared in advance. No performance on R8 cases used to choose the rules.',
         objective='Main comparison: every exposed R7 and R8 option is replayed. At the same 864 starts, reduce the number of menus exposing any accepted position beyond .50 m by >=75%, with a full-success loss <=1 percentage point overall and in both BIM and GS. Report zero as an observation only. The margin is an engineering choice, not a significance test.',
         primary='Main +2 m, same frozen raster sources, unknown 15 cm lateral shift. The input pair is exactly plumb and aligned. No target height, station identity, metric side length or measured drift supplied. The operator is simulated by selecting the FIRST displayed triangle/square of correct type with true center and n-1 reference vertices visible and best-paired corner RMS <=0.20 m. No position editing; an absent option counts against all-start success. Also report overlap>=.50, .15/.25 and any selected button, including wrong shapes.',
         comparison='R7 shows at most 5 original choices before applying its unchanged matcher. R8 runs this matcher before display, shadow-tests additional options in uncertain cases, accepts a maximum of 4 and may offer none. Rank by line evidence and registration. retain is the R8 screen preserving old display order. basic excludes supplementary choices. The raw R7 and each R8 trial retain their own choice. R8 cannot improve a result by user re-selection or inserting reference geometry.',
         secondary='5m rise same xy, 2m with a fresh .015-.34m xy, 288 edge cases, 144 target-outside pairs, 120 unseen synthetic layouts x 6 nominal, including 24 pole layouts with no supported polygon. Report each separately. For non-targets record menus exposing any coordinate, not assumed pilot action. R3 and R4 evaluated separately as image-only; R5 uses frozen drift-aware variant and R6 the original r6a. Same main exposures for the cross-version check.',
         turn='Native re-renderings on 72 different positions x 4, and 2 additional positions per procedural layout sharing transfer camera origins. Primary angle comparison same-heading with relative-only correction vs opposed pair with estimated vertical from its relative rotation axis. Native controls: add an external simulated .15 degree datum, reverse with relative-only correction, no jitter, and a common world-referenced counterexample. Compare with same R7 and R8 menus on the same pair. Not a real yaw or energy test.',
         controls='All exposure/benchmark outcomes reported independently of measurement selection. Simulated gravity datum, attitude and exact translation are available as explicitly identified controls or scoring only. No flight commands. No tuning on locked outcomes.'))
    print('Locked R8',locked()['utc'])
if __name__=='__main__':seal()
