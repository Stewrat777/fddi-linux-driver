# SPDX-License-Identifier: GPL-2.0-only
"""Fragmentation helper integrity, counters, isolation and child ownership checks."""
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import fragment_worker as worker
import fragmentation_probe as probe
spec = importlib.util.spec_from_file_location('fragmentation_smoke', ROOT / 'tools/lab-smoke.py')
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def baseline():
    return {'interfaces': {}, 'aer': {'port/RxErr': 0},
            'ip': {name: dict.fromkeys(probe.COUNTERS, 0) for name in ('fddi0', 'fddi1')}}


def fragment_delta(size, reverse=False):
    result = baseline()
    if size > 4442:
        sender, receiver = ('fddi1', 'fddi0') if reverse else ('fddi0', 'fddi1')
        count = (size + 8 + 4447) // 4448 * worker.COUNT
        result['ip'][sender].update(FragOKs=worker.COUNT, FragCreates=count)
        result['ip'][receiver].update(ReasmOKs=worker.COUNT, ReasmReqds=count)
    return result


class Integrity(unittest.TestCase):
    def test_payload_varies_by_nonce_sequence_size_and_covers_entire_length(self):
        self.assertEqual(len(worker.payload(65507, 'token', 0)), 65507)
        data = worker.payload(8192, 'token', 0)
        self.assertEqual(data, worker.payload(8192, 'token', 0))
        self.assertNotEqual(data, worker.payload(8192, 'other', 0))
        self.assertNotEqual(data, worker.payload(8192, 'token', 1))
        self.assertNotEqual(data[:4442], worker.payload(4442, 'token', 0))

    def test_socket_explicitly_allows_fragmentation_binds_device_ip_and_port(self):
        sock = MagicMock()
        worker.configure(sock, '192.0.2.1', 'fddi0')
        sock.setsockopt.assert_any_call(socket.IPPROTO_IP, worker.IP_MTU_DISCOVER, 0)
        sock.setsockopt.assert_any_call(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b'fddi0\0')
        sock.setsockopt.assert_any_call(socket.IPPROTO_IP, socket.IP_TTL, 30)
        sock.setsockopt.assert_any_call(socket.IPPROTO_IP, socket.IP_TOS, 4)
        sock.bind.assert_called_once_with(('192.0.2.1', 18001))

    def test_receiver_checks_every_byte_truncation_peer_and_duplicate_sequence(self):
        valid = worker.payload(4443, 'token', 0)
        peer = ('192.0.2.1', 18001)
        cases = [(valid[:-1], 0, peer), (valid, socket.MSG_TRUNC, peer),
                 (valid, 0, ('192.0.2.99', 18001)),
                 (valid[:-1] + bytes([valid[-1] ^ 1]), 0, peer),
                 (worker.payload(4443, 'wrong-token', 0), 0, peer)]
        for data, flags, source in cases:
            with self.subTest(flags=flags, source=source):
                sock = MagicMock()
                sock.recvmsg.return_value = (data, [], flags, source)
                with self.assertRaises(ValueError):
                    worker.receive(sock, peer, 4443, 'token', {'messages': []}, MagicMock())
                sock.sendto.assert_not_called()
        sock = MagicMock()
        sock.recvmsg.return_value = (valid, [], 0, peer)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            worker.receive(sock, peer, 4443, 'token', {'messages': []}, MagicMock())
        self.assertEqual(sock.sendto.call_count, 1)

    def test_ack_mismatch_and_missing_datagram_are_failures_without_retries(self):
        sock = MagicMock()
        sock.send.return_value = 4443
        sock.recv.return_value = b'{}'
        report = {'sent': 0, 'messages': []}
        with self.assertRaises(ValueError):
            worker.send(sock, ('192.0.2.2', 18001), 4443, 'token', report)
        self.assertEqual(sock.send.call_count, 1)
        sock = MagicMock()
        sock.recvmsg.side_effect = TimeoutError('missing datagram')
        with self.assertRaises(TimeoutError):
            worker.receive(sock, ('192.0.2.1', 18001), 4443, 'token',
                           {'messages': []}, MagicMock())


