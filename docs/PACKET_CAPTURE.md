# Bounded isolated-lab FDDI packet recording

The existing external driver has an ndo_set_rx_mode implementation that enables
LLC individual/group promiscuous reception for IFF_PROMISC. A driver replacement
is not needed to prepare packet capture. Actual promiscuous reception on the
cards remains unqualified until a controlled physical test.

This tooling is restricted to the isolated lab. GBR equipment and production
rings remain off-limits under the project scope. No capture on any other ring
has been authorized or performed.

## What listening means

libpcap/tcpdump captures link-layer packets delivered by the driver before
normal IP/UDP processing, including packets the IP layer may subsequently
reject. No BPF filter is applied: non-IP traffic, protocol 61, unusual source
addresses and non-initial fragments are retained if the driver delivers them.

The adapter is an active FDDI station when UP, not an optical tap. It may
transmit token/station-management traffic and participate in ring formation.
The tool sends no application probes, assigns no IP addresses, joins no
application multicast groups and disables IPv6 in its private namespace.
These precautions do not guarantee zero transmission or no effect on a ring.

"Everything" means the successfully captured host-visible data frames, not
every physical symbol. The PHY/MAC handles preambles, symbols, tokens and
management activity. The driver normally omits the FCS/trailer, rejects bad
frames, and its documented promiscuous filter is for LLC traffic; do not
promise all SMT/control frames or malformed frames. The FDDI helper also
assumes SNAP except for one LLC case, so arbitrary non-SNAP traffic needs
separate qualification. Capture/buffer overruns can lose records. Inspect
capture.log for libpcap received/dropped counts and compare interface/AER
before.json and after.json; pcap_count is only the saved-record count.

## Outputs and bounds

The tool saves ignored build-results/capture-*/:

- frames.pcap: native FDDI link type 10, full frames up to a 4608-byte snapshot.
- frames.txt: numeric verbose timestamped tcpdump decode with MAC headers,
  source/destination IPs, IP protocol and UDP ports where present.
- capture.log: recording diagnostics and capture/drop statistics.
- before.json, after.json: FDDI interface and upstream PCIe AER snapshots.
- capture-command.json, tcpdump-version.txt, summary.json and decode.log.

Unknown payloads remain available in the pcap for later Wireshark analysis.
The text decoder does not invent LCNs or proprietary message fields. It does
not reassemble an application's sessions or produce a unique-station database.
The offline synthetic Linux FDDI fixture decodes MAC addresses canonically;
compare a real local source MAC against inventory during physical validation.

The default recording duration is 30 seconds, bounded to 5–60 seconds. It
stops earlier at 10000 frames. A 4608-byte snapshot and 10000-record bound
limit pcap storage to approximately 46.3 MB. No automatic rotation or unlimited
background capture is provided. The result directory is mode 0700. File
permissions remain local; raw packet bodies may contain application data.

## Prepared procedure, not yet run on hardware

Read-only preflight (no sudo needed):

```sh
python3 tools/lab-capture.py fddi0 --seconds 30
```

It reuses the smoke harness's checks: native ARPHRD_FDDI, PCI 1011:000f,
defpa_external binding, no assigned addresses/routes/master, and DOWN.
It also requires tcpdump, already present on the inspected Rocky lab host.
It refuses management interfaces. Use one explicit FDDI interface per recording;
there is no -i any mode. A DOWN lab card only sees traffic after approved UP.

Only after explicit approval for this namespace/interface configuration:

```sh
sudo python3 tools/lab-capture.py fddi0 --seconds 30 --execute --isolated-lab
```

Execution moves only that card into a new private namespace, disables IPv6
before bringing it UP, and assigns no IPv4 address. tcpdump uses its ordinary
promiscuous mode. The tool waits at most the requested duration, flushes/stops
and reaps its owned capture process, then removes only its own namespace and
checks the card returned DOWN/unaddressed. Ethernet remains in the initial
namespace. Ctrl-C/SIGTERM trigger Python cleanup; SIGKILL, repeated interrupts,
host crashes, hung kernel tasks or failed cleanup can need manual recovery.

Do not run simultaneously with smoke/traffic tests or another configuration
manager on the same card. Stopping because the time expires is normal. An
empty capture is explicitly labelled empty, not proof the ring carries no
traffic. Retain failure evidence if tcpdump/filter activation fails.

A separate traffic source is needed for useful capture validation. Starting
it, changing another interface, loading/unloading a module or changing the
boot configuration needs the applicable approval. No live capture is part of
make test. The existing scalable-IOMMU and PCIe hardware issues remain open.

## Preparing an offline host

Transfer the complete source checkout/archive, not just lab-capture.py: it
imports lab-smoke.py and tcp_probe.py from the same tools directory. Capture
uses Python's standard library and system commands; no pip dependencies or
Internet access are needed at runtime. The host needs python3, iproute (ip and
network namespaces), procps-ng (sysctl), tcpdump and its matching libpcap/runtime
dependencies, plus root privileges for namespace and interface operations.
The inspected lab versions are tcpdump-4.99.4-10.el10.x86_64 and
libpcap-1.10.4-7.el10.x86_64, not a requirement or qualification for other hosts.

Stage any missing RPMs and all dependencies from the target distribution's
normal repositories before disconnecting. Driver compilation separately needs
the build dependencies and exact target kernel-devel documented in README.md;
the Rocky-built module must not be assumed to load on a different RHEL kernel.
On a connected staging host, the existing source-only archive command is
`python3 tools/package.py`. It preserves vendored sources and excludes build
results/binaries. Do not add private signing keys or raw captures to it.

Secure Boot trust, signing and module loading must be prepared and validated
for the target host. No installer, automatic module loading or kernel/boot
change is provided by this capture tool. The current prototype requires native
DEFPA hardware bound to defpa_external and does not accept arbitrary network
interfaces. Live capture remains untested; the existing lab/production scope
restriction is not relaxed by offline operation. Resolve the exact target
hardware/kernel, network scope and operating authorization before deployment.

## Sources

- Linux packet socket interface and ordering relative to IP protocol handling:
  https://man7.org/linux/man-pages/man7/packet.7.html
- libpcap Linux maps ARPHRD_FDDI to DLT_FDDI:
  https://github.com/the-tcpdump-group/libpcap/blob/master/pcap-linux.c
- Vendored defxx.c dfx_ctl_set_multicast_list, dfx_rcv_queue_process, and
  vendor/fddi.c fddi_type_trans are the local implementation evidence.
