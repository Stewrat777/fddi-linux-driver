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


class FullMtuChecks(unittest.TestCase):
    def test_existing_mtu_mismatch_rejected_before_network_mutation(self):
        with patch('sys.argv', ['lab-smoke.py', 'fddi0', 'fddi1', '--full-mtu',
                                '--execute', '--isolated-lab']), \
             patch.object(lab, 'validate_pair', return_value=['pci0', 'pci1']), \
             patch.object(Path, 'read_text', side_effect=['4470', '1500']), \
             patch.object(lab, 'smoke') as smoke, self.assertRaises(ValueError):
            lab.main()
        smoke.assert_not_called()

    def test_full_size_is_4470_with_df_and_interface_binding_both_directions(self):
        with patch.object(Path, 'read_text', return_value='4470'):
            sizes = lab.probe_sizes(['fddi0', 'fddi1'], True)
        with patch.object(lab, 'run', return_value='') as run, \
             patch.object(lab, 'check_card'):
            lab.smoke(['fddi0', 'fddi1'], 5, sizes)
        probes = [c.args for c in run.call_args_list if 'ping' in c.args]
        largest = [c for c in probes if int(c[c.index('-s')+1]) + 28 == 4470]
        self.assertEqual(len(largest), 2)
        self.assertEqual([c[c.index('-I')+1] for c in largest], ['fddi0', 'fddi1'])
        for c in largest:
            self.assertEqual(c[c.index('-M')+1], 'do')
            self.assertEqual(c[c.index('-w')+1], '30')
        self.assertEqual(sum(c.args[:3] == ('ip', 'netns', 'delete')
                             for c in run.call_args_list), 2)

    def test_full_mtu_failure_still_returns_both_cards(self):
        calls = []
        def fail_largest(*args):
            calls.append(args)
            if 'ping' in args and args[args.index('-s')+1] == '4442':
                raise subprocess.CalledProcessError(1, args, output='no replies')
            return ''
        with patch.object(lab, 'run', side_effect=fail_largest), \
             patch.object(lab, 'check_card') as check, \
             self.assertRaises(subprocess.CalledProcessError):
            lab.smoke(['fddi0', 'fddi1'], 5, (56, 1472, 4442))
        self.assertEqual(check.call_count, 2)
        self.assertEqual(sum(c[:3] == ('ip', 'netns', 'delete') for c in calls), 2)



class RecoveryChecks(unittest.TestCase):
    def test_transient_missing_interface_waits_for_async_return(self):
        with patch.object(lab, 'check_card', side_effect=[FileNotFoundError(), 'pci0']) as check, \
             patch.object(lab.time, 'monotonic', side_effect=[0, 0.1]), \
             patch.object(lab.time, 'sleep') as sleep:
            self.assertEqual(lab.wait_for_card('fddi0'), 'pci0')
        self.assertEqual(check.call_count, 2)
        sleep.assert_called_once_with(0.1)

    def test_missing_interface_timeout_is_bounded(self):
        with patch.object(lab, 'check_card', side_effect=FileNotFoundError()), \
             patch.object(lab.time, 'monotonic', side_effect=[0, 3.1]), \
             patch.object(lab.time, 'sleep') as sleep, self.assertRaises(FileNotFoundError):
            lab.wait_for_card('fddi0')
        sleep.assert_not_called()

    def test_unsafe_present_interface_is_not_retried(self):
        with patch.object(lab, 'check_card', side_effect=ValueError('still UP')), \
             patch.object(lab.time, 'sleep') as sleep, self.assertRaises(ValueError):
            lab.wait_for_card('fddi0')
        sleep.assert_not_called()

    def test_failed_diagnostics_still_clean_both_namespaces(self):
        calls = []
        def failure(*args):
            calls.append(args)
            if 'ping' in args:
                raise subprocess.CalledProcessError(1, args, output='100% packet loss')
            if '-details' in args or 'neigh' in args:
                raise OSError('diagnostic unavailable')
            return ''
        with patch.object(lab, 'run', side_effect=failure), \
             patch.object(lab, 'check_card'), \
             self.assertRaises(subprocess.CalledProcessError):
            lab.smoke(['fddi0', 'fddi1'], 1)
        self.assertEqual(sum(c[:3] == ('ip', 'netns', 'delete') for c in calls), 2)
        diagnostic = next(i for i,c in enumerate(calls) if '-details' in c)
        deletion = next(i for i,c in enumerate(calls) if c[:3] == ('ip', 'netns', 'delete'))
        self.assertLess(diagnostic, deletion)

    def test_cleanup_failure_preserves_original_command_and_output(self):
        def fail_open(*args):
            if len(args) >= 7 and args[:2] == ('ip', '-n') and args[3:] == ('link', 'set', 'fddi0', 'up'):
                raise subprocess.CalledProcessError(2, args, output='adapter result',
                                                    stderr='RTNETLINK answers: Resource temporarily unavailable')
            return ''
        with patch.object(lab, 'run', side_effect=fail_open), \
             patch.object(lab, 'wait_for_card', side_effect=FileNotFoundError('missing')), \
             self.assertRaises(RuntimeError) as error:
            lab.smoke(['fddi0', 'fddi1'], 1)
        message = str(error.exception)
        self.assertIn('Original failure:', message)
        self.assertIn('link set fddi0 up', message)
        self.assertIn('Resource temporarily unavailable', message)
        self.assertIn('adapter result', message)



