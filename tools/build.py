"""Deterministic pack builder. Reads only selected MIT Glimmer source files.
Python 3.11, stdlib. Existing artifacts are never overwritten.
"""
from pathlib import Path
import hashlib
import zipfile
import argparse
import re
import io

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'upstream/Glimmer-v1.5.2.zip'
DIGEST = 'f6ed05514c3d2d2e380d1a891e4ed555cb41ccad61a80f041e10ccbf38928a64fce10a40cc5ea20518465a93cee888b7d680f5740ac3797500974d94bf3f2fa2'
DIMS = {'world0':'OVERWORLD','world-1':'NETHER','world1':'END_SKY','commonworld':'OTHER_WORLD',
        'mine':'OTHER_WORLD MINING','orbit':'OTHER_WORLD SPACE'}
GEO = {
    'gbuffers_basic':'MARKER_FILL',
    'gbuffers_textured':'UNLIT',
    'gbuffers_textured_lit':'PARTICLE',
    'gbuffers_terrain':'SURFACE BLOCKS OUTPUT_LIGHT',
    'gbuffers_water':'SURFACE BLOCKS FLUID',
    'gbuffers_block':'SURFACE OUTPUT_LIGHT',
    'gbuffers_entities':'SURFACE MOB OUTPUT_LIGHT',
    'gbuffers_entities_translucent':'SURFACE MOB LABEL_LAYER',
    'gbuffers_entities_glowing':'SURFACE MOB OUTPUT_LIGHT',
    'gbuffers_hand':'SURFACE HAND OUTPUT_LIGHT',
    'gbuffers_hand_water':'SURFACE HAND',
    'gbuffers_armor_glint':'GLINT',
    'gbuffers_spidereyes':'UNLIT',
    'gbuffers_beaconbeam':'UNLIT',
    'gbuffers_weather':'WEATHER',
    'gbuffers_lightning':'PLAIN UNLIT',
    'gbuffers_line':'PLAIN UNLIT',
    'clrwl_gbuffers':'SURFACE COLORWHEEL OUTPUT_LIGHT',
}
POST = {'deferred':'quarter', 'composite':'seed','composite1':'spill','composite2':'halo','final':'finish'}
ROOM = {'deferred1':'indirect','deferred2':'resolve'}
GRID = dict(zip(('prepare','prepare1','prepare2','prepare3'),('GRID_SEED','GRID_X','GRID_Y','GRID_Z')))

def vendor():
    if hashlib.sha512(INPUT.read_bytes()).hexdigest()!=DIGEST:
        raise ValueError('Unexpected Glimmer archive')
    with zipfile.ZipFile(INPUT) as z:
        def get(path):
            return z.read('shaders/'+path).decode('utf-8-sig').replace('\r\n','\n')
        m=get('lib/common/material.glsl')
        m=m.replace('Material material;', 'Material material = waterMaterial;')
        m=re.sub(r'(#define [A-Z_]+ [0-9]+)$', r'\1u',m, flags=re.M)
        m=m.replace('int(specularData.g * 255 + 0.5) - 229;', 'uint(specularData.g * 255.0 + 0.5) - 229u;')
        m=m.replace('specularData.g <= 229.0 / 255.0','specularData.g * 255.0 < 229.5')
        m=m.replace('specularData.b <= 0.25','specularData.b * 255.0 < 64.5')
        m=m.replace('specularData.b * 4.0','specularData.b * (255.0 / 64.0)')
        m=m.replace('(specularData.b - 0.25) * 4.0 / 3.0','(specularData.b * 255.0 - 64.0) / 191.0')
        m=m.replace('specularData.a < 1.0 ? specularData.a : 0.0','specularData.a * 255.0 < 254.5 ? specularData.a * (255.0/254.0) : 0.0')
        # Preserve 1.20.1 grass alias, avoid changing arbitrary modded models.
        lines=[]
        for line in get('block.properties').splitlines():
            if not line.startswith('block.'): continue
            code=int(line.split('=')[0][6:])
            if code in (1003,1007,1008,1010,1023,1024,1025,1026): continue
            if code==1006:
                line+=' minecraft:grass'
            if code==1001:
                line='block.1001 = minecraft:water minecraft:bubble_column'
            if code==1017:
                line='block.1017 = minecraft:redstone_torch:lit=true minecraft:redstone_wall_torch:lit=true'
            if code==1027: line='block.1027 = minecraft:campfire:lit=true'
            if code==1028: line='block.1028 = minecraft:soul_campfire:lit=true'
            lines.append(line)
        lines+=['block.1030 = minecraft:sea_lantern minecraft:end_rod minecraft:beacon',
                'block.1031 = minecraft:glowstone minecraft:shroomlight minecraft:redstone_lamp:lit=true',
                'block.1032 = minecraft:amethyst_cluster']
        ores=[prefix+kind+'_ore' for prefix in ('','deepslate_') for kind in ('coal','iron','copper','gold','redstone','lapis','diamond','emerald')]
        lines.append('block.1033 = '+' '.join('minecraft:'+block for block in ores+['nether_gold_ore','nether_quartz_ore']))
        dyes='white orange magenta light_blue yellow lime pink gray light_gray cyan purple blue brown green red black'.split()
        lines.append('block.1034 = '+' '.join('minecraft:'+dye+'_stained_glass'+suffix for dye in dyes for suffix in ('','_pane')))
        lines.append('block.1035 = minecraft:cave_vines:berries=true minecraft:cave_vines_plant:berries=true')
        return {'LICENSE-Glimmer.txt':z.read('LICENSE').decode(),
                'shaders/colorwheel.properties':get('colorwheel.properties'),
                'shaders/lib/material.glsl':m,
                'shaders/block.properties':'# Adapted from Glimmer 1.5.2 (MIT)\n'+'\n'.join(lines)+'\n'}

