# External DEFPA driver for the isolated RHEL lab

Experimental source prototype for DEC/Compaq PCI FDDI cards, targeting
PCI ID **1011:000f** on **x86-64 RHEL 9 and 10**. Module name:
`defpa_external`. The upstream PCI driver name remains `defxx`.

**Status: experimental. Exact Rocky builds, signed-module loading, two-card
PCI probe and bidirectional IPv4 fiber tests through the full 4470-byte MTU
have succeeded. Initial 30-second TCP tests received about 97 Mbps in each
direction with zero retransmissions, but the second adapter's PCIe receiver
error counter increased by 15; hardware link investigation remains open.
Initial UDP checks at 10/50/90 Mbps in both directions had zero reported loss;
6 more correctable PCIe events occurred in the 90 Mbps phases.
A bounded UDP fragmentation/integrity check passed all 50 messages through
65507 payload bytes in both directions, with no new PCIe errors in that run.
The successful tests required a temporary `intel_iommu=sm_off` boot and correct
A-to-B/B-to-A duplex cabling. The default scalable-mode DMA failure remains
unresolved; see [the diagnostic record](docs/IOMMU_DIAGNOSTIC.md). There is no
supported RHEL qualification. GBR equipment is outside the test scope.**
See [VALIDATION.md](VALIDATION.md) for completed checks and open gates.

**Current lab plan: one Rocky Linux 10 PC with two DEFPA cards**, each on its
own PCIe-to-PCI adapter. Put the FDDI interfaces in separate network namespaces
and keep Ethernet available for management. Start with
[the Linux handoff](docs/LINUX_HANDOFF.md). Final deployment will use separate,
offline RHEL machines and needs independent qualification.

## Design

Linux v6.12 `defxx.c` and `defxx.h` provide the hardware implementation.
The small upstream `net/802/fddi.c` implementation is linked into the same
module. Its helper names are prefixed `defpa_`, and their symbol exports are
suppressed, allowing a build against a kernel with `CONFIG_FDDI` disabled
without depending on the missing `alloc_fddidev` or `fddi_type_trans` symbols.
This uses native FDDI framing.

There is also a required ARP adaptation: in the inspected upstream 5.14 and
6.12 sources, disabling `CONFIG_FDDI` removes `arp_create()`'s special case
that writes hardware type 1 for FDDI. The default writes 774, which the
receive path rejects. Our transmit wrapper normalizes only matching IPv4
ARP request/reply frames to type 1, after the kernel finishes constructing
them. The native FDDI interface type and all other packet bytes are preserved.
See [the source audit](docs/SOURCE_AUDIT.md). The exact Rocky source was checked; final RHEL backports still
need comparison and runtime validation.

The vendor files are unmodified and checked against SHA-256 digests before
every build. `vendor/manifest.json` records source URLs and version. The
wrapper layer is in `src/`; it also handles older x86 kernels that lack the
`CONFIG_HAS_IOPORT` configuration symbol. Initial builds intentionally reject
EISA/TURBOchannel-enabled kernels and architectures other than x86-64.

Build preparation applies `patches/defxx-safety.patch` to a generated copy in
`.defpa-build/`, preserving the original vendor files. The patch addresses RX
packet ownership, DMA synchronization, explicit 32-bit DMA limits and shutdown
ordering. `src/tx.h` replaces the transmit callback to handle ring exhaustion,
packet preparation and DMA mapping failure. See the source audit and
[patch notes](patches/README.md). DMA, locking, link recovery and teardown
still need physical testing; compiler and mock results do not establish their
correctness on this host.
No firmware flashing functionality is added.

## First: read-only host inventory

On the dedicated test host, from this directory:

```sh
bash tools/collect-host.sh > host-info.txt 2>&1
```

This does not load a module or change networking. Its output identifies the
kernel version, source configuration, both PCI functions and Secure Boot state.
It is safe to run before the driver is built. Review output before sharing it.

## Build against the exact running kernel

