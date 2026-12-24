"""Fetch digest-pinned compile/test inputs for the two supported clients."""
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

HOSTS = {'piston-data.mojang.com', 'libraries.minecraft.net', 'maven.fabricmc.net',
         'cdn.modrinth.com'}

def checked(path, expected):
    with path.open('rb') as stream:
        import hashlib
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError(f'Unexpected SHA-256 for {path.name}')
    return path

def fetch(root, entry):
    url = entry['url']
    parsed = urlsplit(url)
    name = unquote(parsed.path.split('/')[-1])
    if parsed.scheme != 'https' or parsed.hostname not in HOSTS or not name.endswith('.jar') or Path(name).name != name:
        raise ValueError(url)
    cache = root / entry['sha256']
    path = cache / name
    if path.is_file():
        return checked(path, entry['sha256'])
    print('Fetching', name, flush=True)
    for attempt in range(3):
        try:
            req = Request(url, headers={'User-Agent': 'LoranaAurelia/Mistide-Bridge-build'})
            with urlopen(req, timeout=60) as response:
                data = response.read(100_000_000)
            if sha256(data).hexdigest() != entry['sha256']:
                raise ValueError(f'Unexpected SHA-256 for {name}')
            break
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    cache.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)
    return path

def resolve(root):
    lock = json.loads(Path(__file__).with_name('dependencies.lock.json').read_text('utf8'))
    groups = {'26.2': {}, '26.3': {}, 'common': {}}
    for entry in lock:
        path = fetch(root, entry)
        group = groups[entry['group']]
        if path.name in group:
            raise ValueError(f'Duplicate dependency {path.name}')
        group[path.name] = path
    clients = {}
    for version in ('26.2', '26.3'):
        files = groups[version]
        def single(prefix):
            match, = [path for name, path in files.items() if name.startswith(prefix)]
            return match
        clients[version.replace('.', '')] = tuple(single(name) for name in
            ('client.jar', 'iris-fabric-', 'fabric-api-', 'sodium-fabric-'))
    return list(groups['common'].values()), clients
