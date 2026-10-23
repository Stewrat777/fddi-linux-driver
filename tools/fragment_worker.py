#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Private UDP worker for fragmentation_probe; synthetic lab data, not ALHP."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import socket
import struct
import time

PORT = 18001
SIZES = (4442, 4443, 8192, 32768, 65507)
COUNT = 5
TIMEOUT = 3.0
# Linux UAPI linux/in.h; Python does not expose these on every build.
IP_MTU_DISCOVER = getattr(socket, 'IP_MTU_DISCOVER', 10)
IP_PMTUDISC_DONT = 0


def payload(size, token, sequence):
    seed = f'{token}:{size}:{sequence}'.encode('ascii')
    return struct.pack('!I', sequence) + hashlib.shake_256(seed).digest(size - 4)


def configure(sock, address, device):
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, device.encode() + b'\0')
    sock.setsockopt(socket.IPPROTO_IP, IP_MTU_DISCOVER, IP_PMTUDISC_DONT)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, 30)
    # Literal document value; interpretation as "maximum throughput" unresolved.
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 4)
    sock.bind((address, PORT))
    sock.settimeout(TIMEOUT)
    return {'pmtu_discover': sock.getsockopt(socket.IPPROTO_IP, IP_MTU_DISCOVER),
            'ttl': sock.getsockopt(socket.IPPROTO_IP, socket.IP_TTL),
            'tos': sock.getsockopt(socket.IPPROTO_IP, socket.IP_TOS)}


def receive(sock, peer, size, token, report, ready):
    ready()
    seen = set()
    deadline = time.monotonic() + COUNT * TIMEOUT + 5
    while len(seen) < COUNT:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Receiver deadline exceeded')
        sock.settimeout(min(TIMEOUT, remaining))
        data, _, flags, source = sock.recvmsg(65535)
        if source != peer or flags & socket.MSG_TRUNC or len(data) != size:
            raise ValueError('Unexpected peer, truncated datagram or wrong length')
        sequence = struct.unpack('!I', data[:4])[0]
        if sequence >= COUNT or sequence in seen:
            raise ValueError('Unexpected or duplicate sequence')
        expected = payload(size, token, sequence)
        if data != expected:
            raise ValueError('Payload corruption or wrong test token')
        digest = hashlib.sha256(data).hexdigest()
        record = {'sequence': sequence, 'bytes': len(data), 'sha256': digest}
        report['messages'].append(record)
        seen.add(sequence)
        # Small acknowledgements do not exercise reverse fragmentation.
        sock.sendto(json.dumps(record).encode('ascii'), peer)


def send(sock, peer, size, token, report):
    sock.connect(peer)
    for sequence in range(COUNT):
        data = payload(size, token, sequence)
        expected = {'sequence': sequence, 'bytes': size,
                    'sha256': hashlib.sha256(data).hexdigest()}
        if sock.send(data) != size:
            raise RuntimeError('Short UDP send')
        report['sent'] += 1
        ack = json.loads(sock.recv(1024))
        if ack != expected:
            raise ValueError('Receiver acknowledgement failed integrity/sequence check')
        report['messages'].append(ack)
        time.sleep(0.05)  # One outstanding message; bounded low-rate check.


def terminate(signum, frame):
    raise KeyboardInterrupt('Worker terminated')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=('send', 'receive'))
    parser.add_argument('--address', choices=('192.0.2.1', '192.0.2.2'), required=True)
    parser.add_argument('--peer', choices=('192.0.2.1', '192.0.2.2'), required=True)
    parser.add_argument('--device', required=True)
    parser.add_argument('--size', type=int, choices=SIZES, required=True)
    parser.add_argument('--token', required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--ready', type=Path, required=True)
    args = parser.parse_args()
    if args.address == args.peer:
        parser.error('Endpoints must differ')
    report = {'role': args.role, 'size': args.size, 'sent': 0,
              'messages': [], 'outcome': 'incomplete'}
    signal.signal(signal.SIGTERM, terminate)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            report['socket_options'] = configure(sock, args.address, args.device)
            if report['socket_options']['pmtu_discover'] != IP_PMTUDISC_DONT:
                raise RuntimeError('Automatic fragmentation not enabled')
            peer = (args.peer, PORT)
            if args.role == 'receive':
                receive(sock, peer, args.size, args.token, report,
                        lambda: args.ready.write_text('bound\n'))
            else:
                send(sock, peer, args.size, args.token, report)
            report['outcome'] = 'passed'
    except (Exception, KeyboardInterrupt) as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        args.report.write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['outcome'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
