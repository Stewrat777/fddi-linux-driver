#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Bounded UDP integrity and kernel fragment/reassembly evidence in lab namespaces."""
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

from fragment_worker import COUNT, PORT, SIZES, TIMEOUT
from tcp_probe import snapshot, differences, stop_server

COUNTERS = ('FragOKs', 'FragFails', 'FragCreates', 'ReasmReqds', 'ReasmOKs', 'ReasmFails')


def ip_counters(text):
    lines = text.splitlines()
    for index, line in enumerate(lines[:-1]):
        if line.startswith('Ip:') and 'FragCreates' in line:
            keys = line.split()[1:]
            values = lines[index + 1].split()
            if values[0] != 'Ip:' or len(values) != len(keys) + 1:
                raise ValueError('Malformed IPv4 SNMP counters')
            fields = dict(zip(keys, map(int, values[1:])))
            return {key: fields[key] for key in COUNTERS}
    raise ValueError('IPv4 fragment counters unavailable')


def evidence(namespaces, names, identities, run):
    result = snapshot(namespaces, names, identities, run)
    result['ip'] = {name: ip_counters(run('ip', 'netns', 'exec', ns, 'cat', '/proc/net/snmp'))
                    for ns, name in zip(namespaces, names)}
    return result


def delta(before, after):
    result = differences(before, after)
    result['ip'] = {name: {key: after['ip'][name][key] - before['ip'][name][key]
                           for key in COUNTERS} for name in before['ip']}
    return result


def check_fragments(counters, sender, receiver, size):
    sent, received = counters['ip'][sender], counters['ip'][receiver]
    for name, values in counters['ip'].items():
        if any(values[key] != 0 for key in ('FragFails', 'ReasmFails')):
            raise RuntimeError(f'{name}: fragment/reassembly failures recorded')
    if size <= 4442:
        if any(values[key] != 0 for values in counters['ip'].values()
               for key in ('FragCreates', 'FragOKs', 'ReasmReqds', 'ReasmOKs')):
            raise RuntimeError('Single-frame control unexpectedly fragmented')
    else:
        # Every non-final IP fragment payload is a multiple of eight bytes.
        fragments = (size + 8 + 4448 - 1) // 4448
        if (sent['FragOKs'] < COUNT or sent['FragCreates'] < COUNT * fragments or
                received['ReasmOKs'] < COUNT or received['ReasmReqds'] < COUNT * fragments):
            raise RuntimeError('Insufficient kernel fragmentation/reassembly evidence')


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def commands(namespaces, names, size, reverse, directory):
    sender, receiver = (1, 0) if reverse else (0, 1)
    addresses = ('192.0.2.1', '192.0.2.2')
    token = uuid.uuid4().hex
    result = []
    for role, local, peer in (('receive', receiver, sender), ('send', sender, receiver)):
        result.append(['ip', 'netns', 'exec', namespaces[local], sys.executable,
                       str(Path(__file__).with_name('fragment_worker.py').resolve()), role,
                       '--address', addresses[local], '--peer', addresses[peer],
                       '--device', names[local], '--size', str(size), '--token', token,
                       '--report', str(directory / f'{role}.json'),
                       '--ready', str(directory / 'ready')])
    return result


def transfer(namespaces, names, size, reverse, directory):
    server_args, client_args = commands(namespaces, names, size, reverse, directory)
    write(directory / 'commands.json', {'receiver': server_args, 'sender': client_args})
    with (directory / 'receive.log').open('w') as log:
        server = subprocess.Popen(server_args, stdout=log, stderr=subprocess.STDOUT,
                                  start_new_session=True)
        try:
            deadline = time.monotonic() + 5
            while not (directory / 'ready').exists():
                if server.poll() is not None:
                    raise RuntimeError(f'UDP receiver exited early; inspect {directory}')
                if time.monotonic() >= deadline:
                    raise RuntimeError('UDP receiver readiness deadline exceeded')
                time.sleep(0.05)
            # Retain child ownership across SIGINT/SIGTERM, including sender.
            with (directory / 'send.log').open('w') as output:
                client = subprocess.Popen(client_args, stdout=output, stderr=subprocess.STDOUT,
                                          start_new_session=True)
                try:
                    code = client.wait(timeout=COUNT * TIMEOUT + 5)
                    if code:
                        raise RuntimeError(f'UDP sender failed; inspect {directory}')
                finally:
                    stop_server(client)
            if server.wait(timeout=5):
                raise RuntimeError(f'UDP receiver failed; inspect {directory}')
        finally:
            stop_server(server)
    reports = [json.loads((directory / f'{role}.json').read_text()) for role in ('send', 'receive')]
    for report in reports:
        if report['outcome'] != 'passed' or len(report['messages']) != COUNT:
            raise RuntimeError('Incomplete UDP integrity report')
    if reports[0]['messages'] != reports[1]['messages']:
        raise RuntimeError('Sender and receiver integrity reports differ')
    return {'payload_bytes': size, 'messages_verified': COUNT, 'port': PORT,
            'direction': 'reverse' if reverse else 'forward'}


def exercise(namespaces, names, identities, directory, run):
    summary = {'outcome': 'incomplete', 'phases': []}
    try:
        for size in SIZES:
            for reverse in (False, True):
                sender, receiver = (1, 0) if reverse else (0, 1)
                phase = directory / (f'{size}-' + ('reverse' if reverse else 'forward'))
                phase.mkdir()
                before = evidence(namespaces, names, identities, run)
                write(phase / 'before.json', before)
                print(f'Fragmentation: {names[sender]} -> {names[receiver]}, '
                      f'{COUNT} x {size}-byte UDP payloads, port {PORT}', flush=True)
                primary = None
                try:
                    result = transfer(namespaces, names, size, reverse, phase)
                except BaseException as exc:
                    primary = exc
                    raise
                finally:
                    try:
                        after = evidence(namespaces, names, identities, run)
                        write(phase / 'after.json', after)
                        counters = delta(before, after)
                        write(phase / 'deltas.json', counters)
                    except Exception as exc:
                        write(phase / 'evidence-error.json', {'error': str(exc)})
                        if primary is None:
                            raise
                check_fragments(counters, names[sender], names[receiver], size)
                summary['phases'].append(result)
                write(directory / 'summary.json', summary)
        summary['outcome'] = 'passed'
    except BaseException as exc:
        summary['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        write(directory / 'summary.json', summary)
