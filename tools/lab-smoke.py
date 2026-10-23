#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""One-shot, isolated IPv4 smoke test for two otherwise unused DEFPA cards.

Default is a read-only preflight. --execute --isolated-lab acknowledges that
both physical cards and all attached cables belong to the dedicated test lab.
No default routes, bridges, forwarding or external destinations are created.
"""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import shlex
import shutil
import subprocess
import sys
import time
import uuid


def run(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True).stdout


def check_card(name, sysroot=Path('/sys/class/net')):
    if not re.fullmatch(r'[A-Za-z0-9_.:-]{1,15}', name):
        raise ValueError(f'Invalid interface name: {name!r}')
    base = sysroot / name
    if (base / 'type').read_text().strip() != '774':  # ARPHRD_FDDI
        raise ValueError(f'{name}: not a native FDDI interface')
    device = (base / 'device').resolve(strict=True)
    if ((device / 'vendor').read_text().strip(),
            (device / 'device').read_text().strip()) != ('0x1011', '0x000f'):
        raise ValueError(f'{name}: not PCI 1011:000f')
    module = (device / 'driver/module').resolve(strict=True).name
    if module != 'defpa_external':
        raise ValueError(f'{name}: expected defpa_external, found {module}')
    if (base / 'master').exists():
        raise ValueError(f'{name}: attached to a bridge/bond/other master')
    addresses = json.loads(run('ip', '-j', 'address', 'show', 'dev', name))
    if len(addresses) != 1:
        raise ValueError(f'{name}: cannot establish interface identity')
    info = addresses[0]
    if 'UP' in info.get('flags', []) or info.get('addr_info'):
        raise ValueError(f'{name}: must be DOWN with no assigned IP addresses')
    for family in ('-4', '-6'):
        if json.loads(run('ip', '-j', family, 'route', 'show', 'table', 'all', 'dev', name)):
            raise ValueError(f'{name}: has routes; refusing to use it')
    return str(device)


def failure_details(exc):
    if isinstance(exc, subprocess.CalledProcessError):
        command = shlex.join(str(arg) for arg in exc.cmd)
        parts = [f'command failed (exit {exc.returncode}): {command}']
        if exc.stdout:
            parts.append('stdout: ' + exc.stdout.strip())
        if exc.stderr:
            parts.append('stderr: ' + exc.stderr.strip())
        return '\n'.join(parts)
    return str(exc)


def wait_for_card(name, timeout=3.0):
    # Namespace destruction runs asynchronously. A physical netdevice may
    # briefly be absent from initial-netns sysfs after ip netns delete returns.
    # Retry only disappearance, not a present interface with an unsafe state.
    deadline = time.monotonic() + timeout
    while True:
        try:
            return check_card(name)
        except FileNotFoundError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.1)


def validate_pair(names):
    if names[0] == names[1]:
        raise ValueError('Select two different interfaces')
    identities = [check_card(name) for name in names]
    if identities[0] == identities[1]:
        raise ValueError('Both interfaces resolve to the same PCI device')
    return identities


def probe_sizes(names, full_mtu=False, sysroot=Path('/sys/class/net')):
    sizes = (56, 1472)
    if full_mtu:
        # Do not change MTU to make a test pass. Check the existing native FDDI
        # MTU before moving either device. IPv4 (20) + ICMP echo header (8).
        for name in names:
            mtu = int((sysroot / name / 'mtu').read_text().strip())
            if mtu != 4470:
                raise ValueError(f'{name}: full-MTU test requires MTU 4470, found {mtu}')
        sizes += (4470 - 20 - 8,)
    return sizes


def failure_snapshot(created, namespaces, names):
    # Capture evidence while the moved devices still exist in their namespaces.
    # A diagnostic failure must not replace the test error or skip cleanup.
    for ns in created:
        interface = names[namespaces.index(ns)]
        for args in (('ip', '-n', ns, '-details', '-statistics', 'link', 'show'),
                     ('ip', '-n', ns, '-4', 'neigh', 'show'),
                     ('ip', '-n', ns, '-4', 'route', 'show')):
            print(f'Diagnostic ({interface}): {shlex.join(args)}', flush=True)
            try:
                print(run(*args), flush=True)
            except (OSError, subprocess.CalledProcessError) as exc:
                print('Diagnostic unavailable: ' + failure_details(exc), flush=True)
    try:
        lines = Path('/proc/interrupts').read_text().splitlines()
        relevant = [line for line in lines
                    if re.match(r'\s*17:', line) or any(x in line for x in ('fddi', 'defxx', 'defpa'))]
        print('FDDI/shared IRQ snapshot:\n' + '\n'.join(relevant), flush=True)
    except OSError as exc:
        print('Interrupt snapshot unavailable: ' + str(exc), flush=True)


def smoke(names, count, sizes=(56, 1472), exercise=None):
    # Only namespaces successfully created by this invocation are removed.
    prefix = 'defpa-' + uuid.uuid4().hex[:10]
    namespaces = [prefix + '-a', prefix + '-b']
    created = []
    moved = []
    cleanup_errors = []
    primary_error = None
    try:
        for ns, interface, address in zip(namespaces, names, ('192.0.2.1/30', '192.0.2.2/30')):
            print(f'Creating lab namespace {ns} for {interface}', flush=True)
            run('ip', 'netns', 'add', ns)
            created.append(ns)
            # Disable IPv6 autoconfiguration: this smoke test covers IPv4 only.
            run('ip', 'netns', 'exec', ns, 'sysctl', '-qw', 'net.ipv6.conf.default.disable_ipv6=1')
            run('ip', 'link', 'set', 'dev', interface, 'netns', ns)
            moved.append(interface)
            run('ip', 'netns', 'exec', ns, 'sysctl', '-qw',
                f'net/ipv6/conf/{interface}/disable_ipv6=1')
            run('ip', '-n', ns, 'link', 'set', 'lo', 'up')
            run('ip', '-n', ns, 'address', 'add', address, 'dev', interface)
            run('ip', '-n', ns, 'link', 'set', interface, 'up')

        # Each size is tested in both directions with fragmentation prohibited.
        for size in sizes:
            for ns, interface, peer in zip(namespaces, names, ('192.0.2.2', '192.0.2.1')):
                print(run('ip', 'netns', 'exec', ns, 'ping', '-n', '-c', str(count),
                          '-w', '30', '-I', interface, '-M', 'do', '-s', str(size), peer))
        if exercise is not None:
            exercise(namespaces, names)
        for ns in namespaces:
            print(run('ip', '-n', ns, '-s', 'link', 'show'))
    except BaseException as exc:
        primary_error = exc
        if isinstance(exc, Exception):
            failure_snapshot(created, namespaces, names)
        raise
    finally:
        for ns in reversed(created):
            try:
                # Exercise callbacks reap their owned children before returning.
                # Deletion returns physical devices to the initial namespace.
                run('ip', 'netns', 'delete', ns)
            except (OSError, subprocess.CalledProcessError) as exc:
                cleanup_errors.append(f'{ns}: {getattr(exc, "stderr", None) or exc}')
        # Check recovery on failure as well as success. Continue checking the
        # second interface if the first fails; preserve all cleanup errors.
        for interface in moved:
            try:
                wait_for_card(interface)
            except (ValueError, OSError, subprocess.CalledProcessError) as exc:
                cleanup_errors.append(f'{interface}: final state check failed: {exc}')
        if cleanup_errors:
            details = 'Namespace cleanup failed; inspect manually:\n' + '\n'.join(cleanup_errors)
            if primary_error is not None:
                details += '\nOriginal failure:\n' + failure_details(primary_error)
            raise RuntimeError(details) from primary_error
    print('PASS: IPv4 probes completed; cards returned DOWN and unaddressed.')
    print('These bounded checks do not establish long-term reliability or production qualification.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('interfaces', nargs=2, metavar='IFACE')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--isolated-lab', action='store_true')
    traffic = parser.add_mutually_exclusive_group()
    traffic.add_argument('--tcp', action='store_true',
                        help='also run bounded iperf3 TCP tests in both directions')
    traffic.add_argument('--udp', action='store_true',
                         help='also test UDP at 10, 50 and 90 Mbps, each direction')
    traffic.add_argument('--fragmentation', action='store_true',
                         help='verify bounded UDP fragmentation/reassembly and payload integrity')
    parser.add_argument('--seconds', type=int, default=30, choices=range(5, 61),
                        metavar='5..60', help='duration per direction/rate (default 30)')
    parser.add_argument('--full-mtu', action='store_true',
                        help='also test 4470-byte IPv4 packets; both existing MTUs must be 4470')
    parser.add_argument('--count', type=int, default=5, choices=range(1, 21), metavar='1..20')
    args = parser.parse_args()
    if args.execute and not args.isolated_lab:
        parser.error('--execute requires --isolated-lab; GBR equipment is off-limits')
    identities = validate_pair(args.interfaces)
    sizes = probe_sizes(args.interfaces, args.full_mtu or args.fragmentation)
    if (args.tcp or args.udp) and not shutil.which('iperf3'):
        raise ValueError('Throughput testing requires iperf3; install it from normal repositories first')
    for interface, identity in zip(args.interfaces, identities):
        print(f'{interface}: {identity}')
    print('Plan: two private namespaces, 192.0.2.1/30 and 192.0.2.2/30, bidirectional ping, cleanup.')
    print('IPv4 packet sizes (bytes, fragmentation prohibited): ' +
          ', '.join(str(size + 28) for size in sizes))
    if args.udp:
        print(f'UDP plan: 10, 50, 90 Mbps, {args.seconds} seconds each direction/rate; '
              '1472-byte datagrams, fragmentation prohibited.')
    if args.tcp:
        print(f'TCP plan: one stream, {args.seconds} seconds each direction, lab-only listeners.')
    if args.fragmentation:
        print('Fragmentation plan: five messages per size/direction at 4442, 4443, 8192, '
              '32768 and 65507 bytes; UDP port 18001, automatic IP fragmentation, integrity checks.')
    if not args.execute:
        print('Read-only preflight complete. No network configuration changed.')
        return
    if os.geteuid() != 0:
        parser.error('Execution requires root')
    exercise = None
    if args.tcp or args.udp:
        from tcp_probe import exercise as iperf_exercise
        protocol = 'udp' if args.udp else 'tcp'
        # No results directory is created by a read-only preflight.
        directory = Path(__file__).resolve().parents[1] / 'build-results' / (protocol + '-' + uuid.uuid4().hex[:12])
        directory.mkdir(parents=True, mode=0o755)
        version = run('iperf3', '--version')
        (directory / 'iperf-version.txt').write_text(version)
        print(f'{protocol.upper()} JSON results: {directory}', flush=True)
        def exercise(namespaces, names):
            iperf_exercise(namespaces, names, args.seconds, identities, directory, run, protocol=protocol)

    if args.fragmentation:
        from fragmentation_probe import exercise as fragmentation_exercise
        protocol = 'fragmentation'
        directory = Path(__file__).resolve().parents[1] / 'build-results' / ('fragmentation-' + uuid.uuid4().hex[:12])
        directory.mkdir(parents=True, mode=0o755)
        print(f'Fragmentation JSON results: {directory}', flush=True)
        def exercise(namespaces, names):
            fragmentation_exercise(namespaces, names, identities, directory, run)

    # Convert SIGTERM into a Python exception so the cleanup finally runs.
    # Ctrl-C already raises KeyboardInterrupt. SIGKILL/crashes cannot be handled.
    previous = signal.signal(signal.SIGTERM, terminate)
    try:
        if exercise is None:
            smoke(args.interfaces, args.count, sizes)
        else:
            smoke(args.interfaces, args.count, sizes, exercise)
            print(f'{protocol.upper()} transfers completed; inspect JSON, traffic metrics, counter and PCIe deltas.')
    finally:
        signal.signal(signal.SIGTERM, previous)


def terminate(signum, frame):
    raise KeyboardInterrupt('Lab test terminated; attempting cleanup')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt as exc:
        print(f'INTERRUPTED: {exc or "attempted cleanup"}', file=sys.stderr)
        sys.exit(130)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f'FAIL: {failure_details(exc)}', file=sys.stderr)
        sys.exit(1)
