# Initial source audit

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
The hardware source itself remains byte-identical to v6.12.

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
while retaining the other callbacks from the six-entry upstream table. Before passing
an outgoing ARP skb to the hardware code, when host `CONFIG_FDDI` is disabled,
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
and rejection of nonmatching headers. skb integration still needs a Linux
build and runtime test.

## Other observations and open work

- The driver uses the DMA API and retains upstream's 64-bit-host fixes. That
  does not substitute for testing PCI bridges/IOMMU behavior on the lab host.
- This first module targets x86-64 PCI. It rejects configurations enabling
  EISA or TURBOchannel instead of implicitly claiming those buses work.
- The driver defaults to normal FDDI operation (`full_duplex_enb` false).
  No new full-duplex controls, firmware updater or performance claims are added.
- Existing link-state reporting uses the driver's internal `link_available`;
  do not infer physical connectivity solely from `ip link` carrier display.
- Preserving upstream code means preserving its remaining limitations. For
  example, review transmit DMA-map failure/queue recovery and teardown before
  broader qualification. Do not claim this prototype fixes those behaviors.
- The explicit netdev operation table in the wrapper must be compared with
  upstream if the pinned source is upgraded.
- Exact RHEL 9 and 10 compilation, module signing, symbol availability,
  namespace lifecycle and actual traffic are pending.
