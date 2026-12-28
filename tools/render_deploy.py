"""Render tracked deployment templates locally without modifying the checkout."""
import ipaddress
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / 'private'


def settings(config):
    network = ipaddress.IPv4Network(config['lan'])
    web = ipaddress.IPv4Address(config['web_ip'])
    immich = ipaddress.IPv4Address(config['immich_ip'])
    if web == immich or web not in network or immich not in network:
        raise ValueError('Choose two different hosts on the configured LAN.')
    for key in ('mount', 'nas_export'):
        value = config[key]
        if not re.fullmatch(r'(/[a-zA-Z0-9._-]+)+', value) or {'.', '..'} & set(value.split('/')):
            raise ValueError(f'Invalid absolute path for {key}')
    return {
        '192.0.2.10': str(web),
        '192.0.2.20': str(immich),
        '192.0.2.0/24': str(network),
        '/mnt/example-media': config['mount'],
        '/example/media': config['nas_export'],
    }


def main():
    values = settings(json.loads((PRIVATE / 'home.json').read_text()))
    pattern = re.compile('|'.join(map(re.escape, values)))
    files = subprocess.check_output(
        ['git', 'ls-files', '-z', '--', 'deploy/'], cwd=ROOT, text=True
    ).strip('\0').split('\0')
    output = Path(tempfile.mkdtemp(prefix='deploy-', dir=PRIVATE))
    for name in files:
        source = ROOT / name
        target = output / source.relative_to(ROOT / 'deploy')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(pattern.sub(lambda match: values[match[0]], source.read_text()))
        target.chmod(source.stat().st_mode & 0o700)
    print(output)


if __name__ == '__main__':
    main()
