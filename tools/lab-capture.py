#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Bounded, no-probe packet recording on one unused isolated-lab DEFPA card.

Default is read-only preflight. Execution brings the card UP in a private
namespace without assigning IP addresses. The adapter still participates in
FDDI; this is not an electrically passive or guaranteed zero-transmit tap.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('capture_lab_checks', ROOT / 'tools/lab-smoke.py')
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)
from tcp_probe import aer_snapshot, stop_server

SNAPLEN = 4608
MAX_PACKETS = 10000


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def capture_command(namespace, interface, tcpdump):
    # No BPF filter: retain non-IP, protocol 61 and all IP fragments as well.
    # Default promiscuous mode is intentional; do not use -p or -i any.
    # stdout is an inherited parent-owned file, so privilege dropping does not
    # require giving tcpdump access to the private result directory.
    return ['ip', 'netns', 'exec', namespace, tcpdump, '-i', interface,
            '-nn', '-U', '-s', str(SNAPLEN), '-c', str(MAX_PACKETS), '-w', '-']


def record(command, seconds, directory):
    write(directory / 'capture-command.json', {'argv': command, 'seconds': seconds,
                                             'snaplen': SNAPLEN, 'packet_limit': MAX_PACKETS})
    with (directory / 'frames.pcap').open('wb') as output, \
         (directory / 'capture.log').open('w') as log:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output,
                                 stderr=log, start_new_session=True)
        try:
            try:
                code = child.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                # tcpdump handles SIGINT by flushing pcap and capture statistics.
                child.send_signal(signal.SIGINT)
                code = child.wait(timeout=5)
            if code:
                raise RuntimeError(f'tcpdump failed (exit {code}); inspect {directory}/capture.log')
        finally:
            stop_server(child)


def pcap_count(path):
    # Validate the recorded classic pcap before decoding it. Linux FDDI is
    # LINKTYPE_FDDI=10. Refuse cooked/Ethernet files instead of mislabelling them.
    magics = {b'\xd4\xc3\xb2\xa1': '<', b'\xa1\xb2\xc3\xd4': '>',
              b'\x4d\x3c\xb2\xa1': '<', b'\xa1\xb2\x3c\x4d': '>'}
    with path.open('rb') as source:
        header = source.read(24)
        if len(header) != 24 or header[:4] not in magics:
            raise ValueError('Missing/unsupported pcap header; capture may have failed')
        order = magics[header[:4]]
        major, minor, _, _, snaplen, linktype = struct.unpack(order + 'HHiiII', header[4:])
        if (major, minor) != (2, 4) or linktype != 10 or not 0 < snaplen <= SNAPLEN:
            raise ValueError('Expected bounded native FDDI pcap (link type 10)')
        count = 0
        while True:
            record_header = source.read(16)
            if not record_header:
                break
            if len(record_header) != 16:
                raise ValueError('Truncated pcap record header')
            _, _, included, original = struct.unpack(order + 'IIII', record_header)
            if included > snaplen or included > original or len(source.read(included)) != included:
                raise ValueError('Invalid/truncated pcap record')
            count += 1
            if count > MAX_PACKETS:
                raise ValueError('Capture exceeds packet limit')
    return count


def decode(directory, tcpdump):
    count = pcap_count(directory / 'frames.pcap')
    command = [tcpdump, '-nn', '-e', '-vv', '-tttt', '-r', str(directory / 'frames.pcap')]
    with (directory / 'frames.txt').open('w') as output, \
         (directory / 'decode.log').open('w') as log:
        subprocess.run(command, check=True, stdout=output, stderr=log, timeout=30)
    return count


def evidence(namespace, interface, identity):
    return {'interface': json.loads(lab.run('ip', '-n', namespace, '-j', '-s',
                                          'address', 'show', 'dev', interface)),
            'aer': aer_snapshot([identity])}