class Lifecycle(unittest.TestCase):
    def test_preflight_does_not_mutate(self):
        with patch('sys.argv', ['lab-smoke.py', 'fddi0', 'fddi1']), \
             patch.object(lab, 'validate_pair', return_value=['pci0', 'pci1']), \
             patch.object(lab, 'smoke') as smoke:
            lab.main()
        smoke.assert_not_called()

    def test_tcp_and_udp_cannot_be_requested_together(self):
        with patch('sys.argv', ['lab-smoke.py', 'fddi0', 'fddi1', '--tcp', '--udp']), \
             patch.object(lab, 'validate_pair') as validate, self.assertRaises(SystemExit):
            lab.main()
        validate.assert_not_called()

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

        with patch.object(lab, 'run', side_effect=fail_second_create), \
             patch.object(lab, 'check_card') as check, self.assertRaises(subprocess.CalledProcessError):
            lab.smoke(['fddi0', 'fddi1'], 1)
        check.assert_called_once_with('fddi0')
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

        with patch.object(lab, 'run', side_effect=fail_ping), \
             patch.object(lab, 'check_card') as check, self.assertRaises(subprocess.CalledProcessError):
            lab.smoke(['fddi0', 'fddi1'], 1)
        self.assertEqual([c.args[0] for c in check.call_args_list], ['fddi0', 'fddi1'])
        created = [c[3] for c in calls if c[:3] == ('ip', 'netns', 'add')]
        deleted = [c[3] for c in calls if c[:3] == ('ip', 'netns', 'delete')]
        self.assertEqual(deleted, list(reversed(created)))

    def test_cleanup_oserror_does_not_skip_other_namespace(self):
        calls = []

        def fail_delete(*args):
            calls.append(args)
            if args[:3] == ('ip', 'netns', 'delete'):
                raise OSError('cannot execute ip')
            return ''

        with patch.object(lab, 'run', side_effect=fail_delete), \
             patch.object(lab, 'check_card') as check, self.assertRaises(RuntimeError):
            lab.smoke(['fddi0', 'fddi1'], 1)
        self.assertEqual(sum(c[:3] == ('ip', 'netns', 'delete') for c in calls), 2)
        self.assertEqual(check.call_count, 2)

    def test_recovery_failure_reports_both_cards(self):
        with patch.object(lab, 'run', return_value=''), \
             patch.object(lab, 'check_card', side_effect=ValueError('still UP')) as check, \
             self.assertRaisesRegex(RuntimeError, 'fddi0:.*\n.*fddi1:'):
            lab.smoke(['fddi0', 'fddi1'], 1)
        self.assertEqual(check.call_count, 2)

    def test_keyboard_interrupt_cleans_and_checks_moved_cards(self):
        calls = []

        def interrupt_ping(*args):
            calls.append(args)
            if 'ping' in args:
                raise KeyboardInterrupt()
            return ''

        with patch.object(lab, 'run', side_effect=interrupt_ping), \
             patch.object(lab, 'check_card') as check, self.assertRaises(KeyboardInterrupt):
            lab.smoke(['fddi0', 'fddi1'], 1)
        self.assertEqual(sum(c[:3] == ('ip', 'netns', 'delete') for c in calls), 2)
        self.assertEqual(check.call_count, 2)

    def test_success_binds_ping_to_each_interface(self):
        with patch.object(lab, 'run', return_value='') as run, \
             patch.object(lab, 'check_card'):
            lab.smoke(['fddi0', 'fddi1'], 1)
        pings = [c.args for c in run.call_args_list if 'ping' in c.args]
        self.assertEqual([c[c.index('-I') + 1] for c in pings],
                         ['fddi0', 'fddi1', 'fddi0', 'fddi1'])

    def test_tcp_callback_failure_cleans_both_namespaces(self):
        calls = []
        def command(*args):
            calls.append(args)
            return ''
        with patch.object(lab, 'run', side_effect=command), \
             patch.object(lab, 'check_card') as check, \
             self.assertRaises(subprocess.TimeoutExpired):
            lab.smoke(['fddi0', 'fddi1'], 1,
                      exercise=MagicMock(side_effect=subprocess.TimeoutExpired('iperf3', 50)))
        self.assertEqual(sum(c[:3] == ('ip', 'netns', 'delete') for c in calls), 2)
        self.assertEqual(check.call_count, 2)

    def test_sigterm_raises_cleanup_exception(self):
        with self.assertRaises(KeyboardInterrupt):
            lab.terminate(lab.signal.SIGTERM, None)


if __name__ == '__main__':
    unittest.main()
