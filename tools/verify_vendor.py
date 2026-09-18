#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Verify vendored bytes before compiling; no downloads or writes."""
import hashlib
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / "vendor/manifest.json").read_text())
failed = False
for entry in manifest["files"]:
    path = root / "vendor" / entry["name"]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        print(f"FAIL: vendor/{entry['name']}", file=sys.stderr)
        failed = True
if failed:
    sys.exit(1)
print(f"Verified {len(manifest['files'])} upstream files ({manifest['ref']}).")
