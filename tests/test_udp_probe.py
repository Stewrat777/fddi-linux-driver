# SPDX-License-Identifier: GPL-2.0-only
"""Exercise bounded UDP rates, receiver metrics and failure evidence without networking."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('udp_probe', ROOT / 'tools/tcp_probe.py')
udp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(udp)


def document(sender, loss, jitter):
    return {'end': {'sum': {'sender': sender, 'bytes': 900000, 'seconds': 15.01,
                            'bits_per_second': 9500000, 'packets': 1000,
                            'lost_packets': loss, 'lost_percent': loss / 10,
                            'jitter_ms': jitter}}}


class UdpChecks(unittest.TestCase):
    def test_receiver_loss_and_jitter_used_in_both_directions(self):
        for reverse in (False, True):
            client = document(not reverse, 77 if reverse else 0, 0.2 if reverse else 99)
            server = document(reverse, 0 if reverse else 77, 99 if reverse else 0.2)
            result = udp.udp_summary(client, server, reverse, 15, 10, 'test')
            self.assertEqual(result['lost_packets'], 77)
            self.assertEqual(result['lost_percent'], 7.7)
            self.assertEqual(result['jitter_ms'], 0.2)
        # Loss is a measurement, not silently replaced with zero or a TCP retry count.

    def test_udp_is_rate_limited_and_below_mtu_with_df(self):
        _, cmd, _ = udp.udp_commands(['a', 'b'], ['fddi0', 'fddi1'], 15, True, 90)
        self.assertIn('-u', cmd)
        self.assertIn('-R', cmd)
        self.assertIn('--dont-fragment', cmd)
        self.assertEqual(cmd[cmd.index('-b')+1], '90M')
        self.assertEqual(int(cmd[cmd.index('-l')+1]) + 28, 1500)
        self.assertEqual(cmd[cmd.index('-t')+1], '15')

    def test_unlimited_or_out_of_profile_rate_refused(self):
        for rate in (0, -1, 100):
            with self.assertRaises(ValueError):
                udp.udp_commands(['a', 'b'], ['fddi0', 'fddi1'], 15, False, rate)

    def test_each_rate_runs_both_directions_and_saves_phase_counters(self):
        snapshot = {'interfaces': {}, 'aer': {'port/RxErr': 2}}
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(udp, 'snapshot', return_value=snapshot) as snap, \
             patch.object(udp, 'transfer', return_value={'lost_packets': 1}) as transfer:
            udp.exercise(['a', 'b'], ['fddi0', 'fddi1'], 15, [], Path(tmp), MagicMock(), protocol='udp')
            phases = [(c.kwargs['udp_rate'], c.args[3]) for c in transfer.call_args_list]
            self.assertEqual(phases, [(10, False), (10, True), (50, False), (50, True),
                                      (90, False), (90, True)])
            self.assertEqual(snap.call_count, 14)
            for rate, reverse in phases:
                phase = Path(tmp) / (f'{rate}M-' + ('reverse' if reverse else 'forward'))
                self.assertTrue((phase / 'before.json').exists())
                self.assertTrue((phase / 'after.json').exists())
                self.assertTrue((phase / 'deltas.json').exists())
            self.assertEqual(len(json.loads((Path(tmp) / 'summary.json').read_text())['transfers']), 6)

    def test_udp_timeout_keeps_phase_and_aggregate_failure_evidence(self):
        snapshot = {'interfaces': {}, 'aer': {'port/RxErr': 2}}
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(udp, 'snapshot', return_value=snapshot), \
             patch.object(udp, 'transfer', side_effect=subprocess.TimeoutExpired('iperf3', 35)):
            with self.assertRaises(subprocess.TimeoutExpired):
                udp.exercise(['a', 'b'], ['fddi0', 'fddi1'], 15, [], Path(tmp),
                             MagicMock(), protocol='udp')
            self.assertTrue((Path(tmp) / '10M-forward/deltas.json').exists())
            self.assertTrue((Path(tmp) / 'deltas.json').exists())
            self.assertEqual(json.loads((Path(tmp) / 'summary.json').read_text())['outcome'], 'incomplete')

    def test_receiver_report_cannot_be_sender_only(self):
        with self.assertRaises(ValueError):
            udp.udp_summary(document(True, 0, 0), document(True, 0, 0), False, 15, 10, 'test')
