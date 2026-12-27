"""Record the release rule before running the independent comparisons."""
from base6 import *
from jobs6 import FINAL,R5FILES,extra_cases,verify_lock
def lock(batch,part):
    assert not batch.startswith('dev') and part!='old'
    name=A/f'lock_{batch}.json'
    if name.exists():
        verify_lock(batch,part);return
    extra_cases('old');extra_cases(part)
    desc=read(A/f'{part}.json')
    for path,digest in desc['source_hashes'].items():
        assert sha(S/path)==digest,path
    # No new validation images have been run through this matcher in this study yet.
    assert not (C/'raw'/batch).exists()
    scripts=FINAL+R5FILES+['src/base6.py','src/lock6.py','src/corpus6.py','src/jobs6.py','src/score6.py',
       'design/old.json',f'design/{part}.json',f'design/{part}_aux.json','design/old_aux.json']
    out=dict(batch=batch,utc=utc(),parts=['old',part],hash={p:sha(ROOT/p) for p in scripts},
          design='Original R5 poses are for development and regression. Only new random poses in the designated test batch are fresh. No learning or model IDs in image matching. No realized drift provided.',
          primary='2 m vertical change, 15 cm hidden lateral motion. A success is an accepted horizontal estimate within 0.50 m. No increase in the number of wrong acceptances is not enough: the target count is zero. R6 hits must be at least R5 hits in each of BIM and GS, with the same clicks. 5 m is evaluated in parallel.',
          secondary='Per-arm results, 10/25 cm thresholds, and all starts including missing candidates. At 2 per cell: additional 5/30 cm motion, exposure +16% and +6 or -16% and -6 on the second frame at 15 cm plus JPEG 82, as well as invalid second observations under 2 m. Frozen thresholds throughout.',
          inputs='Two static nadir frames, selected unmodified polygon, intrinsics, signed positive rise. No true tower distance, tower type, tower dimensions, actual lateral shift or GNSS.',
          primary_rejection='No motion, weak flow, inconsistent exposure, geometry or motion sensitivity, weak appearance, a competitive peak outside 30 cm separation, cue/edge instability, insufficient coverage, weak normal derivative.',
          control='Duplicated first frame, unrelated view from the same site, or a second image with the tower region removed. These negative controls have a separate denominator and cannot count as positioning successes.',
          scene_warning='Only two structures, two GS versions of BlockR. Rendered, static, precisely rectified. Simulated first click. These conditions cannot establish a population safety guarantee.')
    save(name,out)
    print('Locked',out['utc'],batch,sha(name))
if __name__=='__main__':lock(*sys.argv[1:3])
