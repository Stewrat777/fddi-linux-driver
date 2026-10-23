# SPDX-License-Identifier: GPL-2.0-only
"""Verify the real build patch applies cleanly and fails on incompatible input."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('prepare', ROOT / 'tools/prepare_driver.py')
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


class PatchPreparation(unittest.TestCase):
    def test_patch_keeps_vendor_intact_and_is_deterministic(self):
        source = ROOT / 'vendor/defxx.c'
        original = source.read_bytes()
        patch = ROOT / 'patches/defxx-safety.patch'
        first = prepare.render_driver(source, patch)
        self.assertEqual(first, prepare.render_driver(source, patch))
        self.assertNotEqual(first, original)
        self.assertEqual(source.read_bytes(), original)
        self.assertIn(b'Copyright Digital Equipment Corporation 1996.', first)

    def test_actual_close_quiesces_irq_and_dma_before_free(self):
        data = prepare.render_driver(ROOT / 'vendor/defxx.c',
                                     ROOT / 'patches/defxx-safety.patch')
        start = data.index(b'static int dfx_close(struct net_device *dev)\n{')
        end = data.index(b'\n}\n', start) + 3
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / 'close.inc').write_bytes(data[start:end])
            binary = directory / 'close-test'
            subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror',
                            '-I' + tmp, str(ROOT / 'tests/close_test.c'),
                            '-o', str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_wrong_source_fails_instead_of_silently_skipping_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'defxx.c'
            source.write_text('/* incompatible source */\n')
            with self.assertRaises(subprocess.CalledProcessError):
                prepare.render_driver(source, ROOT / 'patches/defxx-safety.patch')


if __name__ == '__main__':
    unittest.main()
