#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Bounded iperf3 TCP/UDP exercises inside the isolated lab lifecycle."""
import json
from pathlib import Path
import re
import subprocess
import time


def aer_snapshot(pci_paths):
    result = {}
    for device in pci_paths:
        for path in (Path(device), *Path(device).parents):
            if not re.fullmatch(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]', path.name):
                continue
            for item in sorted(path.glob('aer_*')):
                if not item.is_file():
                    continue
                try:
                    text = item.read_text().strip()
                    if text.isdigit():
                        result[f'{path.name}/{item.name}'] = int(text)
                    else:
                        for line in text.splitlines():
                            key, value = line.split()
                            result[f'{path.name}/{item.name}/{key}'] = int(value)
                except (OSError, ValueError) as exc:
                    result[f'{path.name}/{item.name}/unavailable'] = str(exc)
    return result


def snapshot(namespaces, names, pci_paths, run):
    return {
        'interfaces': {name: json.loads(run('ip', '-n', ns, '-j', '-s', 'link', 'show',
                                            'dev', name))[0]['stats64']
                       for ns, name in zip(namespaces, names)},
        'aer': aer_snapshot(pci_paths),
    }


def differences(before, after):
    return {
        'interfaces': {
            name: {direction: {key: value - before['interfaces'][name][direction][key]
                               for key, value in counters.items()
                               if isinstance(value, int) and key in before['interfaces'][name][direction]}
                   for direction, counters in stats.items()}
            for name, stats in after['interfaces'].items()},
        'aer': {key: value - before['aer'][key]
                for key, value in after['aer'].items()
                if isinstance(value, int) and isinstance(before['aer'].get(key), int)},
    }


def stop_server(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=3)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=3)


def tcp_commands(namespaces, names, seconds, reverse):
    port = '5202' if reverse else '5201'
    server = ['ip', 'netns', 'exec', namespaces[1], 'iperf3', '-4', '-s', '-1',
              '-B', '192.0.2.2', '--bind-dev', names[1], '-p', port, '-J']
    client = ['ip', 'netns', 'exec', namespaces[0], 'iperf3', '-4', '-c', '192.0.2.2',
              '-B', '192.0.2.1', '--bind-dev', names[0], '-p', port,
              '-P', '1', '-t', str(seconds), '--connect-timeout', '5000', '-J']
    if reverse:
        client.append('-R')
    return server, client, port


def udp_commands(namespaces, names, seconds, reverse, rate):
    if rate not in (10, 50, 90):
        raise ValueError('UDP rates are limited to the 10/50/90 Mbps profile')
    server, client, port = tcp_commands(namespaces, names, seconds, reverse)
    client += ['-u', '-b', f'{rate}M', '-l', '1472', '--dont-fragment']
    return server, client, port


def udp_summary(client, server, reverse, seconds, rate, direction):
    # Use the actual receiver's report, not a sender-side loss estimate.
    receiver = client if reverse else server
    sender = server if reverse else client
    received = receiver['end'].get('sum_received') or receiver['end']['sum']
    sent = sender['end'].get('sum_sent') or sender['end']['sum']
    if received.get('sender') is True:
        raise ValueError('UDP summary is not from the receiver')
    if received['bytes'] <= 0 or received['seconds'] < seconds * 0.9:
        raise RuntimeError('Incomplete UDP transfer; inspect saved JSON')
    return {'direction': direction, 'target_mbps': rate, 'udp_payload_bytes': 1472,
            'sender_mbps': sent['bits_per_second'] / 1e6,
            'receiver_mbps': received['bits_per_second'] / 1e6,
            'received_bytes': received['bytes'], 'seconds': received['seconds'],
            'receiver_packet_count': received['packets'],
            'lost_packets': received['lost_packets'], 'lost_percent': received['lost_percent'],
            'jitter_ms': received['jitter_ms']}


