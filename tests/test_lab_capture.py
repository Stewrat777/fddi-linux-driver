# SPDX-License-Identifier: GPL-2.0-only
"""Capture bounds, ownership, namespace safeguards and synthetic FDDI decoding."""
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
spec = importlib.util.spec_from_file_location('lab_capture', ROOT / 'tools/lab-capture.py')
cap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cap)


def pcap(frames, linktype=10, order='<'):
    result = struct.pack(order + 'IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 4608, linktype)
    for frame in frames:
        result += struct.pack(order + 'IIII', 1, 0, len(frame), len(frame)) + frame
    return result


def fixture(protocol=17, offset=0, ihl=5):
    mac = bytes.fromhex('57 01005e011234 0060b0584853 aaaa03 000000 0800')
    ip = bytearray.fromhex('45000020000100001e110000e0000001ef011234')
    options = b'\x01' * (ihl * 4 - 20)
    body = struct.pack('!HHHH', 18001, 18001, 12, 0) + b'LAB!'
    ip[0] = 0x40 | ihl
    ip[2:4] = struct.pack('!H', len(ip) + len(options) + len(body))
    ip[6:8] = struct.pack('!H', offset)
    ip[9] = protocol
    total = sum(struct.unpack('!' + 'H' * (ihl * 2), ip + options))
    while total >> 16:
        total = (total & 65535) + (total >> 16)
    ip[10:12] = struct.pack('!H', (~total) & 65535)
    return mac + ip + options + body


class CaptureChecks(unittest.TestCase):
    def test_default_preflight_checks_native_card_but_never_creates_or_captures(self):
        with patch.object(sys, 'argv', ['lab-capture.py', 'fddi0']), \
             patch.object(cap.lab, 'check_card', return_value='pci0') as check, \
             patch.object(cap.shutil, 'which', return_value='/usr/sbin/tcpdump'), \
             patch.object(cap, 'capture') as capture, patch.object(cap.Path, 'mkdir') as mkdir:
            cap.main()
        check.assert_called_once_with('fddi0')
        capture.assert_not_called()
        mkdir.assert_not_called()

    def test_execution_without_lab_ack_is_rejected_before_preflight(self):
        with patch.object(sys, 'argv', ['lab-capture.py', 'fddi0', '--execute']), \
             patch.object(cap.lab, 'check_card') as check, self.assertRaises(SystemExit):
            cap.main()
        check.assert_not_called()

    def test_command_is_native_promiscuous_unfiltered_bounded_capture_only(self):
        command = cap.capture_command('private-ns', 'fddi0', '/usr/sbin/tcpdump')
        self.assertEqual(command[:4], ['ip', 'netns', 'exec', 'private-ns'])
        self.assertEqual(command[command.index('-i')+1], 'fddi0')
        self.assertEqual(command[command.index('-s')+1], '4608')
        self.assertEqual(command[command.index('-c')+1], '10000')
        self.assertEqual(command[command.index('-w')+1], '-')
        self.assertNotIn('-p', command)
        self.assertNotIn('any', command)
        self.assertNotIn('udp', command)
        self.assertNotIn('ip', command[4:])

    def test_time_limit_interrupts_and_reaps_only_owned_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            child = MagicMock()
            child.wait.side_effect = [subprocess.TimeoutExpired('tcpdump', 30), 0]
            with patch.object(cap.subprocess, 'Popen', return_value=child), \
                 patch.object(cap, 'stop_server') as stop:
                cap.record(['tcpdump'], 30, Path(tmp))
            child.send_signal.assert_called_once_with(cap.signal.SIGINT)
            stop.assert_called_once_with(child)

    def test_error_or_keyboard_interrupt_still_reaps_child(self):
        for failure in (RuntimeError('failure'), KeyboardInterrupt()):
            with tempfile.TemporaryDirectory() as tmp:
                child = MagicMock()
                child.wait.side_effect = failure
                with patch.object(cap.subprocess, 'Popen', return_value=child), \
                     patch.object(cap, 'stop_server') as stop, self.assertRaises(type(failure)):
                    cap.record(['tcpdump'], 30, Path(tmp))
                stop.assert_called_once_with(child)

    def test_capture_failure_restores_card_and_retains_original_error(self):
        calls = []
        def run(*args):
            calls.append(args)
            return ''
        with tempfile.TemporaryDirectory() as tmp, patch.object(cap.lab, 'run', side_effect=run), \
             patch.object(cap.lab, 'wait_for_card') as wait, patch.object(cap, 'evidence', return_value={}), \
             patch.object(cap, 'record', side_effect=RuntimeError('capture failed')):
            with self.assertRaisesRegex(RuntimeError, 'capture failed'):
                cap.capture('fddi0', '/pci0', 30, Path(tmp), 'tcpdump')
            report = json.loads((Path(tmp) / 'summary.json').read_text())
            self.assertEqual(report['outcome'], 'incomplete')
            self.assertEqual(report['cleanup_errors'], [])
        wait.assert_called_once_with('fddi0')
        self.assertEqual(sum(c[:3] == ('ip', 'netns', 'delete') for c in calls), 1)
        self.assertFalse(any('address' in c and 'add' in c for c in calls))
        self.assertFalse(any('ping' in c for c in calls))
        disable = next(i for i,c in enumerate(calls) if 'net.ipv6.conf.default.disable_ipv6=1' in c)
        moved = next(i for i,c in enumerate(calls) if c[:3] == ('ip', 'link', 'set'))
        self.assertLess(disable, moved)

    def test_uncreated_namespace_is_not_deleted_and_cleanup_failure_preserves_primary(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(cap.lab, 'run', side_effect=OSError('create failed')) as run:
            with self.assertRaises(OSError):
                cap.capture('fddi0', '/pci0', 30, Path(tmp), 'tcpdump')
            self.assertEqual(run.call_count, 1)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(cap.lab, 'run', return_value=''), patch.object(cap, 'evidence', return_value={}), \
             patch.object(cap, 'record', side_effect=RuntimeError('primary failure')), \
             patch.object(cap.lab, 'wait_for_card', side_effect=ValueError('unsafe state')):
            with self.assertRaisesRegex(RuntimeError, 'Original failure: primary failure'):
                cap.capture('fddi0', '/pci0', 30, Path(tmp), 'tcpdump')

    def test_pcap_validation_handles_orders_empty_and_rejects_truncation_wrong_linktype(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'frames.pcap'
            for order in ('<', '>'):
                path.write_bytes(pcap([fixture()], order=order))
                self.assertEqual(cap.pcap_count(path), 1)
            path.write_bytes(pcap([]))
            self.assertEqual(cap.pcap_count(path), 0)
            for bad in (b'', pcap([fixture()])[:-1], pcap([fixture()], linktype=1), pcap([]) + b'\0'):
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    cap.pcap_count(path)

    @unittest.skipUnless(shutil.which('tcpdump'), 'optional real tcpdump offline decoding')
    def test_real_offline_decoder_preserves_macs_invalid_source_options_protocol61_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            frames = [fixture(), fixture(protocol=61, ihl=10), fixture(offset=1)]
            (directory / 'frames.pcap').write_bytes(pcap(frames))
            self.assertEqual(cap.decode(directory, shutil.which('tcpdump')), 3)
            text = (directory / 'frames.txt').read_text()
            for expected in ('00:60:b0:58:48:53', '01:00:5e:01:12:34', '224.0.0.1',
                             '239.1.18.52', '18001', 'proto unknown (61)', 'offset 8', 'options'):
                self.assertIn(expected, text)
