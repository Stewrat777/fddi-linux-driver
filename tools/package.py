#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Create a source-only transfer archive alongside this project directory."""
from pathlib import Path
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, str(root / 'tools/verify_vendor.py')], check=True)
output = root.parent / 'defpa-external-lab-source.zip'
excluded_dirs = {'build-results', '.defpa-build', '__pycache__', '.git', '.tmp_versions'}
excluded_suffixes = {'.o', '.ko', '.mod', '.cmd', '.d', '.pyc', '.exe', '.obj'}
with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if (not path.is_file() or any(part in excluded_dirs for part in relative.parts)
                or path.suffix in excluded_suffixes or path.name.endswith('.mod.c')
                or path.name in {'Module.symvers', 'modules.order'}):
            continue
        archive.write(path, (Path(root.name) / relative).as_posix())
with zipfile.ZipFile(output) as archive:
    if archive.testzip() is not None:
        raise RuntimeError('Archive CRC validation failed')
    print(f'Created {output} ({len(archive.namelist())} source/documentation files)')
