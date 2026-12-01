#!/usr/bin/env python3
"""Create a portable inference ZIP from an already exported model bundle."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Brain/src'))
from policy import Policy

README = '''# Droni companion — offline inference package
This package has inference code and a complete exported model. It has no training
framework or live flight-controller adapter. It does not arm or fly a drone.
Keep sensor/flight integration subject to the full project's deployment guide.

On the Pi, use a 64-bit OS and Python compatible with numpy==1.26.4. Python 3.11
is the tested baseline; do not copy a server virtualenv to an ARM computer.

From this directory:
    python3.11 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python src/benchmark.py --bundle model
    python src/shadow.py --bundle model --input examples/shadow.jsonl --output shadow.jsonl

Example records are synthetic. Replace them with calibrated sensor records only
after implementing and verifying the observation contract. model/manifest.json
identifies the originating generation. Smoke models are not navigation-qualified.
A GPU-trained actor can be evaluated on the Pi CPU using this NumPy runtime.
'''


def package(bundle, output):
    bundle, output = Path(bundle).resolve(), Path(output).resolve()
    policy = Policy(bundle)  # verifies schema and all published model hashes
    if output.exists():
        raise FileExistsError('Companion ZIP exists; choose a fresh version name')
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix='.companion-', suffix='.zip', dir=output.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(temp_name, 'w', zipfile.ZIP_DEFLATED) as z:
            prefix = 'DroniCompanion/'
            for name in ['config.py', 'policy.py', 'safety.py', 'shadow.py', 'benchmark.py']:
                z.write(ROOT / 'Brain/src' / name, prefix + 'src/' + name)
            names = set(policy.manifest['sha256']) | {'manifest.json', 'parity.json'}
            for name in sorted(names):
                if Path(name).name != name:
                    raise ValueError('Unexpected bundle path')
                z.write(bundle / name, prefix + 'model/' + name)
            z.write(ROOT / 'examples/shadow.jsonl', prefix + 'examples/shadow.jsonl')
            z.write(ROOT / 'Brain/requirements-companion.txt', prefix + 'requirements.txt')
            z.write(ROOT / 'LICENSE', prefix + 'LICENSE')
            z.writestr(prefix + 'README.md', README)
        # Atomic publication without replacing another release.
        os.link(temp_name, output)
    finally:
        Path(temp_name).unlink(missing_ok=True)
    return {'output': str(output), 'generation': policy.manifest['generation'],
            'flight_qualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.bundle, args.out), indent=2))


if __name__ == '__main__':
    main()
