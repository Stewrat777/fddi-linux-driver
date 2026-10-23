# Continue development on the Linux lab

## Current environment

The current plan supersedes older two-host lab notes: **one Dell Pro Max Tower
T2 FCT2250 running Rocky Linux 10, with two DEC/Compaq DEFPA PCI cards**, each
using its own PCIe-to-PCI adapter. Put the two FDDI interfaces in separate
network namespaces so test packets cross physical fiber. Keep Ethernet in
the initial namespace for management. All GBR equipment and production
networks are off-limits.

Cards have marking 9002454-00 and four fiber sockets total. DAS, possibly
3X-DEFPA-DC, is suspected; exact model is unconfirmed. Adapters are sold as
LTD18, PCB PCE1PCI-A03, advertised as ASMedia ASM1083. Verify actual bridge
identity, voltage-jumper requirements and power capacity before use. Both
bridges and cards enumerate as of 2026-10-22; the bridge PCI ID identifies the
ASM1083/1085 family, not the precise chip variant. External
power requirements remain unknown; do not assume the cards need none.

Final deployment uses separate offline RHEL machines. Qualify each exact
kernel and hardware independently; Rocky lab success does not establish
their compatibility.

## Implementation and evidence

Linux v6.12 DEFPA source and FDDI helpers are vendored with hashes and original
GPL notices. The wrapper builds `defpa_external` with private helper symbols
and an ARP transmit adjustment for `CONFIG_FDDI=n`. Read SOURCE_AUDIT.md before
changing that path. Exact Rocky ARP source comparison is complete; final
RHEL comparison remains pending. A generated-source safety patch and the TX
replacement are described in SOURCE_AUDIT.md and patches/README.md.

Read VALIDATION.md for the exact record. On 2026-10-22 the user enrolled the
lab signing certificate and loaded module 0.1.1 with Secure Boot enabled.
The default scalable-mode boot failed first-open DMA through the ASMedia
bridge. During an approved temporary intel_iommu=sm_off boot, both interfaces
opened but pings initially failed with top-to-top/bottom-to-bottom cabling.
After changing to A-to-B/B-to-A, the user reported the bidirectional smoke
test passed. Both cards show 22 RX and 22 completed TX packets with zero
RX/TX errors; fddi0 accumulated one additional TX drop beyond the prior 30.
Cleanup is verified: both interfaces DOWN/unaddressed, no named namespaces,
Ethernet connected. See IOMMU_DIAGNOSTIC.md for the identity-domain caveat.
On 2026-10-23 --full-mtu passed all six probe groups: 30/30 replies,
including 4470-byte IPv4 in both directions, with no new FDDI errors/drops.
One correctable PCIe RxErr is recorded on the second adapter's root port;
monitor fresh AER deltas during load testing. Cleanup is again verified.
Bounded TCP tests on 2026-10-23 received 96.97/96.99 Mbps for 30 seconds
each direction, zero retransmissions and no new FDDI errors/drops. However,
the second adapter's upstream root port RxErr counter increased by 15 (1 to
16). Investigate that PCIe path before longer stress tests. Cleanup passed. A second run again received about 97 Mbps with no TCP
retransmits/FDDI errors, but added 2 more correctable RxErr events (16 to 18);
the hardware-path issue persists. See VALIDATION.md for exact JSON evidence. UDP tests at 10/50/90 Mbps for 15 seconds each direction completed with
zero reported loss across 382123 datagrams, jitter about 0.023–0.197 ms and
no added FDDI errors/drops. Six new correctable PCIe events occurred during
the 90 Mbps phases, including one combined BadTLP/RxErr report. Cleanup
passed. See VALIDATION.md for measurements and the unresolved PCIe caveat. IPv6,
sustained traffic qualification,
recovery, repeated teardown and offline RHEL qualification remain open. No permanent workaround is installed.

The initial bounded UDP fragmentation/integrity test passed on 2026-10-23:
50/50 messages through 65507 payload bytes, with verified kernel fragment/
reassembly counters in both directions. No FDDI errors/drops occurred during
UDP and no new PCIe errors occurred across the invocation; fddi0 had one TX
drop before UDP, during baseline checks. Cleanup passed. See
FRAGMENTATION_TEST.md and VALIDATION.md. Inspect the current boot/module state
before another run; sm_off remains a temporary diagnostic boot setting.

The no-probe lab packet recorder is prepared as tools/lab-capture.py. Read
PACKET_CAPTURE.md for its limits: promiscuous LLC/data reception, private
namespace with no assigned IP, bounded PCAP/text output, active FDDI station
behaviour, and no approval to capture GBR/production rings. Offline synthetic
FDDI decoding passed; no physical capture has run.

## Next steps

1. Read AGENTS.md, README.md, VALIDATION.md and docs/SOURCE_AUDIT.md. Inspect
   the real checkout and host state before relying on old notes.
2. Run `bash tools/collect-host.sh` and retain the report locally. Confirm two
   PCI functions with ID `1011:000f`, actual bridge identity, and card power
   requirements. Preserve Ethernet management and console recovery access.
3. Install development tools and exact running-kernel `kernel-devel` from
   normal repositories. Do not replace the distribution kernel. Run
   `make test` and `make W=1 KCFLAGS=-Werror`; inspect `modinfo` and symbols. Record exact
   versions and diagnostics. Preserve vendor hashes using verify_vendor.py.
4. Review the recorded Rocky source audit, remaining hardware DMA/teardown
   gates and signing requirements before
   proposing insertion. Ask before module load/unload, reboot, Secure Boot
   changes or any network reconfiguration. Do not commit/push unless asked.
5. Once explicitly approved and hardware is ready, load on the isolated lab
   only. The module can bind every matching unbound card. Confirm both lab
   devices and check kernel logs before any traffic.
6. Use `tools/lab-smoke.py` for the two interfaces on this PC. Read-only
   preflight is the default. Start with DOWN, unaddressed interfaces managed
   only by this test. Review NetworkManager ownership before executing;
   changing it also requires approval. Never substitute Ethernet for a card.
7. The harness creates two temporary namespaces with 192.0.2.1/30 and
   192.0.2.2/30, bounded bidirectional IPv4 pings and cleanup. It creates no
   default routes, bridges or forwarding. Confirm the test subnet is suitable
   and inspect route selection, ARP, received captures and interface counters.
   Do not disable the firewall globally to make a test pass.
8. Follow README.md qualification gates for MTU, sustained traffic, fiber
   disconnect/reconnect, teardown and later exact offline RHEL builds. Real
   repeated namespace lifecycle, cleanup and management continuity need further qualification.

## Handoff prompt

> Continue this experimental DEFPA driver in the actual local checkout. Read
> the five required project documents. The current lab is one Rocky Linux 10
> PC with two cards on separate PCIe-to-PCI adapters and separate FDDI network
> namespaces. Preserve Ethernet management. All GBR/production equipment is
> off-limits. Confirm power, jumpers, card model and actual bridge identity;
> these remain unverified. Start with exact-kernel builds and non-hardware
> tests. Ask before module operations, reboot, Secure Boot or network changes.
> Do not commit or push unless requested. Final separate offline RHEL machines
> need independent exact-kernel and hardware qualification.
