# External DEFPA driver for the isolated RHEL lab

Experimental source prototype for DEC/Compaq PCI FDDI cards, targeting
PCI ID **1011:000f** on **x86-64 RHEL 9 and 10**. Module name:
`defpa_external`. The upstream PCI driver name remains `defxx`.

**Status: not yet compiled or hardware-tested. Do not treat this as a working
or supported RHEL driver. GBR equipment is explicitly outside the test scope.**
See [VALIDATION.md](VALIDATION.md) for completed checks and open gates.

**Current lab plan: two Linux hosts, one DEFPA card per host**, with a separate
Ethernet management connection. Start with [the Linux handoff](docs/LINUX_HANDOFF.md).
The original single-host namespace harness is retained as an alternative only.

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
See [the source audit](docs/SOURCE_AUDIT.md). The exact RHEL backports still
need comparison and runtime validation.

The vendor files are unmodified and checked against SHA-256 digests before
every build. `vendor/manifest.json` records source URLs and version. The
wrapper layer is in `src/`; it also handles older x86 kernels that lack the
`CONFIG_HAS_IOPORT` configuration symbol. Initial builds intentionally reject
EISA/TURBOchannel-enabled kernels and architectures other than x86-64.

The prototype deliberately preserves upstream's hardware behavior. DMA,
locking, link recovery and module teardown still require review and physical
testing. Passing a compiler does not establish their correctness on this host.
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
sudo dnf install gcc make python3 elfutils-libelf-devel openssl-devel \
    "kernel-devel-$(uname -r)"
make W=1
modinfo ./defpa_external.ko
```

If that exact development package is unavailable, install a matching kernel
and development-package pair and boot that kernel before testing. To perform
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
enforcement or enrolls keys for you.

`dkms.conf` is an initial packaging recipe, also unvalidated. Automatic rebuilds
are disabled. Validate direct builds and hardware behavior before installing it
through DKMS. A released RPM/kABI compatibility promise is not provided yet.

## Current two-host test setup

Each host has one PCI slot and one DEFPA card. Connect the cards directly by
fiber; keep Ethernet for management, SSH, source transfer and logs. Use a
dedicated FDDI test subnet that does not overlap either host's other networks.
Bind test traffic to the FDDI interface/address and verify route selection and
receive counters/captures. Disconnecting the lab fiber should stop FDDI test
traffic while Ethernet management remains available.

Start with matching RHEL 9 kernel versions on both hosts to reduce variables.
Build for each host's exact kernel release if they differ. Codex can run on
host A; host B can be operated manually or through explicitly configured SSH.
Do not assume host B access exists. Both hosts and both cards must be isolated
from GBR equipment. See [LINUX_HANDOFF.md](docs/LINUX_HANDOFF.md) for next steps.

`tools/lab-smoke.py` currently requires two interfaces in the **same** host.
Do not run it for this two-host topology. A one-interface-per-host test mode
or a reviewed manual test procedure remains to be implemented on Linux.

## Alternative: two cards in one host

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

The harness uses temporary namespaces, addresses `192.0.2.1/30` and
`192.0.2.2/30`, and bounded bidirectional IPv4 pings. It creates no bridges,
default routes or forwarding. It cleans up namespaces on normal completion
and Python-handled failures. Physical interfaces return to the initial
namespace when their namespace is removed. A final check verifies that they
are DOWN and unaddressed. SIGKILL, host crashes, lingering third-party
processes or failed cleanup can require manual recovery. Do not run multiple
tests or other network managers against these cards simultaneously.

The script prints its temporary namespace names in failure messages/commands;
inspect `ip netns list` for `defpa-...` entries if recovery is necessary. Do
not indiscriminately delete namespaces belonging to other work.

## Qualification after smoke testing

1. Confirm both devices bind (one per host in the current lab) and kernel logs
   have no warnings or DMA faults.
2. Verify ARP resolution and captures/counters on both physical interfaces.
3. Verify small and maximum-MTU IPv4 packets; separately qualify IPv6.
4. Run sustained TCP and UDP traffic both directions; inspect corruption,
   drops, CPU use, interrupts and error counters.
5. Disconnect/reconnect each lab fiber link and verify recovery.
6. Bring interfaces down, clean up the test namespaces, unload/reload the
   module and repeat. Reboot the lab machine and repeat.
7. Repeat on an exact released RHEL 10 kernel and after kernel updates.

Two cards running the same driver in one kernel do not establish independent
host behavior or interoperability with other equipment. GBR equipment remains
off-limits throughout this project.

## Local tooling tests

```sh
python3 tools/verify_vendor.py
make test
```

These test source integrity, test-harness safeguards and the portable C ARP
normalizer without accessing hardware. They do not compile the kernel module
or run module-load or network tests.

## License and provenance

Preserve the upstream copyright notices. The driver and headers retain their
original GPL terms; upstream FDDI helpers use GPL-2.0-or-later. New integration
and tooling files are GPL-2.0-only unless marked otherwise. See
`vendor/COPYING` (upstream license text with SPDX metadata) and
`vendor/manifest.json`. The earlier AEI/Tulip files in the parent workspace
are a different hardware project and are not used here.
