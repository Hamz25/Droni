#!/usr/bin/env python3
"""Build pinned PyBullet with one compiler worker on 64-bit Linux.

Run inside the Python 3.11 environment used for training. Requires gcc/g++,
setuptools==75.8.2 and wheel. Does not install the resulting wheel automatically.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import urllib.request

VERSION = '3.2.7'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', default='build/pybullet-serial')
    parser.add_argument('--wheelhouse', default='wheelhouse')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    root = Path(args.work).resolve()
    if root.exists():
        raise SystemExit('Work directory already exists; choose a fresh --work path')
    root.mkdir(parents=True)
    with urllib.request.urlopen(f'https://pypi.org/pypi/pybullet/{VERSION}/json', timeout=60) as response:
        metadata = json.load(response)
    source = next(item for item in metadata['urls'] if item['packagetype'] == 'sdist')
    archive = root / 'source.tar.gz'
    with urllib.request.urlopen(source['url'], timeout=60) as response, archive.open('wb') as out:
        shutil.copyfileobj(response, out)
    sha = hashlib.sha256()
    with archive.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            sha.update(chunk)
    if sha.hexdigest() != source['digests']['sha256']:
        raise SystemExit('Source checksum mismatch')
    source_root = root / 'source'
    source_root.mkdir()
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar:
            destination = (source_root / member.name).resolve()
            if not destination.is_relative_to(source_root) or not (member.isfile() or member.isdir()):
                raise SystemExit('Unexpected source archive entry')
            if member.isdir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as src, destination.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
    setup = source_root / f'pybullet-{VERSION}' / 'setup.py'
    text = setup.read_text()
    old = 'N = 2 * multiprocessing.cpu_count()'
    if text.count(old) != 1:
        raise SystemExit('Unexpected build script; refusing an unreviewed patch')
    setup.write_text(text.replace(old, 'N = 1  # Droni: one compiler worker for the 4GB Pi'))
    record = dict(package='pybullet', version=VERSION, source_sha256=sha.hexdigest(),
                  patch='parallel compiler worker count forced to 1',
                  patched_setup_sha256=hashlib.sha256(setup.read_bytes()).hexdigest(),
                  python=sys.version, wheel_built=False)
    (root / 'build-record.json').write_text(json.dumps(record, indent=2))
    if args.prepare_only:
        print('Verified source and serial-build patch prepared:', root)
        return
    wheels = Path(args.wheelhouse).resolve()
    wheels.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CC='gcc', CXX='g++', MAKEFLAGS='-j1')
    subprocess.run([sys.executable, '-m', 'pip', 'wheel', '--no-deps', '--no-build-isolation',
                    str(setup.parent), '--wheel-dir', str(wheels)], env=env, check=True)
    record['wheel_built'] = True
    (root / 'build-record.json').write_text(json.dumps(record, indent=2))
    print('Wheel built; install it from', wheels, 'before installing Brain/requirements.txt')


if __name__ == '__main__':
    main()
