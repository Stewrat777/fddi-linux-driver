# Validation record

Initial preparation: 2026-09-18, Windows development workstation.

| Check | Result |
| --- | --- |
| Five vendored upstream files vs recorded SHA-256 hashes | PASS |
| Python namespace-harness preflight and failure-cleanup tests | PASS: 10 tests |
| Portable C ARP normalizer, MSVC x64, C11, `/W4 /WX` | PASS |
| Upstream 5.14 and 6.12 ARP/IPv6 source audit | Completed; ARP TX adaptation required and implemented |
| Linux kernel-module compilation | NOT RUN |
| Exact released RHEL 9 / RHEL 10 build checks | NOT RUN |
| DKMS installation / Secure Boot signing | NOT RUN |
| Module insertion / physical-card traffic | NOT RUN |
| Namespace harness on a real Linux host | NOT RUN |

Docker Desktop failed to start on this workstation with an OTel stale-socket
error. The startup command was interrupted. No Docker socket files were
removed, and no alternative WSL environment was modified to bypass it.
The build-container recipes are prepared but have not been executed.

The native C test exercises the actual byte-normalization helper, not a Python
reimplementation. It does **not** validate skb APIs, kernel linking, DMA,
interrupts or real packet flow. Python tests mock host/network operations;
no physical interface or namespace was changed by them.

## Next gate

1. Collect the isolated host inventory with `tools/collect-host.sh`.
2. Compile against its exact matching `kernel-devel` with warnings enabled.
3. Inspect `modinfo`, undefined symbols and any build diagnostics; resolve
   API differences before loading. Compare the target RHEL ARP source.
4. Sign if required, then load only on the dedicated lab hosts. The revised
   setup is two Linux hosts, one DEFPA card each, with Ethernet management.
5. Implement/review the two-host test procedure before running it; the existing
   harness expects two cards in one host. Follow docs/LINUX_HANDOFF.md and the
   qualification sequence in README.md. GBR equipment is excluded from every step.

No installable, tested RHEL binary is being delivered at this stage.