def transfer(namespaces, names, seconds, reverse, directory, run, udp_rate=None):
    label = 'reverse' if reverse else 'forward'
    if udp_rate is None:
        server_args, client_args, port = tcp_commands(namespaces, names, seconds, reverse)
    else:
        server_args, client_args, port = udp_commands(namespaces, names, seconds, reverse, udp_rate)
    protocol = 'TCP' if udp_rate is None else f'UDP {udp_rate} Mbps'
    (directory / f'{label}-commands.json').write_text(json.dumps({
        'server': server_args, 'client': client_args}, indent=2) + '\n')
    direction = f'{names[1]} -> {names[0]}' if reverse else f'{names[0]} -> {names[1]}'
    print(f'{protocol} {direction}: {seconds} seconds, one stream; waiting for result...', flush=True)
    with (directory / f'{label}-server.json').open('w') as output:
        server = subprocess.Popen(server_args, stdout=output, stderr=subprocess.STDOUT,
                                  start_new_session=True)
        try:
            deadline = time.monotonic() + 5
            while True:
                if server.poll() is not None:
                    raise RuntimeError(f'iperf3 server exited early; inspect {directory}/{label}-server.json')
                # Observe the bound listener without consuming its one client slot.
                if run('ip', 'netns', 'exec', namespaces[1], 'ss', '-H', '-ltn',
                       f'sport = :{port}').strip():
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError('Timed out waiting for the lab-only iperf3 listener')
                time.sleep(0.1)
            try:
                client = subprocess.run(client_args, capture_output=True, text=True,
                                        timeout=seconds + 20)
            except subprocess.TimeoutExpired as exc:
                (directory / f'{label}-client-timeout.txt').write_text(str(exc))
                raise
            (directory / f'{label}-client.json').write_text(client.stdout)
            (directory / f'{label}-client.stderr').write_text(client.stderr)
            if client.returncode:
                raise RuntimeError(f'iperf3 client failed (exit {client.returncode}); inspect {directory}')
            server_code = server.wait(timeout=5)
            if server_code:
                raise RuntimeError(f'iperf3 server failed (exit {server_code}); inspect {directory}')
        finally:
            # Always reap our server before namespace deletion, on every path.
            stop_server(server)
    result = json.loads(client.stdout)
    if result.get('error'):
        raise RuntimeError(f'iperf3 reported: {result["error"]}')
    if udp_rate is not None:
        server_result = json.loads((directory / f'{label}-server.json').read_text())
        if server_result.get('error'):
            raise RuntimeError(f'iperf3 server reported: {server_result["error"]}')
        summary = udp_summary(result, server_result, reverse, seconds, udp_rate, direction)
        print('UDP result: ' + json.dumps(summary), flush=True)
        return summary
    sent, received = result['end']['sum_sent'], result['end']['sum_received']
    if received['bytes'] <= 0 or received['seconds'] < seconds * 0.9:
        raise RuntimeError(f'Incomplete TCP transfer; inspect {directory}')
    summary = {'direction': direction, 'sender_mbps': sent['bits_per_second'] / 1e6,
               'receiver_mbps': received['bits_per_second'] / 1e6,
               'received_bytes': received['bytes'], 'seconds': received['seconds'],
               'retransmits': sent.get('retransmits')}
    print('TCP result: ' + json.dumps(summary), flush=True)
    return summary


def exercise(namespaces, names, seconds, pci_paths, directory, run, protocol="tcp"):
    if not 5 <= seconds <= 60:
        raise ValueError('Duration must be 5..60 seconds per direction')
    if protocol not in ('tcp', 'udp'):
        raise ValueError('Protocol must be tcp or udp')
    before = snapshot(namespaces, names, pci_paths, run)
    (directory / 'before.json').write_text(json.dumps(before, indent=2) + '\n')
    summaries = []
    outcome = 'incomplete'
    try:
        if protocol == 'tcp':
            for reverse in (False, True):
                summaries.append(transfer(namespaces, names, seconds, reverse, directory, run))
        else:
            for rate in (10, 50, 90):
                for reverse in (False, True):
                    label = f'{rate}M-' + ('reverse' if reverse else 'forward')
                    phase = directory / label
                    phase.mkdir()
                    phase_before = snapshot(namespaces, names, pci_paths, run)
                    (phase / 'before.json').write_text(json.dumps(phase_before, indent=2) + '\n')
                    try:
                        summaries.append(transfer(namespaces, names, seconds, reverse, phase, run,
                                                  udp_rate=rate))
                    finally:
                        try:
                            phase_after = snapshot(namespaces, names, pci_paths, run)
                            (phase / 'after.json').write_text(json.dumps(phase_after, indent=2) + '\n')
                            (phase / 'deltas.json').write_text(json.dumps(
                                differences(phase_before, phase_after), indent=2) + '\n')
                        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
                            print(f'UDP phase counters unavailable: {exc}', flush=True)
        outcome = 'transfers completed'
    finally:
        # Do not let an evidence-collection failure hide the transfer failure.
        try:
            after = snapshot(namespaces, names, pci_paths, run)
            delta = differences(before, after)
            (directory / 'after.json').write_text(json.dumps(after, indent=2) + '\n')
            (directory / 'deltas.json').write_text(json.dumps(delta, indent=2) + '\n')
            print(protocol.upper() + ' counter deltas: ' + json.dumps(delta), flush=True)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            outcome += '; counter collection failed: ' + str(exc)
            print(outcome, flush=True)
        (directory / 'summary.json').write_text(json.dumps({
            'outcome': outcome, 'transfers': summaries}, indent=2) + '\n')