Install the matching `kernel-devel` package, not just `kernel-headers`:

```sh
sudo dnf install gcc make git python3 elfutils-libelf-devel openssl-devel \
    "kernel-devel-$(uname -r)"
make W=1 KCFLAGS=-Werror
modinfo ./defpa_external.ko
```

If that exact development package is unavailable, stop and record the missing
package. Do not replace the distribution kernel or reboot without explicit
user authorization. To perform
a compile-only check against another installed development tree:

```sh
make KDIR=/usr/src/kernels/EXACT-KERNEL-RELEASE W=1
```

Do not guess API compatibility from the upstream version alone: RHEL backports
APIs. Build failures must be resolved against the actual target headers.

The optional container recipe provides **CentOS Stream**, not exact released
RHEL, compile checks without loading any modules:

```sh
docker build --build-arg EL_VERSION=9 -f build/Containerfile -t defpa-build:cs9 .
docker build --build-arg EL_VERSION=10 -f build/Containerfile -t defpa-build:cs10 .
```

Build output and metadata are retained at `/results` inside each image.
The recipe installs the distribution's current development package; record its
exact version for reproducibility. Passing Stream checks does not qualify RHEL.

## Initial module load: isolated host only

The commands in this section and the network execution commands below are
future procedures requiring explicit user approval. Also ask before unloading
modules, rebooting or changing Secure Boot.

Keep console access and an independent management interface available.
Do not connect either card to GBR equipment. No commands here alter GBR.

Check that the stock `defxx` module has not already bound a card. Do not unbind
an in-use card just to load this module. On a prepared lab host with otherwise
unused cards, load the built module directly:

```sh
sudo insmod ./defpa_external.ko
lspci -nnk -d 1011:000f
sudo journalctl -k -b | grep -Ei 'defxx|defpa|fddi'
ip -br link
```

The prototype can bind **every unbound matching DEFPA card** in the machine.
Use a dedicated machine containing only test cards. It has no install or
automatic-load target. With Secure Boot/module signature enforcement, sign the
module with an enrolled key before attempting the load; no script disables
enforcement or enrolls keys for you. See [signing readiness](docs/SECURE_BOOT.md).

`dkms.conf` is an initial packaging recipe, also unvalidated. Automatic rebuilds
are disabled. Validate direct builds and hardware behavior before installing it
through DKMS. A released RPM/kABI compatibility promise is not provided yet.

## Current one-host/two-card test setup

The lab PC is a Dell Pro Max Tower T2 FCT2250 running Rocky Linux 10.
Each FDDI card uses its own adapter sold as LTD18, PCB PCE1PCI-A03, advertised
as an ASMedia ASM1083 bridge. PCI enumeration identifies the ASM1083/1085
family (1b21:1080); the precise variant, adapter power capacity and
voltage-jumper requirements remain unverified. Do not assume the FDDI
cards can operate without external adapter power.

The cards are marked 9002454-00 with four fiber sockets total. Dual attachment
(possibly 3X-DEFPA-DC) is suspected; the exact model is unconfirmed. Confirm
card identity, electrical requirements and port labels before cabling/power-on.

Use separate network namespaces so IP traffic must cross the fiber instead
of being locally delivered within one host. Follow the card's A/B and TX/RX
labels and the DEC connection diagram. Confirm the exact model first. Two
duplex SC multimode cables allow testing both connections on DAS cards.

The inventory and test tools require `iproute`, `iputils`, `pciutils` and
`procps-ng` (install any missing packages with DNF).

Start with unused, DOWN, unaddressed interfaces. The harness refuses active
interfaces, non-DEFPA devices, other drivers, bridge/bond members and devices
with routes. It does not flush or take over existing network configuration.
Prevent NetworkManager from automatically configuring **only the two lab
interfaces** during the test; leave management networking untouched.

