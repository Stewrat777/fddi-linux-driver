# SPDX-License-Identifier: GPL-2.0-only
"""Test TCP process ownership, isolation and evidence on failure; no networking."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tcp_probe', ROOT / 'tools/tcp_probe.py')
tcp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tcp)


def result(byte_count=1000, seconds=30):
    return {'end': {'sum_sent': {'bits_per_second': 1000000, 'retransmits': 2},
                    'sum_received': {'bytes': byte_count, 'seconds': seconds,
                                     'bits_per_second': 900000}}}


class TcpLifecycle(unittest.TestCase):
    def test_commands_stay_in_lab_namespaces_and_bind_both_endpoints(self):
        for reverse in (False, True):
            server, client, _ = tcp.tcp_commands(['ns-a', 'ns-b'], ['fddi0', 'fddi1'], 30, reverse)
            self.assertEqual(server[:4], ['ip', 'netns', 'exec', 'ns-b'])
            self.assertEqual(client[:4], ['ip', 'netns', 'exec', 'ns-a'])
            self.assertEqual(server[server.index('-B')+1], '192.0.2.2')
            self.assertEqual(client[client.index('-B')+1], '192.0.2.1')
            self.assertEqual(server[server.index('--bind-dev')+1], 'fddi1')
            self.assertEqual(client[client.index('--bind-dev')+1], 'fddi0')
            self.assertEqual(client[client.index('-P')+1], '1')
            self.assertEqual('-R' in client, reverse)
            self.assertIn('-1', server)

    def test_client_timeout_reaps_owned_server(self):
        server = MagicMock()
        server.poll.return_value = None
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(tcp.subprocess, 'Popen', return_value=server), \
             patch.object(tcp.subprocess, 'run', side_effect=subprocess.TimeoutExpired('iperf3', 50)), \
             self.assertRaises(subprocess.TimeoutExpired):
            tcp.transfer(['ns-a', 'ns-b'], ['fddi0', 'fddi1'], 30, False, Path(tmp),
                         MagicMock(return_value='LISTEN'))
        server.terminate.assert_called_once()
        server.wait.assert_called_once_with(timeout=3)

    def test_owned_server_that_ignores_term_is_killed_and_reaped(self):
        server = MagicMock()
        server.poll.return_value = None
        server.wait.side_effect = [subprocess.TimeoutExpired('iperf3', 3), 0]
        tcp.stop_server(server)
        server.terminate.assert_called_once()
        server.kill.assert_called_once()
        self.assertEqual(server.wait.call_count, 2)

    def test_early_server_exit_never_starts_client(self):
        server = MagicMock()
        server.poll.return_value = 1
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(tcp.subprocess, 'Popen', return_value=server), \
             patch.object(tcp.subprocess, 'run') as run, self.assertRaises(RuntimeError):
            tcp.transfer(['a', 'b'], ['fddi0', 'fddi1'], 30, False, Path(tmp), MagicMock())
        run.assert_not_called()

    def test_zero_or_short_transfer_is_not_success(self):
        for payload in (result(byte_count=0), result(seconds=1)):
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as tmp:
                server = MagicMock()
                server.poll.return_value = None
                server.wait.return_value = 0
                client = subprocess.CompletedProcess([], 0, json.dumps(payload), '')
                with patch.object(tcp.subprocess, 'Popen', return_value=server), \
                     patch.object(tcp.subprocess, 'run', return_value=client), self.assertRaises(RuntimeError):
                    tcp.transfer(['a', 'b'], ['fddi0', 'fddi1'], 30, False, Path(tmp),
                                 MagicMock(return_value='LISTEN'))

    def test_transfer_error_still_captures_counters_and_incomplete_summary(self):
        baseline = {'interfaces': {'fddi0': {'rx': {'packets': 1}, 'tx': {'errors': 0}}},
                    'aer': {'root/RxErr': 1}}
        after = {'interfaces': {'fddi0': {'rx': {'packets': 5}, 'tx': {'errors': 0}}},
                 'aer': {'root/RxErr': 2}}
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(tcp, 'snapshot', side_effect=[baseline, after]), \
             patch.object(tcp, 'transfer', side_effect=RuntimeError('injected failure')):
            with self.assertRaisesRegex(RuntimeError, 'injected failure'):
                tcp.exercise(['a', 'b'], ['fddi0', 'fddi1'], 30, [], Path(tmp), MagicMock())
            delta = json.loads((Path(tmp) / 'deltas.json').read_text())
            self.assertEqual(delta['aer']['root/RxErr'], 1)
            self.assertEqual(delta['interfaces']['fddi0']['rx']['packets'], 4)
            self.assertEqual(json.loads((Path(tmp) / 'summary.json').read_text())['outcome'], 'incomplete')

    def test_out_of_range_duration_refused_before_snapshot_or_transfer(self):
        for seconds in (0, 61):
            with patch.object(tcp, 'snapshot') as snap, self.assertRaises(ValueError):
                tcp.exercise([], [], seconds, [], Path('/unused'), MagicMock())
            snap.assert_not_called()
