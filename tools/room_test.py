"""Offscreen comparisons for contact, bounce, and the low-light stream fixture."""
from scene_check import Test, run, vault, np, Path, argparse, time

def test(game,pack):
    g=Test(game,pack,640,360)
    opts='shaders/lib/options.glsl'
    source=g.files[opts]
    reference=run(g,'vault','quality')[:,:,:3].astype(int)
    for control in ('CONTACT_GAIN','BOUNCE_GAIN'):
        g.files[opts]=source.replace('#define '+control+' 1.0','#define '+control+' 0.0')
        g.program.cache_clear()
        alt=run(g,'vault','quality')[:,:,:3].astype(int)
        delta=(alt-reference)*(1 if control=='CONTACT_GAIN' else -1)
        changed=int((delta.max(axis=2)>=2).sum())
        print(control,changed,'pixels changed by >=2, peak',int(delta.max()))
        assert changed>50 and delta.max()>=3
    g.files[opts]=source
    g.program.cache_clear()
    for mode in ('default','quality'):
        for case in ('well_near','well','well_far','well_side','well_dark','well_cold'):
            vault(g,case,mode)
            worst=0
            for i in range(12):
                g.ints['frameCounter']=i
                g.floats['frameTimeCounter']=46.+i*.43
                region=g.frame()[80:278,290:348,:3].astype(int)
                # A saturated chromatic fringe is measurable even against
                # dark backgrounds. Track the uninfluenced parts separately.
                upper=region[:50]
                lower=region[134:]
                for patch in (upper,lower):
                    worst=max(worst,int(np.max(np.ptp(patch,axis=2))))
                time.sleep(.016)
            print(mode,case,'peak RGB spread outside lamp center',worst,flush=True)
        a=run(g,'well',mode)
        b=run(g,'well_mixed',mode)
        assert np.array_equal(a,b),mode
    diagnostic=run(g,'well_mixed','water_test')
    assert diagnostic[235,320,1]>160 and diagnostic[130,320,1]<100
    print('PASS controls, mixed water IDs, diagnostic colors. Inspect images for artifacts.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--game',type=Path,required=True)
    parser.add_argument('--pack',type=Path,required=True)
    a=parser.parse_args()
    test(a.game,a.pack)
