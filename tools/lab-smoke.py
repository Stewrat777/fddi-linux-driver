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
import subprocess
import sys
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


def validate_pair(names):
    if names[0] == names[1]:
        raise ValueError('Select two different interfaces')
    identities = [check_card(name) for name in names]
    if identities[0] == identities[1]:
        raise ValueError('Both interfaces resolve to the same PCI device')
    return identities


def smoke(names, count):
    # Only namespaces successfully created by this invocation are removed.
    prefix = 'defpa-' + uuid.uuid4().hex[:10]
    namespaces = [prefix + '-a', prefix + '-b']
    created = []
    cleanup_errors = []
    try:
        for ns, interface, address in zip(namespaces, names, ('192.0.2.1/30', '192.0.2.2/30')):
            print(f'Creating lab namespace {ns} for {interface}', flush=True)
            run('ip', 'netns', 'add', ns)
            created.append(ns)
            # Disable IPv6 autoconfiguration: this smoke test covers IPv4 only.
            run('ip', 'netns', 'exec', ns, 'sysctl', '-qw', 'net.ipv6.conf.default.disable_ipv6=1')
            run('ip', 'link', 'set', 'dev', interface, 'netns', ns)
            run('ip', 'netns', 'exec', ns, 'sysctl', '-qw',
                f'net/ipv6/conf/{interface}/disable_ipv6=1')
            run('ip', '-n', ns, 'link', 'set', 'lo', 'up')
            run('ip', '-n', ns, 'address', 'add', address, 'dev', interface)
            run('ip', '-n', ns, 'link', 'set', interface, 'up')

        # Small traffic followed by an Ethernet-sized IP packet, both directions.
        # A later qualification pass must cover the FDDI MTU and sustained load.
        for size in (56, 1472):
            for ns, peer in zip(namespaces, ('192.0.2.2', '192.0.2.1')):
                print(run('ip', 'netns', 'exec', ns, 'ping', '-n', '-c', str(count),
                          '-w', '30', '-M', 'do', '-s', str(size), peer))
        for ns in namespaces:
            print(run('ip', '-n', ns, '-s', 'link', 'show'))
    finally:
        for ns in reversed(created):
            try:
                # No background processes are launched. Deleting the namespace
                # returns physical devices to the initial namespace automatically.
                run('ip', 'netns', 'delete', ns)
            except subprocess.CalledProcessError as exc:
                cleanup_errors.append(f'{ns}: {exc.stderr}')
        if cleanup_errors:
            raise RuntimeError('Namespace cleanup failed; inspect manually:\n' + '\n'.join(cleanup_errors))
    for interface in names:
        check_card(interface)
    print('PASS: IPv4 probes completed; cards returned DOWN and unaddressed.')
    print('This is not a throughput, interoperability or production qualification result.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('interfaces', nargs=2, metavar='IFACE')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--isolated-lab', action='store_true')
    parser.add_argument('--count', type=int, default=5, choices=range(1, 21), metavar='1..20')
    args = parser.parse_args()
    if args.execute and not args.isolated_lab:
        parser.error('--execute requires --isolated-lab; GBR equipment is off-limits')
    identities = validate_pair(args.interfaces)
    for interface, identity in zip(args.interfaces, identities):
        print(f'{interface}: {identity}')
    print('Plan: two private namespaces, 192.0.2.1/30 and 192.0.2.2/30, bidirectional ping, cleanup.')
    if not args.execute:
        print('Read-only preflight complete. No network configuration changed.')
        return
    if os.geteuid() != 0:
        parser.error('Execution requires root')
    smoke(args.interfaces, args.count)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError):
            print(exc.stderr, file=sys.stderr)
        sys.exit(1)