class Evidence(unittest.TestCase):
    def test_snmp_pair_is_parsed_by_name_not_column_position(self):
        text = 'Udp: A B\nUdp: 1 2\nIp: ' + ' '.join(reversed(probe.COUNTERS))
        text += '\nIp: ' + ' '.join(str(i) for i in range(6))
        result = probe.ip_counters(text)
        self.assertEqual(result['FragOKs'], 5)
        self.assertEqual(result['ReasmFails'], 0)
        with self.assertRaises(ValueError):
            probe.ip_counters('Ip: FragCreates\nIp: 0 1')
        with self.assertRaises(ValueError):
            probe.ip_counters('Udp: A\nUdp: 0')

    def test_integrity_success_alone_does_not_prove_fragmentation(self):
        for reverse in (False, True):
            sender, receiver = ('fddi1', 'fddi0') if reverse else ('fddi0', 'fddi1')
            for size in worker.SIZES:
                probe.check_fragments(fragment_delta(size, reverse), sender, receiver, size)
            with self.assertRaisesRegex(RuntimeError, 'Insufficient'):
                probe.check_fragments(baseline(), sender, receiver, 65507)
            bad = fragment_delta(65507, reverse)
            bad['ip'][receiver]['ReasmFails'] = 1
            with self.assertRaisesRegex(RuntimeError, 'failures'):
                probe.check_fragments(bad, sender, receiver, 65507)
        with self.assertRaisesRegex(RuntimeError, 'unexpectedly'):
            probe.check_fragments(fragment_delta(4443), 'fddi0', 'fddi1', 4442)

    def test_all_sizes_both_directions_and_failure_evidence(self):
        for fail in (False, True):
            with tempfile.TemporaryDirectory() as tmp, \
                 patch.object(probe, 'evidence', return_value=baseline()), \
                 patch.object(probe, 'check_fragments'), \
                 patch.object(probe, 'transfer', return_value={'verified': 5}) as transfer:
                if fail:
                    transfer.side_effect = TimeoutError('injected')
                    with self.assertRaises(TimeoutError):
                        probe.exercise(['a', 'b'], ['fddi0', 'fddi1'], [], Path(tmp), MagicMock())
                else:
                    probe.exercise(['a', 'b'], ['fddi0', 'fddi1'], [], Path(tmp), MagicMock())
                    self.assertEqual([(c.args[2], c.args[3]) for c in transfer.call_args_list],
                                     [(size, reverse) for size in worker.SIZES for reverse in (False, True)])
                result = json.loads((Path(tmp) / 'summary.json').read_text())
                self.assertEqual(result['outcome'], 'incomplete' if fail else 'passed')
                self.assertTrue((Path(tmp) / '4442-forward/deltas.json').exists())

    def test_collection_failure_cannot_hide_transfer_failure(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(probe, 'evidence', side_effect=[baseline(), OSError('counters')]), \
             patch.object(probe, 'transfer', side_effect=RuntimeError('original')):
            with self.assertRaisesRegex(RuntimeError, 'original'):
                probe.exercise(['a', 'b'], ['fddi0', 'fddi1'], [], Path(tmp), MagicMock())
            self.assertTrue((Path(tmp) / '4442-forward/evidence-error.json').exists())


class Lifecycle(unittest.TestCase):
    def test_commands_bind_both_roles_to_private_namespaces_and_port(self):
        for reverse in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                receiver, sender = probe.commands(['ns-a', 'ns-b'], ['fddi0', 'fddi1'],
                                                   65507, reverse, Path(tmp))
                for command, ns, dev, addr in (
                        (sender, 'ns-b' if reverse else 'ns-a', 'fddi1' if reverse else 'fddi0',
                         '192.0.2.2' if reverse else '192.0.2.1'),
                        (receiver, 'ns-a' if reverse else 'ns-b', 'fddi0' if reverse else 'fddi1',
                         '192.0.2.1' if reverse else '192.0.2.2')):
                    self.assertEqual(command[:4], ['ip', 'netns', 'exec', ns])
                    self.assertEqual(command[command.index('--address')+1], addr)
                    self.assertEqual(command[command.index('--device')+1], dev)

    def test_sender_timeout_and_interrupt_reap_both_owned_children(self):
        for error in (subprocess.TimeoutExpired('worker', 20), KeyboardInterrupt()):
            with self.subTest(error=type(error)), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)
                (path / 'ready').write_text('bound')
                server, client = MagicMock(), MagicMock()
                client.wait.side_effect = error
                with patch.object(probe.subprocess, 'Popen', side_effect=[server, client]), \
                     patch.object(probe, 'stop_server') as stop, self.assertRaises(type(error)):
                    probe.transfer(['a', 'b'], ['fddi0', 'fddi1'], 4443, False, path)
                self.assertEqual([c.args[0] for c in stop.call_args_list], [client, server])

    def test_early_receiver_exit_does_not_start_sender(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = MagicMock()
            server.poll.return_value = 1
            with patch.object(probe.subprocess, 'Popen', return_value=server) as start, \
                 patch.object(probe, 'stop_server') as stop, self.assertRaises(RuntimeError):
                probe.transfer(['a', 'b'], ['fddi0', 'fddi1'], 4443, False, Path(tmp))
            self.assertEqual(start.call_count, 1)
            stop.assert_called_once_with(server)

    def test_preflight_checks_mtu_but_creates_no_results_or_network(self):
        with patch.object(smoke.sys, 'argv', ['lab-smoke.py', 'fddi0', 'fddi1', '--fragmentation']), \
             patch.object(smoke, 'validate_pair', return_value=['pci0', 'pci1']), \
             patch.object(smoke, 'probe_sizes', return_value=(56, 1472, 4442)) as sizes, \
             patch.object(smoke, 'smoke') as execute, \
             patch.object(smoke.Path, 'mkdir') as mkdir:
            smoke.main()
            sizes.assert_called_once_with(['fddi0', 'fddi1'], True)
            execute.assert_not_called()
            mkdir.assert_not_called()
        with patch.object(smoke.sys, 'argv', ['lab-smoke.py', 'a', 'b', '--udp', '--fragmentation']), \
             patch.object(smoke, 'validate_pair') as preflight, self.assertRaises(SystemExit):
            smoke.main()
        preflight.assert_not_called()

    def test_fragmentation_callback_failure_runs_namespace_recovery(self):
        calls = []
        def run(*args):
            calls.append(args)
            return ''
        def callback(namespaces, names):
            self.assertEqual(len(namespaces), 2)
            raise RuntimeError('fragment evidence missing')
        with patch.object(smoke, 'run', side_effect=run), \
             patch.object(smoke, 'check_card') as check, \
             self.assertRaisesRegex(RuntimeError, 'fragment evidence missing'):
            smoke.smoke(['fddi0', 'fddi1'], 1, exercise=callback)
        self.assertEqual(sum(c[:3] == ('ip', 'netns', 'delete') for c in calls), 2)
        self.assertEqual([c.args[0] for c in check.call_args_list], ['fddi0', 'fddi1'])

    def test_worker_records_failure_without_passing_partial_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / 'report.json'
            args = ['fragment_worker.py', 'receive', '--address', '192.0.2.2',
                    '--peer', '192.0.2.1', '--device', 'fddi1', '--size', '65507',
                    '--token', 'test', '--report', str(report), '--ready', str(Path(tmp) / 'ready')]
            with patch.object(sys, 'argv', args), \
                 patch.object(worker.socket, 'socket'), \
                 patch.object(worker, 'configure', return_value={'pmtu_discover': 0}), \
                 patch.object(worker, 'receive', side_effect=ValueError('corruption')), \
                 patch.object(worker.signal, 'signal'):
                self.assertEqual(worker.main(), 1)
            result = json.loads(report.read_text())
            self.assertEqual(result['outcome'], 'incomplete')
            self.assertIn('corruption', result['error'])

    def test_missing_counter_evidence_cannot_pass_even_if_transfer_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(probe, 'evidence', side_effect=[baseline(), OSError('counters')]), \
             patch.object(probe, 'transfer', return_value={'verified': 5}):
            with self.assertRaises(OSError):
                probe.exercise(['a', 'b'], ['fddi0', 'fddi1'], [], Path(tmp), MagicMock())
            result = json.loads((Path(tmp) / 'summary.json').read_text())
            self.assertEqual(result['outcome'], 'incomplete')
            self.assertIn('counters', result['error'])