```sh
# Replace these names with the actual two FDDI interfaces.
python3 tools/lab-smoke.py fddi0 fddi1

# Only after the read-only preflight passes and the cables are lab-only:
sudo python3 tools/lab-smoke.py fddi0 fddi1 --execute --isolated-lab
```

For a separately approved full-MTU check, append `--full-mtu`. Read-only
preflight verifies both existing MTUs are 4470; it never changes MTU to pass.
Execution adds a 4442-byte ICMP payload (4470-byte IPv4 packet) in each
direction using `ping -M do`, alongside the baseline sizes. Capture complete
output for loss/RTT evidence, for example in ignored `build-results/`:

```sh
# Requires the same explicit isolated-lab network-test approval.
sudo python3 tools/lab-smoke.py fddi0 fddi1 --execute --isolated-lab --full-mtu \
    2>&1 | tee build-results/full-mtu-test.log
```

The harness uses temporary namespaces, addresses `192.0.2.1/30` and
`192.0.2.2/30`, and bounded bidirectional IPv4 pings. It creates no bridges,
default routes or forwarding. It cleans up namespaces on normal completion
and Python-handled failures, including SIGINT/SIGTERM. Physical interfaces return to the initial
namespace when their namespace is removed. A final check verifies that they
are DOWN and unaddressed. SIGKILL, host crashes, lingering third-party
processes or failed cleanup can require manual recovery. Do not run multiple
tests or other network managers against these cards simultaneously.

The script prints its temporary namespace names in failure messages/commands;
inspect `ip netns list` for `defpa-...` entries if recovery is necessary. Do
not indiscriminately delete namespaces belonging to other work.

## Bounded TCP testing

After successful smoke/full-MTU checks and explicit user approval, install
`iperf3` from normal repositories. Use the same DOWN/unaddressed lab cards:

```sh
sudo dnf install iperf3
python3 tools/lab-smoke.py fddi0 fddi1 --tcp --seconds 30
# After approved read-only preflight:
set -o pipefail
sudo python3 tools/lab-smoke.py fddi0 fddi1 --execute --isolated-lab --tcp --seconds 30 \
    2>&1 | tee build-results/tcp-test.log
```

TCP mode first runs the baseline IPv4 pings, then one iperf3 stream for 30
seconds in each direction sequentially. Duration is bounded to 5–60 seconds
per direction. Client and one-shot server bind the test IPs and FDDI devices
inside separate namespaces. No listener is placed on Ethernet; no firewall,
default route, MTU, offload, buffer or driver settings are changed.

A server-readiness deadline, client timeout, and owned-server termination/reap
precede namespace cleanup on success or failure. SIGINT/SIGTERM use the same
cleanup path. SIGKILL, repeated interruption, hung kernel tasks or a crash
still need manual recovery. Only this invocation's child server is stopped.

The printed unique `build-results/tcp-…` directory contains actual commands,
iperf version, client/server JSON, sender/receiver rates and TCP retransmits,
and FDDI/AER snapshots and deltas. These files are ignored and excluded from
source archives. Counter measurements bracket the TCP phase after warm-up
pings; compare the saved host baseline separately for the entire invocation.
Inspect counters even when transfers complete: completion does not establish
zero errors, corruption testing or long-term reliability. No UDP or simultaneous
bidirectional test is enabled by this mode. The one-host CPU/bridge path and
current IOMMU workaround constrain interpretation of measured throughput.

## Bounded UDP rate testing

After successful smoke/TCP checks and explicit user approval, use:

```sh
python3 tools/lab-smoke.py fddi0 fddi1 --udp --seconds 15
# After approved preflight, using the same isolated lab cards/cables:
set -o pipefail
sudo python3 tools/lab-smoke.py fddi0 fddi1 --execute --isolated-lab --udp --seconds 15 \
    2>&1 | tee build-results/udp-test.log
```

