#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Apply the reviewed safety patch to a verified copy; never edit vendor files."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def render_driver(source, patch):
    # Keep Git's patch application outside any checkout: no index/commit work.
    with tempfile.TemporaryDirectory(prefix='defpa-source-') as tmp:
        destination = Path(tmp) / 'defxx.c'
        destination.write_bytes(source.read_bytes())
        subprocess.run(['git', 'apply', '--whitespace=error', str(patch.resolve())],
                       cwd=tmp, check=True, capture_output=True, text=True)
        return destination.read_bytes()


def main():
    subprocess.run([sys.executable, str(ROOT / 'tools/verify_vendor.py')], check=True)
    data = render_driver(ROOT / 'vendor/defxx.c', ROOT / 'patches/defxx-safety.patch')
    destination = ROOT / '.defpa-build/defxx.c'
    destination.parent.mkdir(exist_ok=True)
    if not destination.exists() or destination.read_bytes() != data:
        # Publish a complete copy only after verification and patch application.
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as tmp:
            pending = Path(tmp.name)
            tmp.write(data)
        pending.replace(destination)
    print('Prepared .defpa-build/defxx.c from verified v6.12 source and safety patch.')


if __name__ == '__main__':
    main()
