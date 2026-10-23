# Source audit

## Inputs

Hardware implementation and FDDI helper code: Linux v6.12, exact files and
hashes in `vendor/manifest.json`. The local reference snapshots of upstream
Linux v5.14/v6.12 `net/ipv4/arp.c`, `net/ipv6/ndisc.c`, and
`net/ipv6/addrconf.c` are recorded in `reference/manifest.json`.

These are upstream baselines corresponding to the base versions used by
RHEL 9/10, **not the actual released RHEL kernel sources**. API and protocol
behavior must be rechecked against the chosen RHEL build.

## FDDI helpers

The hardware driver calls `alloc_fddidev()` and `fddi_type_trans()`, provided
by `net/802/fddi.c`. The latter sets protocol and packet type and removes the
FDDI header on receive. The former allocates a native `ARPHRD_FDDI` netdevice
with FDDI header operations and headroom for the driver's three-byte transmit
request header. Bundling this file into the external module supplies these
otherwise missing symbols without replacing the kernel.

Our wrapper prefixes both helper names and suppresses their exports. A local
FDDI header is available when omitted from a distribution development package.
The vendored hardware source remains byte-identical to v6.12. The build uses
a verified generated copy with the documented safety patch applied.

## CONFIG_FDDI changes behavior outside the helper file

In **both** inspected upstream versions:

- `arp_create()` has a `#if IS_ENABLED(CONFIG_FDDI)` case that maps the device
  hardware type 774 (`ARPHRD_FDDI`) to wire hardware type 1 (`ARPHRD_ETHER`),
  as required by RFC 1390. Without the case, the default sends 774.
- `arp_process()` accepts wire hardware types 1 and 6 for an FDDI device and
  rejects 774. This receive switch is not guarded by `CONFIG_FDDI`.
- Therefore, copying only the common FDDI helpers is insufficient for ARP.
- The FDDI exception in the legacy ARP ioctl `arp_req_set()` is also guarded.
  This prototype does not repair that ioctl. Use `ip neigh`/rtnetlink for
  static entries; legacy `arp -s` behavior is outside initial qualification.
- IPv4 multicast mapping, IPv6 multicast mapping, and the inspected IPv6
  interface-address setup still recognize `ARPHRD_FDDI` without that guard.
  This is evidence for feasibility, not a complete audit of IPv6 or the stack.

## Targeted transmit correction

`src/driver.c` substitutes the transmit callback at network-device registration
while retaining the other callbacks from the six-entry upstream table. Its
replacement TX implementation checks ring space before changing an skb. When
host `CONFIG_FDDI` is disabled,
it checks the full FDDI SNAP plus IPv4 ARP header and corrects **only** hardware
type 774 to 1. Requests and replies are covered. It does not rewrite native
Ethernet traffic or convert the interface to Ethernet.

The predicate checks async LLC, SNAP DSAP/SSAP/control/OUI, ARP EtherType,
IPv4 protocol, hardware/protocol address sizes and ARP opcode. Short frames
and nonmatching frames are not rewritten. `skb_header_pointer()` handles a
nonlinear read; `skb_ensure_writable()` handles cloned/nonlinear writes. On
write-preparation failure, the skb is dropped and the upstream discard counter
is incremented. The byte-level operation avoids unaligned struct access.

A header-creation callback alone cannot fix this: `arp_create()` calls
`dev_hard_header()` **before** filling the ARP payload, which would overwrite
an earlier correction. A capture above the TX callback may therefore still
show 774 on the sending host; verify the received capture/wire packet too.

The real C byte normalizer is exercised in `tests/arp_compat_test.c`, including
all truncated lengths, exact preservation of addresses/padding, idempotence,
and rejection of nonmatching headers. skb integration has compiled on the
Rocky kernel below; runtime testing remains pending.

## Other observations and open work

- The driver uses the DMA API and retains upstream's 64-bit-host fixes. That
  does not substitute for testing PCI bridges/IOMMU behavior on the lab host.
- This first module targets x86-64 PCI. It rejects configurations enabling
  EISA or TURBOchannel instead of implicitly claiming those buses work.
- The driver defaults to normal FDDI operation (`full_duplex_enb` false).
  No new full-duplex controls, firmware updater or performance claims are added.
