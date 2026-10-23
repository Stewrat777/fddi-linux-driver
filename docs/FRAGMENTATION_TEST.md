# Bounded UDP fragmentation and integrity check

The initial bounded test passed over FDDI on 2026-10-23; see the results below.
It uses the existing one-PC/two-card isolated namespace lifecycle. No driver/kernel change is
required. GBR equipment and production networks remain off-limits.

## Profile and evidence

Use --fragmentation, mutually exclusive with --tcp and --udp. Both existing
MTUs must be 4470; the harness refuses to change MTU. Baseline bidirectional
IPv4 pings include the full MTU with fragmentation prohibited, followed by
five sequential UDP messages at each payload size in each direction:

| UDP payload bytes | IPv4 length before fragmentation | Expected frames per data message |
| --- | --- | --- |
| 4442 | 4470 | 1 (control, no fragmentation) |
| 4443 | 4471 | 2 |
| 8192 | 8220 | 2 |
| 32768 | 32796 | 8 |
| 65507 | 65535 | 15 |

Lengths assume a 20-byte IPv4 header and 8-byte UDP header. Non-final IP
fragment payloads must be multiples of eight bytes, so the effective fragment
payload ceiling at this MTU is 4448 bytes. The maximum case is the standard
IPv4 UDP limit, not a confirmed maximum for the user's application.
The test emits 50 data messages total, with small acknowledgements. There
is one outstanding message at a time, a 50 ms pause after acknowledgement,
a three-second socket timeout, and no retry hiding loss. It is an integrity
and fragmentation check, not a throughput or saturation measurement.

Both sockets bind UDP port 18001, their private 192.0.2.1/192.0.2.2 addresses
and their FDDI interfaces inside the namespaces. This deliberately tests both
source and destination port 18001; the application's source-port requirement
is not yet confirmed. IP_MTU_DISCOVER=IP_PMTUDISC_DONT explicitly permits
kernel IPv4 fragmentation (DF clear), with no manual fragments, raw socket,
UDP segmentation offload request or application-level splitting. TTL is 30.
The literal ToS byte is 4, as stated in the supplied document; its description
as maximum throughput is unresolved (the original IPv4 throughput mask is 8).
Socket options are read back and retained in each worker report.

The receiver compares every byte with a deterministic, per-phase nonce and
sequence-dependent synthetic payload. Wrong lengths, truncation, unexpected
peers, duplicate/out-of-range sequences and corruption fail. A small reply
contains the verified sequence, length and SHA-256 digest; the sender verifies
it. This is synthetic UDP data, not a reproduction of the application message
format, ALHP/protocol 61, or its 40-byte IP header.

Every phase retains worker commands, stdout/stderr logs, per-message lengths
and hashes, actual send count, socket settings, and before/after/delta FDDI,
PCIe AER and namespace IPv4 SNMP counters in ignored
build-results/fragmentation-*/. A partial failure retains an incomplete summary.
Fragmented phases require sender FragOKs/FragCreates and receiver
ReasmReqds/ReasmOKs deltas at least as large as this profile requires;
FragFails/ReasmFails must remain zero. The control requires zero fragment/
reassembly deltas. Evidence collection failure cannot produce a pass.
Counters provide kernel evidence, not a decoded wire capture of every fragment.
Inspect FDDI and AER deltas even after an integrity pass; existing correctable
PCIe errors are still an independent unresolved hardware-path issue.

## Running on the isolated lab (separate approval required)

First inspect current boot/module/card state; do not assume the prior temporary
sm_off boot or loaded signed module survived a reboot. The scalable-mode
initialization fault remains unresolved. Any boot change, module load/unload
or network reconfiguration needs explicit approval. Preserve Ethernet.
Read-only preflight creates no namespaces or result directory:

```sh
python3 tools/lab-smoke.py fddi0 fddi1 --fragmentation
```

After approval for the concrete test, from the repository directory:

```sh
mkdir -p build-results
set -o pipefail
sudo python3 tools/lab-smoke.py fddi0 fddi1 --execute --isolated-lab --fragmentation \
    2>&1 | tee build-results/fragmentation-test.log
```

No iperf3 dependency is needed for this mode. The fixed five-message profile
is independent of --seconds and the baseline ping --count. The private
fragment_worker.py is launched only by the harness; do not run it directly
against management or production interfaces.

The parent owns both worker processes and terminates/reaps them before
namespace deletion on success, failure, timeout, SIGINT and SIGTERM handled by
Python. Namespace cleanup and DOWN/unaddressed final checks use the existing
harness. SIGKILL, repeated interruption, hung kernel tasks and host crashes
still require manual recovery. No firewall, route outside the namespaces,
MTU, module, boot or global socket/sysctl tuning is performed.


## Initial physical run: 2026-10-23

The user executed the approved profile; result directory is
build-results/fragmentation-c2ff27e52b1a (ignored). All 50 messages passed byte
comparison and independently recomputed nonce/sequence-dependent SHA-256
verification. Sender and receiver reports agree. Each size was sent five times
in each direction. The 4442-byte control did not fragment. Per direction:

| UDP payload bytes | Sender FragOKs | Sender FragCreates | Receiver ReasmOKs | Receiver ReasmReqds |
| --- | --- | --- | --- | --- |
| 4442 | 0 | 0 | 0 | 0 |
| 4443 | 5 | 10 | 5 | 10 |
| 8192 | 5 | 10 | 5 | 10 |
| 32768 | 5 | 40 | 5 | 40 |
| 65507 | 5 | 75 | 5 | 75 |

FragFails/ReasmFails stayed zero. Thus the largest messages each produced 15
IP fragments, with 40 fragmented messages reassembled from 270 fragments
across both directions. Ten additional messages were unfragmented controls.
All six baseline ping groups passed (30/30 replies through 4470-byte IPv4).

No per-phase FDDI RX/TX error/drop increments or new PCIe AER events were
recorded. The whole invocation had one fddi0 TX drop before the first UDP
snapshot, during baseline checks; its cause is unconfirmed. No new drops
occurred during UDP. This is not an entirely drop-free invocation and does
not resolve the prior PCIe errors seen at higher offered rates.

Both interfaces returned DOWN/unaddressed and unmanaged, no named namespaces
or Python test workers remain, and Ethernet management/default route stayed
intact. Read-only fragmentation preflight passes again. Conditions are the
same Rocky 10.2 / 6.12.0-211.16.1.el10_2.0.1.x86_64, enrolled/signature-accepted
module 0.1.1, Secure Boot enabled, temporary sm_off and identity IOMMU domains.
This is a bounded low-rate synthetic UDP test; ALHP, actual application
messages, sustained fragmented throughput, fragment-loss handling and final
offline RHEL qualification remain untested.
