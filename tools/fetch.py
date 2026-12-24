"""Fetch only pinned build or optional test inputs. Default: inspect local paths."""
from build import ROOT, INPUT, DIGEST
from urllib.request import Request, urlopen
from hashlib import sha512, sha256
import argparse

CDN='https://cdn.modrinth.com/data/'
inputs=[
    (INPUT,'PgdT4v4a/versions/1dD3KC4h/Glimmer-v1.5.2.zip',sha512,DIGEST),
    (ROOT/'.checks/iris-26.3.jar','YL57xq9U/versions/fvZhQOqk/iris-fabric-1.12.3%2Bmc26.3.jar',sha256,'b05f37e8820296bdfcedd79951bc2ed47703289a9c6752d41ec2b533423b15b9'),
    (ROOT/'.checks/iris-1.20.1.jar','YL57xq9U/versions/s5eFLITc/iris-1.7.6%2Bmc1.20.1.jar',sha256,'9eb15e563e0c9ae6eff15b7863f8432dd290cf9f724c7373e9b15b14aa829ed5'),
    (ROOT/'.checks/iris-1.21.1.jar','YL57xq9U/versions/KduFYu4t/iris-neoforge-1.8.14-beta.1%2Bmc1.21.1.jar',sha256,'60d5f8bf52f25e9986440f4a4270a6bd986d9cff994510e1108ac1547063b314')
]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--tests', action='store_true')
    parser.add_argument('--write', action='store_true')
    args=parser.parse_args()
    for path,suffix,check,expected in inputs[:4 if args.tests else 1]:
        print(path,'local' if path.exists() else 'missing')
        if path.exists():
            if check(path.read_bytes()).hexdigest()!=expected:raise ValueError(path)
        elif args.write:
            req=Request(CDN+suffix,headers={'User-Agent':'Mistide-local-build/0.1'})
            with urlopen(req,timeout=30) as resp: data=resp.read(12000000)
            if check(data).hexdigest()!=expected:raise ValueError('Digest mismatch')
            path.parent.mkdir(exist_ok=True)
            with path.open('xb') as f:f.write(data)

if __name__=='__main__':main()
