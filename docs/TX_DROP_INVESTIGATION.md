# First-test TX discard investigation (2026-10-23)

This is a source/log investigation of the single fddi0 TX discard in
build-results/fragmentation-c2ff27e52b1a. No repeat traffic or module changes
were performed. The exact discard reason and packet were not captured.

## Established observations

- The post-load/pre-test baseline had zero TX discards on both cards.
- Before the first UDP phase, fddi0 had one TX discard; fddi1 had zero.
  Neither count changed during any UDP phase or final namespace cleanup.
- All 30 baseline echo requests received replies, including the first request.
  The first fddi0-to-fddi1 echo response took 1016.813 ms; its subsequent small
  responses were 0.338–0.412 ms. The reverse small responses were below 0.4 ms.
- The host default IPv4 neighbour retrans_time_ms reads 1000. The deleted
  namespaces' neighbour timers were not captured, so their exact values are
  not established by this later host read.
- Both interfaces' tx_errors are zero. No new DMA fault, adapter reset/failure,
  PCIe AER event or kernel crash was found in the reviewed run journal.
- The module remains 0.1.1, signed and loaded under the temporary sm_off boot.
  Current interfaces are DOWN and unaddressed; no extra test was initiated.

## Where this counter comes from

The registered callback is src/tx.h defpa_start_xmit, not the original vendor
TX callback. src/driver.c explicitly substitutes the netdevice operations.
The vendor statistics callback maps tx_dropped to bp->xmt_discards and maps
tx_errors only to bp->xmt_length_errors. Consequently zero tx_errors does not
exclude buffer preparation or DMA-mapping failures.

The active counter writers are the replacement TX drop exit and the vendor
transmit flush routine. They do not retain reason-specific counters:

| Possible cause | What the implementation does | Evidence for this event |
| --- | --- | --- |
| Packet outside allowed FDDI length | Adds length error and discard | Disfavoured by zero tx_errors |
| Hardware not in LINK_AVAIL | Discards before preparing/mapping the packet | Strong startup candidate |
| skb linearization/headroom/ARP writable preparation failure | Discards without a length error | Not excluded by current counters |
| DMA mapping failure or unexpectedly wide address | Discards before descriptor publication | Not excluded; a mapping failure need not emit a DMAR fault |
| Outstanding descriptor flushed | Vendor dfx_xmt_flush increments discard per outstanding skb | Startup flush interrupt remains possible; normal final close is too late to explain this event |
| Full transmit ring | Returns NETDEV_TX_BUSY without incrementing discard | Does not directly explain this counter |

The flush routine notes that an outstanding descriptor may have physically
transmitted before being flushed; tx_dropped is not universally a proven
wire-loss count. No descriptor/event trace identifies this event as a flush.

## Leading explanation and limits

The harness brings fddi0 up before fddi1. The adapter-open path permits a
successful return in either LINK_AVAILABLE or LINK_UNAVAILABLE state and
starts the TX queue immediately. There is no netif_carrier_on/off handling in
the inspected driver; Linux interface UP/LOWER_UP alone does not prove the
FDDI ring is ready. A first ARP request can therefore arrive before ring
formation and take the explicit link-unavailable discard path.

A dropped initial ARP request followed by neighbour retry is consistent with
all echo sequence numbers receiving replies, the roughly one-second first
response, and subsequent fast replies. It is the leading hypothesis, not a
packet identification or proof of the driver branch taken. Similar cold-start
latency occurred in earlier runs. No ARP capture, drop-reason log or hardware
state sample at the exact instant exists to settle it retrospectively.

## Next diagnostic, before changing behaviour

Add per-reason diagnostic logging/counters for the active TX drop branches
and outstanding-descriptor flushes, including interface, skb protocol/length,
observed adapter state where relevant, and monotonic timing. The implementation
must avoid allocations or sleeping under the TX lock, unbounded logging and
new lifetime races. Preserve vendor provenance through the generated patch
for any flush instrumentation. Compile and extend mocked TX/flush tests first.
A rebuilt module needs signing and an approved unload/load before execution.

For an approved follow-up, record both interfaces' counters immediately after
each UP and after the first ARP/ping, with a capture on the lab interfaces
only. This would distinguish first-ARP/ring-startup loss, an interrupt flush
and preparation/DMA failure. A readiness/queue/carrier change should follow
the measured cause, not simply hide the counter with a fixed sleep or a reset.
No such instrumentation, reload, capture or repeat network test was performed
in this investigation. Scalable-mode DMA and prior high-rate PCIe errors
remain separate unresolved issues.
