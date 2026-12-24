"""Run with --game <instance> --old <0.3.2.zip> --pack <new.zip>.
Uses generated atlas sentinel colors in offscreen OpenGL. No client interaction.
"""
from pathlib import Path
import argparse, time
from scene_check import Test, canal, run, np, encode_png, ROOT

def different(a,b):
    return np.count_nonzero(np.any(a!=b,axis=2))

def save(name,px):
    if not args.write:return
    path=out/(name+'.png')
    blob=encode_png(px.shape[1],px.shape[0],px.tobytes())
    if path.exists():
        assert path.read_bytes()==blob, path
        return
    with path.open('xb') as f:f.write(blob)

def check_water(g,old):
    tex=g.blocktex('water_still',True)
    original=tex[0]
    palette=[(245,30,45,255),(36,218,10,255),(45,78,242,255),(236,173,34,255)]
    maps=[g.newtex(16,16,bytes(c for y in range(16) for x in range(16)
                  for c in palette[(y//2+x//4+j)%4])) for j in (0,1)]
    changes=[]
    baseline=[]
    for index,t in enumerate(maps):
        tex[0]=t
        for i in range(12):
            if i:prev,eye=g.view,g.eye
            canal(g,'quality',i*.39,high=i>=9)
            g.ints['frameCounter']=i
            if i:
                g.prevView=prev
                g.vecs['previousCameraPosition']=eye
            frame=g.frame()
            if index:changes.append(int(different(baseline[i],frame)))
            else:baseline.append(frame)
            time.sleep(.022)
    save('old' if old else 'new',baseline[0])
    tex[0]=original
    print('Atlas substitution, changed pixels per camera',changes,flush=True)
    if old:
        assert max(changes)>100
        return
    assert not any(changes)
    canal(g,'quality')
    enabled=g.frame()
    path='shaders/lib/options.glsl'
    before=g.files[path]
    g.files[path]=before.replace('//#define WATER_SSR','// SSR off')
    g.program.cache_clear()
    disabled=g.frame()
    print('SSR enabled vs disabled',different(enabled,disabled))
    assert different(enabled,disabled)>200
    g.files[path]=before
    g.program.cache_clear()

def focus(g):
    g.setup('world0',(0.,1.,0.),(0.,1.,-10.),'quality',sky=0)
    for x in range(-31,31):
        for y in range(-6,7):
            g.box('stone_bricks' if x%2 else 'birch_planks',x,y,-21,1,1,0,sky=0,block=.73)
    g.box('oak_log',-3.2,.1,-4,1,2,0,sky=0,block=.7)
    return g.frame()

def offscreen(g):
    # Cold start looking away. Swap only the dyes, then remove lamps and
    # turn off the grid. The lightmap and visible geometry stay unchanged.
    key='shaders/lib/options.glsl'
    original=g.files[key]
    for tier in ('default','balanced'):
        assert different(run(g,'back',tier),run(g,'back_swap',tier))==0
    reference=run(g,'back','quality')
    swapped=run(g,'back_swap','quality')
    delta=reference[:,:,:3].astype(float)-swapped[:,:,:3].astype(float)
    for name,roi in [('floor',delta[0:96,48:182]),('wall',delta[200:320,98:207])]:
        shift=roi.mean(axis=(0,1))
        print(name,'RGB dye delta',shift.round(2))
        assert shift[0]>3 and shift[2]<-2
    empty=run(g,'back_empty','quality')
    assert different(run(g,'back','quality'),reference)==0
    g.files[key]=original.replace('//#define WORLD_LAMPS','// disabled')
    g.program.cache_clear()
    assert different(empty,run(g,'back_empty','quality'))==0
    control=run(g,'back','quality')
    assert different(control,run(g,'back_swap','quality'))==0
    assert different(control,reference)>10000
    save('gridoff',control)
    g.files[key]=original
    g.program.cache_clear()

def optics(g):
    key='shaders/lib/options.glsl'
    original=g.files[key]
    on=run(g,'works','quality')
    clear=run(g,'clear','quality')
    lit=run(g,'windows','quality')
    dark=run(g,'unlit','quality')
    default_dof='shaders/world0/prepare.fsh' in g.files
    initial=focus(g)
    for opt in ('GLASS_LIGHT','LENS_GLOW','LENS_DOF'):
        g.files[key]=original.replace('//#define '+opt,('#define '+opt if opt=='LENS_DOF' and not default_dof else '// disabled'))
        g.program.cache_clear()
        if opt=='GLASS_LIGHT':
            plain=run(g,'windows','quality')
            save('glassoff',plain)
            assert different(clear,run(g,'clear','quality'))==0
            assert different(dark,run(g,'unlit','quality'))==0
            assert different(lit,plain)>2000
            print('Glass lit / clear / unlit deltas',different(lit,plain),0,0)
        elif opt=='LENS_GLOW':
            off=run(g,'works','quality')
            save('halooff',off)
            assert different(on,off)>100
            print('Lens glow delta',different(on,off))
        else:
            normal,blurred=(focus(g),initial) if default_dof else (initial,focus(g))
            assert different(normal[150:210,290:350],blurred[150:210,290:350])==0
            assert different(normal,blurred)>500
            print('DOF delta, center',different(normal,blurred),0)
            save('dofon',blurred)
            save('dofoff',normal)
    g.files[key]=original
    g.program.cache_clear()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('game','old','pack'):parser.add_argument('--'+arg,type=Path,required=True)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    out=ROOT/'reports'/(args.pack.stem+'-optics')
    print(out.resolve(),out.exists())
    if args.write:out.mkdir(exist_ok=True)
    for pack in (args.old,args.pack):
        g=Test(args.game,pack,640,360)
        check_water(g,pack==args.old)
    if 'shaders/world0/prepare.fsh' in g.files:offscreen(g)
    optics(g)
    print('PASS')
