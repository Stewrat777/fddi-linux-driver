# SPDX-License-Identifier: GPL-2.0-only
"""Exercise lab isolation checks and failure cleanup without touching networking."""
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import MagicMock, patch

spec = importlib.util.spec_from_file_location('lab', Path(__file__).resolve().parents[1] / 'tools/lab-smoke.py')
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


class CardChecks(unittest.TestCase):
    def fixture(self, module='defpa_external', device_id='0x000f', master=False):
        root, base, device = MagicMock(), MagicMock(), MagicMock()
        root.__truediv__.return_value = base
        values = {'type': '774'}

        def base_child(key):
            child = MagicMock()
            child.read_text.return_value = values.get(key, '')
            child.exists.return_value = master if key == 'master' else True
            child.resolve.return_value = device if key == 'device' else child
            return child

        def device_child(key):
            child = MagicMock()
            child.read_text.return_value = {'vendor': '0x1011', 'device': device_id}.get(key, '')
            child.resolve.return_value.name = module
            return child

        base.__truediv__.side_effect = base_child
        device.__truediv__.side_effect = device_child
        return root, values

    def test_unused_card_accepted(self):
        root, _ = self.fixture()
        with patch.object(lab, 'run', side_effect=['[{"flags": [], "addr_info": []}]', '[]', '[]']):
            lab.check_card('fddi0', root)

    def test_wrong_device_and_driver_rejected_before_ip(self):
        for options in ({'module': 'tulip'}, {'device_id': '0x0019'}, {'master': True}):
            with self.subTest(options=options):
                root, _ = self.fixture(**options)
                with patch.object(lab, 'run') as run, self.assertRaises(ValueError):
                    lab.check_card('fddi0', root)
                run.assert_not_called()

    def test_non_fddi_rejected(self):
        root, values = self.fixture()
        values['type'] = '1'
        with self.assertRaises(ValueError):
            lab.check_card('eth0', root)

    def test_active_or_addressed_card_rejected(self):
        for info in ({'flags': ['UP']}, {'addr_info': [{'local': '10.0.0.1'}]}):
            root, _ = self.fixture()
            with patch.object(lab, 'run', return_value=json.dumps([info])), self.assertRaises(ValueError):
                lab.check_card('fddi0', root)

    def test_route_rejected(self):
        root, _ = self.fixture()
        with patch.object(lab, 'run', side_effect=['[{}]', '[{"dst":"default"}]']), self.assertRaises(ValueError):
            lab.check_card('fddi0', root)

    def test_same_card_rejected(self):
        with self.assertRaises(ValueError):
            lab.validate_pair(['fddi0', 'fddi0'])
        with patch.object(lab, 'check_card', return_value='/same/pci/device'), self.assertRaises(ValueError):
            lab.validate_pair(['fddi0', 'fddi1'])


class Lifecycle(unittest.TestCase):
    def test_preflight_does_not_mutate(self):
        with patch('sys.argv', ['lab-smoke.py', 'fddi0', 'fddi1']), \
             patch.object(lab, 'validate_pair', return_value=['pci0', 'pci1']), \
             patch.object(lab, 'smoke') as smoke:
            lab.main()
        smoke.assert_not_called()

    def test_execution_needs_lab_acknowledgement(self):
        with patch('sys.argv', ['lab-smoke.py', 'fddi0', 'fddi1', '--execute']), \
             patch.object(lab, 'validate_pair') as validate, self.assertRaises(SystemExit):
            lab.main()
        validate.assert_not_called()

    def test_cleanup_only_namespaces_created_by_us(self):
        calls = []

        def fail_second_create(*args):
            calls.append(args)
            if args[:3] == ('ip', 'netns', 'add') and sum(c[:3] == args[:3] for c in calls) == 2:
                raise subprocess.CalledProcessError(1, args, stderr='injected failure')
            return ''

        with patch.object(lab, 'run', side_effect=fail_second_create), self.assertRaises(subprocess.CalledProcessError):
            lab.smoke(['fddi0', 'fddi1'], 1)
        created = [c[3] for c in calls if c[:3] == ('ip', 'netns', 'add')]
        deleted = [c[3] for c in calls if c[:3] == ('ip', 'netns', 'delete')]
        self.assertEqual(deleted, created[:1])

    def test_ping_failure_cleans_up_both_namespaces(self):
        calls = []

        def fail_ping(*args):
            calls.append(args)
            if 'ping' in args:
                raise subprocess.CalledProcessError(1, args, stderr='no link')
            return ''

        with patch.object(lab, 'run', side_effect=fail_ping), self.assertRaises(subprocess.CalledProcessError):
            lab.smoke(['fddi0', 'fddi1'], 1)
        created = [c[3] for c in calls if c[:3] == ('ip', 'netns', 'add')]
        deleted = [c[3] for c in calls if c[:3] == ('ip', 'netns', 'delete')]
        self.assertEqual(deleted, list(reversed(created)))


if __name__ == '__main__':
    unittest.main()
