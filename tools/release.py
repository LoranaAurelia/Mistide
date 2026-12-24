"""Build and inspect one component in a clean checkout. Never publishes directly."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def run(script, *arguments):
    subprocess.run([sys.executable, '-B', script, *arguments], cwd=ROOT, check=True)


def build(component, tag):
    shader = component == 'shader'
    metadata = json.loads((ROOT/'bridge/resources/fabric.mod.json').read_text('utf8'))
    version = (ROOT/'VERSION').read_text().strip() if shader else metadata['version']
    expected = f'{component}-v{version}'
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version) or (tag and tag != expected):
        raise SystemExit(f'Expected {expected}, received {tag}')
    if shader:
        run('tools/fetch.py', '--write')
        run('tools/build.py', '--write')
        name = f'Mistide-{version}.zip'
        title = f'Mistide {version}'
    else:
        run('bridge/build.py', '--locked', '--write')
        name = f'Mistide-Skyblock-Bridge-{version}.jar'
        title = f'Mistide Skyblock Bridge {version}'
    asset = ROOT/'dist'/name
    with zipfile.ZipFile(asset) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or z.testzip() or z.read('LICENSE') != (ROOT/'LICENSE').read_bytes():
            raise ValueError('Invalid archive or missing license')
        if shader:
            from build import bundle, pack
            if asset.read_bytes() != bundle(pack()):
                raise ValueError('Pack differs from source')
            for path in ('shaders/shaders.properties', 'shaders/world0/final.fsh',
                         'shaders/lang/zh_cn.lang', 'shaders/lang/en_us.lang', 'LICENSE-Glimmer.txt'):
                z.getinfo(path)
            if any(not n.endswith(('.md','.txt','.lang','.properties','.glsl','.vsh','.fsh')) and n != 'LICENSE' for n in names):
                raise ValueError('Unexpected shader archive content')
        else:
            if json.loads(z.read('fabric.mod.json')) != metadata:
                raise ValueError('Invalid mod metadata')
            for path in ('dev/mistide/skyblock/BridgeClient.class','dev/mistide/skyblock/Backend262.class',
                         'dev/mistide/skyblock/Backend263.class','mistide-skyblock-pipelines.txt'):
                z.getinfo(path)
            for path in names:
                if path not in ('LICENSE','fabric.mod.json','mistide-skyblock-pipelines.txt') and not re.fullmatch(
                        r'dev/mistide/skyblock/[A-Za-z0-9_$]+\.class', path):
                    raise ValueError(f'Unexpected mod file {path}')
    digest = sha256(asset.read_bytes()).hexdigest()
    line = f'{digest}  {name}\n'
    checksum = asset.with_name(name+'.sha256')
    if not checksum.exists():
        with checksum.open('x', encoding='ascii', newline='\n') as f:
            f.write(line)
    if checksum.read_text() != line:
        raise ValueError('Stale checksum')
    print(line)
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf8') as f:
            for k,v in dict(tag=expected,title=title,asset=name,component=component,
                            latest='true' if shader else 'false').items():
                print(f'{k}={v}',file=f)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('component', choices=['shader','bridge'])
    parser.add_argument('--tag',default='')
    args=parser.parse_args()
    build(args.component, args.tag)
