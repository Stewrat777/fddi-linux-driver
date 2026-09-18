# DEFPA driver project context

Read `README.md`, `VALIDATION.md`, `docs/SOURCE_AUDIT.md`, and
`docs/LINUX_HANDOFF.md` before continuing implementation or lab testing.

- The user's GBR equipment is off-limits. All driver testing is on the
  dedicated lab hosts/cards; never discover, connect to, reconfigure or test
  GBR equipment.
- Current topology: two Linux hosts, one PCI DEFPA card in each, direct FDDI
  fiber between them, and a separate Ethernet management connection.
- Preserve management networking. Identify the lab PCI functions, interfaces
  and routes before configuring FDDI. Do not bridge the test link to other
  networks or change default routes to make a test pass.
- No successful kernel-module compilation or hardware test is recorded yet.
  Read the validation record; do not describe mocked tooling tests or portable
  C tests as kernel-driver validation.
- `tools/lab-smoke.py` is for two cards in one host and does not implement the
  current topology. Adapt the test tooling or provide a checked manual
  procedure; do not pass an Ethernet interface as its second card.
- Preserve vendored source provenance and licensing. Keep compatibility
  changes reviewable, and verify hashes with `tools/verify_vendor.py`.
- RHEL kernel APIs include backports. Build against exact target headers;
  do not rely solely on `LINUX_VERSION_CODE` for feature detection.
- Record exact kernel/compiler versions, checks, failures and results in
  `VALIDATION.md` as work progresses. Keep machine-specific logs and
  credentials out of commits.