def pack():
    out=vendor()
    for path in sorted((ROOT/'src').rglob('*')):
        if path.is_file() and path.suffix in ('.glsl','.properties','.lang'):
            out['shaders/'+path.relative_to(ROOT/'src').as_posix()]=path.read_text(encoding='utf-8')
    for file in ('LICENSE','CREDITS.md','README.md'):
        if (ROOT/file).exists(): out[file]=(ROOT/file).read_text(encoding='utf-8')
    props=out['shaders/shaders.properties']
    for folder,dimension in DIMS.items():
        if folder=='world0':
            for ext,stage in [('vsh','VERTEX'),('fsh','FRAGMENT')]:
                out[f'shaders/{folder}/shadow.{ext}']=(
                    '#version 330 compatibility\n#define OVERWORLD\n#define '+stage+
                    '\n#include "/program/shadow.glsl"\n')
                out[f'shaders/{folder}/shadow_entities.{ext}']=(
                    '#version 330 compatibility\n#define OVERWORLD\n#define '+stage+
                    '\n#include "/program/player_capture.glsl"\n')
        props+=f'\nprogram.{folder}/deferred.enabled=WATER_SSR\n'
        props+=f'program.{folder}/composite.enabled=COLOR_SPILL || SOFT_BLOOM || LENS_GLOW\n'
        props+=f'program.{folder}/composite2.enabled=LENS_GLOW\n'
        props+=f'program.{folder}/composite1.enabled=COLOR_SPILL\n'
        post=POST | ROOM | dict.fromkeys(GRID,'grid_filter') if folder=='world0' else POST
        if folder in ('world1','world-1'):
            post=post | {'deferred3':'dimension_background'}
        if folder=='world0':
            for key in GRID:
                props+=f'program.world0/{key}.enabled=WORLD_LAMPS && TERRAIN_SHADOWS && ROOM_LIGHTING\n'
        for key in [*GEO,*post,'gbuffers_skybasic','gbuffers_skytextured']:
            for ext in ('vsh','fsh'):
                flags=[*dimension.split(),'VERTEX' if ext=='vsh' else 'FRAGMENT']
                if key in GEO:
                    flags.extend(GEO[key].split())
                    file='line' if key in ('gbuffers_line','gbuffers_basic') else 'geometry'
                elif key in post:
                    if key in GRID: flags.append(GRID[key])
                    file='quad' if ext=='vsh' else post[key]
                else:
                    file='sky'
                    if key.endswith('textured'): flags.append('SKY_TEXTURE')
                defs=''.join('#define '+v+'\n' for v in flags)
                out[f'shaders/{folder}/{key}.{ext}']='#version 330 compatibility\n'+defs+f'#include "/program/{file}.glsl"\n'
    out['shaders/shaders.properties']=props
    # GLSL permits a splat constructor, Iris' directive parser does not.
    for key,body in out.items():
        if not key.endswith(('.glsl','.fsh')): continue
        for match in re.finditer(r'const\s+vec4\s+(\w+ClearColor)\s*=\s*vec4\(([^)]*)\)',body):
            if len(match[2].split(','))!=4:
                raise ValueError(f'{key}: {match[1]} requires 4 explicit components')
    for name,source in out.items():
        if name.endswith(('.glsl','.vsh','.fsh')):
            for inc in re.findall(r'^#include "([^"]+)"',source,re.M):
                if 'shaders'+inc not in out:raise KeyError((name,inc))
    return out

def bundle(files):
    bio=io.BytesIO()
    with zipfile.ZipFile(bio,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name,(2025,1,1,0,0,0)),data.encode(),compress_type=zipfile.ZIP_DEFLATED)
    data=bio.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
    return data

def save_new(path,data,write):
    print(path,len(data),hashlib.sha256(data).hexdigest())
    if path.exists():
        if path.read_bytes()==data: return
        raise FileExistsError(f'{path}: select a new version')
    if write:
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb') as f: f.write(data)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--version',default=(ROOT/'VERSION').read_text().strip())
    parser.add_argument('--write',action='store_true',help='default is dry run')
    args=parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9._-]+',args.version)
    files=pack()
    print(len(files),'archive entries;', 'writing' if args.write else 'dry run')
    save_new(ROOT/'dist'/('Mistide-'+args.version+'.zip'),bundle(files),args.write)
