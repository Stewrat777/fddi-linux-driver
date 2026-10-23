# DEFPA driver project context

Read `README.md`, `VALIDATION.md`, `docs/SOURCE_AUDIT.md`, and
`docs/LINUX_HANDOFF.md` before continuing implementation or lab testing.

- The user's GBR equipment is off-limits. All driver testing is on the
  dedicated lab hosts/cards; never discover, connect to, reconfigure or test
  GBR equipment.
- Current lab topology: one Rocky Linux 10 PC with two PCI DEFPA cards, each
  on its own PCIe-to-PCI adapter. Use separate network namespaces so traffic
  crosses the fiber; keep Ethernet in the management namespace.
- Preserve management networking. Identify the lab PCI functions, interfaces
  and routes before configuring FDDI. Do not bridge the test link to other
  networks or change default routes to make a test pass.
- Read the validation record for exact compilation results. A successful build
  does not validate hardware; do not describe mocked tooling tests or portable
  C tests as physical driver validation.
- `tools/lab-smoke.py` implements the current one-host/two-card topology.
  Never pass an Ethernet management interface as either card.
- Card marking 9002454-00 and four fiber sockets suggest DAS, possibly
  3X-DEFPA-DC; exact model remains unconfirmed. LTD18 adapters have PCB marking
  PCE1PCI-A03 and advertise ASM1083. Verify bridge identity, power capacity
  and voltage-jumper requirements before use; external power needs are unknown.
- Ask before module load/unload, reboot, Secure Boot changes or network
  reconfiguration. Do not commit or push without the user requesting it.
- Final deployment is on separate offline RHEL machines. Rocky results do not
  qualify their exact kernels or hardware.
- Preserve vendored source provenance and licensing. Keep compatibility
  changes reviewable, and verify hashes with `tools/verify_vendor.py`.
- RHEL kernel APIs include backports. Build against exact target headers;
  do not rely solely on `LINUX_VERSION_CODE` for feature detection.
- Record exact kernel/compiler versions, checks, failures and results in
  `VALIDATION.md` as work progresses. Keep machine-specific logs and
  credentials out of commits.