def capture(interface, identity, seconds, directory, tcpdump):
    namespace = 'defpa-cap-' + uuid.uuid4().hex[:10]
    created = moved = False
    primary = None
    cleanup_errors = []
    report = {'outcome': 'incomplete', 'interface': interface, 'pci_path': identity,
              'namespace': namespace, 'duration_limit_seconds': seconds,
              'capture_is_not_zero_transmit': True}
    try:
        lab.run('ip', 'netns', 'add', namespace)
        created = True
        lab.run('ip', 'netns', 'exec', namespace, 'sysctl', '-qw',
                'net.ipv6.conf.default.disable_ipv6=1')
        lab.run('ip', 'link', 'set', 'dev', interface, 'netns', namespace)
        moved = True
        lab.run('ip', 'netns', 'exec', namespace, 'sysctl', '-qw',
                f'net/ipv6/conf/{interface}/disable_ipv6=1')
        lab.run('ip', '-n', namespace, 'link', 'set', 'dev', interface, 'up')
        write(directory / 'before.json', evidence(namespace, interface, identity))
        try:
            record(capture_command(namespace, interface, tcpdump), seconds, directory)
        finally:
            try:
                write(directory / 'after.json', evidence(namespace, interface, identity))
            except Exception as exc:
                write(directory / 'evidence-error.json', {'error': str(exc)})
                # Packet recording success does not imply successful diagnostics.
                report['counter_collection_error'] = str(exc)
        report['recorded_packets'] = decode(directory, tcpdump)
        report['outcome'] = 'recorded' if report['recorded_packets'] else 'empty capture'
    except BaseException as exc:
        primary = exc
        report['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        # record() has already stopped/reaped its only owned child.
        if created:
            try:
                lab.run('ip', 'netns', 'delete', namespace)
            except (OSError, subprocess.CalledProcessError) as exc:
                cleanup_errors.append(lab.failure_details(exc))
        if moved:
            try:
                lab.wait_for_card(interface)
            except (ValueError, OSError, subprocess.CalledProcessError) as exc:
                cleanup_errors.append(lab.failure_details(exc))
        report['cleanup_errors'] = cleanup_errors
        write(directory / 'summary.json', report)
        if cleanup_errors:
            message = 'Capture cleanup failed: ' + '; '.join(cleanup_errors)
            if primary is not None:
                message += '\nOriginal failure: ' + lab.failure_details(primary)
            raise RuntimeError(message) from primary
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('interface')
    parser.add_argument('--seconds', type=int, default=30, choices=range(5, 61), metavar='5..60')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--isolated-lab', action='store_true')
    args = parser.parse_args()
    if args.execute and not args.isolated_lab:
        parser.error('--execute requires --isolated-lab; GBR/production rings are off-limits')
    identity = lab.check_card(args.interface)
    tcpdump = shutil.which('tcpdump')
    if not tcpdump:
        raise ValueError('tcpdump is required; install it from normal package repositories')
    print(f'{args.interface}: {identity}')
    print(f'Capture plan: {args.seconds}s maximum, {MAX_PACKETS} frames maximum, '
          f'{SNAPLEN}-byte snapshot, promiscuous LLC reception, no test/probe sends.')
    print('Private namespace, no assigned IP addresses. Card still participates in FDDI.')
    if not args.execute:
        print('Read-only preflight passed; no capture or configuration change performed.')
        return
    if os.geteuid() != 0:
        parser.error('Execution requires root')
    directory = ROOT / 'build-results' / ('capture-' + uuid.uuid4().hex[:12])
    directory.mkdir(mode=0o700, parents=True)
    (directory / 'tcpdump-version.txt').write_text(lab.run(tcpdump, '--version'))
    print(f'Results: {directory}', flush=True)
    previous = signal.signal(signal.SIGTERM, lab.terminate)
    try:
        report = capture(args.interface, identity, args.seconds, directory, tcpdump)
    finally:
        signal.signal(signal.SIGTERM, previous)
    print(f"{report['outcome']}: {report['recorded_packets']} frames; "
          'interface returned DOWN/unaddressed. Inspect capture.log for capture drops.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('INTERRUPTED: attempted capture cleanup', file=sys.stderr)
        raise SystemExit(130)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print('FAIL: ' + lab.failure_details(exc), file=sys.stderr)
        raise SystemExit(1)