UDP and TCP modes are mutually exclusive. UDP sends at 10, 50 and 90 Mbps
sequentially, forward and reverse for each rate, with one stream and fixed
1472-byte UDP payloads (1500-byte IPv4 packets). Duration is bounded to 5–60
seconds per direction/rate; the recommended initial run is 15. The IPv4 DF
option prohibits fragmentation. This is not yet a full-FDDI-MTU UDP test or
a simultaneous bidirectional saturation test. Offered rates are application
payload rates, not wire bitrates; protocol overhead consumes capacity too.

The same lab-only address/device binding, one-shot server ownership, timeouts
and namespace cleanup apply. No global network/socket/driver tuning or firewall
changes. Unique ignored build-results/udp-* directories retain receiver-side
loss, packet count and jitter, achieved sender/receiver rates, commands,
client/server JSON and aggregate counter deltas. Each rate/direction also has
before/after FDDI and upstream PCIe AER snapshots. Nonzero UDP loss remains a
reported measurement even if iperf exits successfully; completion does not
mean zero loss. Interpret receiver-reported metrics, not sender estimates.
The prior PCIe correctable errors remain a separate hardware-path issue.

## UDP fragmentation and payload integrity

The `--fragmentation` mode uses UDP port 18001 and five messages per
size/direction at 4442, 4443, 8192, 32768 and 65507 payload bytes. It explicitly
permits automatic IPv4 fragmentation and verifies complete received bytes,
acknowledgement hashes, and kernel fragment/reassembly counters. It uses the
same isolated namespace safeguards and requires both existing MTUs to be
4470. The initial hardware run passed all 50 messages, including kernel
fragment/reassembly evidence; one TX drop preceded the UDP phases during
baseline checks, and no new PCIe errors were recorded. See
[the profile, evidence and approved-run procedure](docs/FRAGMENTATION_TEST.md).
Read-only preflight: `python3 tools/lab-smoke.py fddi0 fddi1 --fragmentation`.

## Packet recording without application probes

`tools/lab-capture.py` prepares a bounded promiscuous recording on one unused
lab FDDI card, saving PCAP and readable MAC/IP/protocol/port decoding. Default
is read-only preflight. Execution uses a private namespace with no assigned IP
addresses and sends no application probes, but the UP adapter still actively
participates in FDDI; it is not a guaranteed zero-transmit tap. The existing
driver supports promiscuous LLC reception; no driver change is made. See
[scope, limits and approved procedure](docs/PACKET_CAPTURE.md). Live capture
is not yet validated; GBR/production rings remain off-limits.

## Qualification after smoke testing

1. Confirm both devices bind on the lab PC and kernel logs
   have no warnings or DMA faults.
2. Verify ARP resolution and captures/counters on both physical interfaces.
3. Verify small and maximum-MTU IPv4 packets; separately qualify IPv6.
4. Run sustained TCP and UDP traffic both directions; inspect corruption,
   drops, CPU use, interrupts and error counters.
5. Disconnect/reconnect each lab fiber link and verify recovery.
6. Bring interfaces down, clean up the test namespaces, unload/reload the
   module and repeat. Reboot the lab machine and repeat.
7. Repeat on each final offline RHEL machine with its exact released kernel
   and hardware, and after kernel updates. Rocky success is not RHEL qualification.

Two cards running the same driver in one kernel do not establish independent
host behavior or interoperability with other equipment. GBR equipment remains
off-limits throughout this project.

## Local tooling tests

```sh
python3 tools/verify_vendor.py
make test
```

These test source integrity, patch application, test-harness safeguards, the
portable C ARP normalizer, and actual TX/close functions with mocked kernel and
hardware primitives. They access no hardware. They do not compile the kernel module
or run module-load or network tests.

## License and provenance

Preserve the upstream copyright notices. The driver and headers retain their
original GPL terms; upstream FDDI helpers use GPL-2.0-or-later. New integration
and tooling files are GPL-2.0-only unless marked otherwise. See
`vendor/COPYING` (upstream license text with SPDX metadata) and
`vendor/manifest.json`. The earlier AEI/Tulip files in the parent workspace
are a different hardware project and are not used here.
