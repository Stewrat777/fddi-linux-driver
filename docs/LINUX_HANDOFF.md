# Continue development on the Linux lab

## Intended environment

The user is preparing **two dedicated Linux hosts**, each with one PCI slot
and one DEC/Compaq DEFPA FDDI card. The hosts also have an Ethernet connection.
Use Ethernet for management/SSH and fiber between the DEFPA cards for test
traffic. GBR equipment is explicitly excluded.

Start with RHEL 9 on both hosts, preferably the same exact kernel release.
RHEL 10 is the next compatibility target. Install Codex on host A; host B does
not need its own Codex installation if the user provides SSH access or runs
the peer commands manually. Do not assume that SSH access or root privileges
have already been configured.

Codex CLI supports working with local files and tools on Linux. Follow the
[official CLI setup](https://developers.openai.com/codex/cli), authenticate to
GitHub for this private repository, clone it and run `codex` from its root:

```sh
git clone https://github.com/Stewrat777/fddi-linux-driver.git
cd fddi-linux-driver
codex
```

Use the handoff prompt below to supply project context in the new session;
do not assume it already has the conversation from the Windows workstation.

## Current implementation and results

- Upstream Linux v6.12 DEFPA driver and FDDI helpers are vendored unchanged
  with hashes and GPL license notices.
- A wrapper builds them as `defpa_external`, with private FDDI helper symbols.
- An outgoing ARP correction handles a `CONFIG_FDDI=n` behavior found in the
  upstream 5.14 and 6.12 network stack. Read `docs/SOURCE_AUDIT.md` before
  changing this code. Exact RHEL source comparison remains pending.
- Ten mocked test-harness tests and portable C ARP tests passed on Windows.
- The kernel module has **not** compiled or loaded yet. Docker Desktop failed
  to start on Windows, so no container-build results exist.
- The optional DKMS and container recipes are unvalidated.
- The existing namespace smoke harness handles two cards in one host, which
  is no longer the user's planned setup. Retain it as an alternative and add
  a two-host procedure/mode when host identities are known.

## First work on Linux

1. Read `AGENTS.md` and the documents it names.
2. Run `bash tools/collect-host.sh` on both machines and save separate local
   reports. Also inspect routes and interfaces to identify Ethernet management
   and a nonoverlapping subnet for the physical FDDI link. Do not change them
   during inventory. Confirm the cards enumerate as PCI `1011:000f`.
3. Install matching development dependencies and run `make test`, then
   `make W=1` against host A's exact `kernel-devel` tree. Resolve compiler/API
   and module-symbol errors. Repeat for host B's kernel if it differs.
4. Compare the relevant ARP behavior against the actual RHEL source and review
   DMA/teardown paths before first insertion. Determine module-signing needs
   from Secure Boot status.
5. Load and test on the dedicated hosts once the build and review gates pass.
   Maintain Ethernet management and console recovery access.
6. Implement or document one FDDI endpoint per host with complementary IP
   addresses, no test default route, and no bridge or forwarding into any
   other network. Namespaces per host are optional; if used, keep Ethernet
   management outside them. Use modern `ip neigh` rather than legacy ARP ioctls.
7. Verify route selection, interface-bound ping, ARP, captures/counters,
   bidirectional traffic and disconnect recovery. A fiber disconnect must
   interrupt the FDDI test while Ethernet management still works. Do not
   disable the system firewall globally to get throughput tests working.
8. Document exact build and test results; later repeat on RHEL 10.

## Handoff prompt

> Continue the external DEFPA FDDI driver project in this repository. Read
> AGENTS.md, README.md, VALIDATION.md, docs/SOURCE_AUDIT.md and
> docs/LINUX_HANDOFF.md. We now have two Linux lab hosts with one DEFPA card
> each, connected by fiber and separately by Ethernet for management. All GBR
> equipment is off-limits. Start with read-only host inventory and compile
> against the exact RHEL kernel headers. Fix the port, update the test tooling
> for two hosts, and preserve management networking. The module has not yet
> been compiled or hardware-tested; do not treat the existing portable C and
> mocked Python tests as proof that it works. Ask for the peer's management
> hostname/access details when needed; do not assume remote access exists.