- Existing link-state reporting uses the driver's internal `link_available`;
  do not infer physical connectivity solely from `ip link` carrier display.
- Remaining upstream limitations and all local changes require physical
  qualification, particularly interrupt recovery, reopen and reset timeouts.
- The explicit netdev operation table in the wrapper must be compared with
  upstream if the pinned source is upgraded.
- Exact RHEL 9 and 10 compilation, module signing, symbol availability,
  namespace lifecycle and actual traffic are pending.

## Rocky compile check (2026-09-29)

The v6.12 wrapper and verified vendor files compiled and linked with `W=1`
against Rocky kernel-devel `6.12.0-211.16.1.el10_2.0.1.x86_64`, with
`CONFIG_FDDI=n`. MODPOST passed; the resulting module defines the private
`defpa_alloc_fddidev` and `defpa_fddi_type_trans` helpers without exporting
them or referencing the missing kernel helpers. Portable ARP and mocked
namespace tests passed. See VALIDATION.md for commands, package versions and
the exact Git checkout revision.

This confirms compilation of skb integration and symbol resolution for this
Rocky development tree. Runtime behavior,
DMA/teardown on hardware, real namespace lifecycle and exact offline RHEL compatibility
remain open. No module was loaded or network configuration changed.

## Exact Rocky source and safety review (2026-09-29)

The source RPM matching the running Rocky kernel was downloaded from the
normal Rocky source repository and its RPM signature checked successfully.
`reference/rocky-6.12.0-211.16.1-manifest.json` records the URL, exact SHA-256,
selected source hashes and preparation. No distribution kernel was replaced.
Its `drivers/net/fddi/defxx.c` matches our v6.12 vendor file byte for byte.

In the exact Rocky `net/ipv4/arp.c`, `dev_hard_header` precedes ARP payload
construction (line 578), the default ARP hardware type comes from the device
(line 593), and the FDDI type-1 override remains CONFIG_FDDI-guarded (611–618).
The receive FDDI branch is unguarded (733, 744–747) and accepts types 1/6.
Thus this Rocky kernel needs the TX correction. The legacy ARP ioctl guard
also remains (1115); that ioctl is still outside qualification. FDDI cases in
IPv6 ndisc and addrconf remain unguarded. This is a targeted audit, not IPv6
runtime qualification. Final offline RHEL source remains unchecked.

The v6.12 TX path can return BUSY after failed DMA mapping with its queue
stopped, and its full-ring branch can leave a DMA mapping behind. Our actual
replacement `src/tx.h` checks capacity first, prepares a linear writable skb
with PRH headroom, drops preparation/mapping failures while waking the queue,
rejects unexpectedly wide DMA addresses, publishes descriptors after a DMA
write barrier, and stops proactively when its last free slot is consumed.
Full-ring BUSY leaves the packet and descriptors untouched. Regression tests
execute this actual function with mocked primitives, including wraparound.

`patches/defxx-safety.patch` addresses additional reviewed issues:

- Explicitly negotiate 32-bit PCI DMA, consistent with PDQ descriptor fields.
- Initialize the spinlock and mask both interrupt layers before registering
  the shared IRQ; restore bus operation before adapter initialization.
- Synchronize TX and free/synchronize the IRQ before flushing buffers; mask
  interrupts again after the handler finishes and clear PCI bus mastering
  before buffer release, including reset-timeout and error/remove paths.
- Check initial reset failure and disable bus DMA before flushing posted RX
  buffers on START-command failure.
- Count RX multicast frames before handing packet ownership to netif_rx,
  avoiding access to an in-place buffer after the network stack may free it.
- Return reused streaming RX mappings to device ownership after CPU access.

The patch is applied to a verified generated copy; vendor hashes and original
copyright/GPL notices are preserved. An executable mock test extracts the
actual patched close function and checks ordering with an in-flight handler
that reenables interrupts, both successful reset and reset timeout. RX, probe,
open and IRQ behavior have been source-reviewed and compiled, but do not have
hardware or executable kernel tests. Mocks cannot prove DMA has drained through
the PCI bridge, or that real interrupt/link recovery works. These remain gates
before claiming safe runtime behavior.
