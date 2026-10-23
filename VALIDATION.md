# Validation record

## Historical preparation: 2026-09-18

Windows development workstation; the table below records that session only.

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

## Remaining gates after the Rocky compile check

1. Exact Rocky ARP comparison and initial DMA/teardown source review are
   complete (see SOURCE_AUDIT.md). Validate the changes on hardware before
   relying on them; final RHEL source/build checks remain pending.
2. Confirm both lab cards and their bridges enumerate; verify card model,
   adapter power capacity, voltage jumpers and cabling. Current setup: one
   Rocky PC with two cards/adapters, separate FDDI namespaces and Ethernet
   management.
3. Determine signing needs with Secure Boot enabled. Ask before signing-key
   enrollment, module load/unload, reboot or network reconfiguration.
4. Review the existing one-host/two-card harness before approved hardware
   execution. Follow docs/LINUX_HANDOFF.md and README.md qualification gates.
   All GBR equipment and production networks are excluded from every step.
5. Repeat exact-kernel builds and hardware qualification on the final separate
   offline RHEL machines. Rocky results do not qualify them.

No installable, tested RHEL binary is being delivered at this stage.

## Rocky lab session: 2026-09-29 (America/New_York)

Current topology: one Dell Pro Max Tower T2 FCT2250, two DEFPA cards on
separate PCIe-to-PCI adapters, separate FDDI network namespaces, Ethernet
management. Card model, bridge identity, adapter power capacity and voltage
jumpers remain unverified. No DEFPA (1011:000f) or ASMedia vendor devices were
listed by the targeted PCI inventory. Physical installation is not established.

Host reports Rocky Linux 10.2 (Red Quartz), x86-64. Running kernel and exact
kernel-devel: `6.12.0-211.16.1.el10_2.0.1.x86_64`. Secure Boot is enabled.
Kernel config: CONFIG_FDDI=n, CONFIG_EISA=n, CONFIG_HAS_IOPORT=y,
CONFIG_MODVERSIONS=y, CONFIG_MODULE_SIG=y, CONFIG_MODULE_SIG_ALL=y.

Installed packages after the user ran DNF in their terminal:

| Package | Exact version/release and architecture |
| --- | --- |
| kernel-core, kernel-devel | 6.12.0-211.16.1.el10_2.0.1.x86_64 |
| gcc | 14.3.1-4.4.el10.x86_64 |
| make | 4.4.1-9.el10.x86_64 |
| python3 | 3.12.14-1.el10_2.x86_64 |
| elfutils-libelf-devel | 0.194-2.el10.rocky.0.1.x86_64 |
| openssl-devel | 3.5.8-1.el10_2.x86_64 |
| binutils | 2.41-63.el10.x86_64 |
| kernel-headers | 6.12.0-211.60.1.el10_2.x86_64 |
| rocky-release | 10.2-1.1.el10.noarch |
| mokutil | 0.7.2-4.el10.x86_64 |
| git | 2.52.0-1.el10.x86_64 |
| openssl | 3.5.8-1.el10_2.x86_64 |
| kmod | 31-13.el10.x86_64 |

The compiler reports `gcc (GCC) 14.3.1 20251022 (Red Hat 14.3.1-4)`;
the development tree records this same compiler and GNU ld 2.41-63.el10.
The newer kernel-headers package is not the external module's build tree.
No distribution kernel replacement or reboot was performed.

```sh
sudo dnf install gcc make python3 elfutils-libelf-devel openssl-devel \
    kernel-devel-6.12.0-211.16.1.el10_2.0.1.x86_64
make W=1
make test
modinfo ./defpa_external.ko
nm -u ./defpa_external.ko
nm --defined-only ./defpa_external.ko
```

Initial checks used a temporary source snapshot while local Git authentication
was pending. After browser login, the private repository was cloned from
`https://github.com/Stewrat777/fddi-linux-driver.git`, branch `main`, clean
baseline commit `5b0bdb4aeaf5dbe1cd606f6da528eb917fd70530`.
`make W=1` and `make test` then both passed in that real Git checkout.
The complete clone is now at `~/source/repos/fddi-linux-driver`. Credentials
are kept in the system keyring, outside the repository. In this initial compile phase, five documentation
files were updated without modifying integration code, vendor bytes or licenses.
Local build/inventory logs are retained outside the repository.

| Check | Result |
| --- | --- |
| Vendor verification | PASS: all five v6.12 hashes |
| Exact Rocky kernel-devel compile/link, W=1 | PASS: defpa_external.ko produced; no C compatibility fixes required |
| Build diagnostic | BTF skipped because vmlinux is unavailable; module linked successfully |
| Mocked namespace safeguards | PASS: 10 tests; no actual namespace/network mutation |
| Portable ARP C test | PASS with C99, -Wall -Wextra -Werror |
| Module metadata | name defpa_external, version 0.1.0, GPL, PCI alias 1011:000f; vermagic matches running kernel |
| Symbol inspection | No unresolved alloc_fddidev/fddi_type_trans; defpa helpers defined locally, no helper exports; MODPOST passed |
| Secure Boot signature | No signer shown; signing/enrollment remains pending |
| Hardware / module insertion / actual namespace traffic | NOT RUN |
| Exact final offline RHEL kernels/hardware | NOT RUN |

Initial-phase unresolved gates (updated below): target ARP source comparison, DMA/teardown review,
bridge/IOMMU behavior, electrical/jumper/cabling verification, signing with an
enrolled key if required, real namespace cleanup and physical traffic,
MTU/IPv6/sustained load/link recovery, separate-host interoperability, DKMS,
and each final offline RHEL kernel/hardware combination. Ask before module
load/unload, reboot, Secure Boot or network changes. No commits or pushes.
Local host/build logs stay outside commits.

## Non-hardware development follow-up: 2026-09-29

Module integration version is now 0.1.1. Vendor bytes and all five manifest
hashes remain unchanged. Exact Rocky source audit and changes are documented
in docs/SOURCE_AUDIT.md; signing readiness is in docs/SECURE_BOOT.md.
The source RPM SHA-256 and selected source hashes are recorded in
reference/rocky-6.12.0-211.16.1-manifest.json. Its signature verification passed.

```sh
make clean
make W=1 KCFLAGS=-Werror
make test
python3 tools/package.py
```

| Check | Result |
| --- | --- |
| Clean exact Rocky compile/link, W=1, KCFLAGS=-Werror | PASS, including MODPOST; module 0.1.1 produced |
| BTF | Still skipped: development tree lacks vmlinux |
| Python tests | PASS: 18, including 15 mocked namespace tests and 3 patch/close tests |
| Portable C ARP test | PASS, C99 -Wall -Wextra -Werror |
| Actual replacement TX function with mocked primitives | PASS: ring full, DMA mapping failure, wider addresses, preparation failures, descriptor publication and wraparound |
| Actual patched close function with mocked primitives | PASS: IRQ synchronization, handler reenabling, successful reset and reset timeout |
| AddressSanitizer + UndefinedBehaviorSanitizer | PASS: ARP and TX C fixtures; no reported issues |
| Disposable module-copy signing | PASS: SHA-256 sign-file, signer metadata and detached CMS cryptographic/content verification; temporary key/copy removed |
| Source-only transfer archive | PASS: excludes generated files/binaries/keys; clean extracted copy passes all tests and strict exact-kernel build |
| Original module signature / kernel trust | Original unsigned; no project enrollment or runtime trust verification |
| Physical hardware, module load/unload, real networking | NOT RUN |
| DKMS, containers, final offline RHEL | NOT RUN |

Sanitizer runtimes were absent. Optional privileged installation could not
run without a terminal password. Instead, the matching official Rocky
`libasan` and `libubsan` RPMs, version 14.3.1-4.4.el10.x86_64, were downloaded,
verified with rpmkeys, and extracted locally outside the repository. No system
package or extra repository key was installed. Tests were compiled with
`-fsanitize=address,undefined -L "$runtime/usr/lib64"` and executed with
`LD_LIBRARY_PATH="$runtime/usr/lib64"`, where runtime is the local extraction.
This checks userspace mock fixtures, not instrumented kernel execution.

The namespace harness now binds pings to their intended interface, attempts
cleanup of both namespaces even after OS errors, checks all moved cards after
success/failure/interruption, and routes SIGTERM through cleanup. Tests mock
all host/network commands. No real namespace was created or interface moved.
SIGKILL, repeated interruption and cleanup failures still need manual recovery.

Remaining work needs the adapters/cards or explicit administrative approval:
verify card/bridge identity, power/jumpers/cabling, establish approved signing
trust, then staged insertion, IRQ/DMA behavior, reopen/reset/teardown, real
namespace cleanup and fiber traffic. IPv6, MTU, sustained traffic, link
recovery, separate-host interoperability and exact final offline RHEL remain
unqualified. No distribution kernel changes, module operations, networking
changes, commits or pushes occurred.

Local reference identifiers for this follow-up (not portable binary releases):

- Unsigned module SHA-256: `30511774b5d30f4d50eb1a4111ecd67c95bb043c868dbc4d6453c203898ea7f1`.
- libasan RPM SHA-256: `59f475f8adda4923f0871fda451a021aaf0e9ffd33b928b97ff3960d0b23d535`.
- libubsan RPM SHA-256: `ab39abcb5c2de3877ce3b168c825db356fae502d476fb23a92bee7992c506588`.

Sanitizer RPMs came from the Rocky 10.2 AppStream x86_64 repository under
`https://dl.rockylinux.org/pub/rocky/10.2/AppStream/x86_64/os/Packages/l/`.
The source RPM came from the Rocky 10.2 BaseOS source repository recorded in
the manifest. `rpmkeys --checksig` passed for all three downloads. Source was
extracted locally with rpm2cpio/cpio and tar; nothing was installed from SRPM.
`modinfo`, `nm -u`, and `nm --defined-only` were inspected on the final module:
version 0.1.1, matching vermagic, GPL, alias 1011:000f, local FDDI helpers,
no unresolved original FDDI helpers and no exported helper symbols.

## Installed-card pre-load readiness: 2026-10-22

The user reports both adapters and FDDI cards installed and fiber connected
for dual attachment. Enumeration confirms two ASMedia ASM1083/1085 bridges
(1b21:1080 rev 04) and two DEC DEFPA endpoints (1011:000f rev 02,
subsystem 1011:def1): 02:00.0 -> 03:01.0 and 83:00.0 -> 84:01.0.
They are in IOMMU groups 14 and 23 respectively, each shared with its bridge.
BAR address ranges fit the respective bridge windows. Endpoints are unbound,
PCI enable=0, with IRQ 255 shown before device enable. Interrupt routing has
not been exercised and that value is not proof of an IRQ fault or success.

Boot logs show Intel IOMMU translated domains and IRQ remapping enabled.
Both bridges log an attempted ASPM disable followed by “OS doesn't have ASPM
control”; recorded for hardware testing, not bypassed with firmware/kernel
changes. No target-device BAR allocation failure or DMAR fault was found in
the reviewed boot log. Enumeration does not verify power capacity, jumpers,
exact card model, fiber placement, DMA, interrupt delivery or ring formation.

Rocky 10.2 and running kernel remain 6.12.0-211.16.1.el10_2.0.1.x86_64.
`make clean`, `make W=1 KCFLAGS=-Werror`, and `make test` passed again:
module version 0.1.1, matching vermagic, all 18 Python tests plus ARP/TX C
fixtures. BTF is still skipped because vmlinux is unavailable. No driver
source changes were needed in this session. Existing uncommitted work remains.

Secure Boot remains enabled with integrity lockdown. MOK inventory shows
only the Rocky root CA, with no pending enrollment/deletion before preparation.
Unprivileged inspection could not access the kernel trust keyrings; do not
infer their complete contents from that failed query. Common akmods/DKMS/MOK
certificate directories were absent. No suitable project certificate was found.

A local lab signing identity was generated (RSA-3072, SHA-256, CA:FALSE,
digitalSignature and codeSigning, 1095-day certificate). Its private key is
outside the repository and outputs in a mode-0700 local signing-private
directory, with key mode 0600. It is unencrypted and must be protected and
retained for future approved rebuilds; never include it in archives or chat.
A separate module copy was signed. OpenSSL CMS verification passed and its
unsigned payload matches the rebuilt original exactly. `modinfo` reports
signer “DEFPA isolated lab module signing 2026-10-22” and sha256.
The original checkout module remains unsigned. This is preparation only:
no MOK import/enrollment, reboot, module load/unload or network changes.

Certificate SHA-256: `64ab425a0dbc9b185eca3ffa180161451d7527f31336a88769e62561da9fca2a`.
Signed module SHA-256: `215d15729afb7367c56cd2d522b58bc5209c6fbd9b241a408f291fd7e705a00f`.
Certificate validity: Oct 23 02:56:38 2026 UTC through Oct 22 02:56:38 2029 UTC
(the preparation date was Oct 22 in America/New_York).

The new certificate is not enrolled. Enrollment would persistently trust
modules signed with this private key, not just this one module. It requires
explicit user approval, a root mokutil import with a one-time password entered
in the user's terminal, then user-approved reboot and console MOK confirmation.
The one-time password must never be sent to chat. Ask separately before loading
the signed module after enrollment/trust is verified. Nothing is installed for
automatic module loading. Final offline RHEL qualification remains separate.

Enrollment authorization follow-up: the user explicitly approved enrolling the
prepared certificate and rebooting, with password entry in their own terminal.
Certificate and signed-module hashes were rechecked and matched; the running
kernel still matches. MOK pending import/deletion lists remain empty and the
certificate is not enrolled. Interactive import/reboot instructions were
provided; neither action has been performed by the agent. This approval does
not cover initial module insertion or network configuration.

Post-reboot verification: the user completed the approved reboot/enrollment.
`mokutil --test-key` on the SHA-256-verified lab certificate returned exit 0
and “already enrolled”. Secure Boot remains enabled with integrity lockdown;
pending MOK import/deletion lists are empty. The tool also reports that the
unprivileged kernel trusted-keyring query is unavailable; enrollment is
confirmed, but runtime signature acceptance is not yet tested. The signed
module hash still matches the preparation record, its signer/hash metadata
are correct, and its vermagic matches the unchanged running kernel
6.12.0-211.16.1.el10_2.0.1.x86_64. Both DEFPA endpoints remain unbound and
defpa_external is not loaded. Initial insertion awaits explicit user approval.

The post-reboot kernel journal also explicitly confirms loading the lab
certificate from UEFI:MokListRT: “Loaded X.509 cert 'DEFPA isolated lab module
signing 2026-10-22: 77906c9fcf0c039dc51a60951731c95f40409c48'”. Thus
certificate import into the running kernel is evidenced by boot logs even
though unprivileged keyctl inspection is unavailable. Module insertion remains
untested and pending approval.

Initial module-load authorization: user approved loading the signed lab module.
Pre-insertion checks reconfirmed its SHA-256, exact running-kernel match,
module absence and both target endpoints unbound. NetworkManager reports only
the connected Ethernet management device and loopback. `sudo -n true` returned
“a password is required”; no insmod was attempted by the agent. The user must
run the approved insertion in their own terminal for password entry. Module
unload and network reconfiguration remain outside this approval.

## First approved hardware probe: 2026-10-22

The user ran insmod on the prepared signed module in their terminal. The
module loaded successfully under Secure Boot: /sys/module/defpa_external
reports version 0.1.1, taint O (out-of-tree only), and refcount 0. No signature
verification failure was reported. Both endpoints enabled their resources,
completed probe and registered native ARPHRD_FDDI (774) netdevices:

| PCI endpoint | Interface | MAC | IRQ | MTU |
| --- | --- | --- | --- | --- |
| 0000:03:01.0 | fddi0 | 00:60:b0:58:48:53 | 17 | 4470 |
| 0000:84:01.0 | fddi1 | 00:60:b0:58:48:23 | 17 | 4470 |

The PCI driver is named defxx; its driver/module sysfs links identify the
external defpa_external module. This does not indicate the distribution
module was substituted. Both cards share legacy IRQ 17; no interface was
brought UP, so data-path interrupt delivery has not been validated.

Both interfaces remain DOWN without IP addresses. NetworkManager reports them
unknown/unmanaged; Ethernet enp128s31f6 remains connected. The default read-only
`python3 tools/lab-smoke.py fddi0 fddi1` preflight passed, verifying card/driver
identity and absence of addresses, routes and master membership. No namespaces
were created or networking changed. The reviewed insertion log contains the
expected out-of-tree taint notice and no new WARN/Oops/crash or DMA fault.

This validates signed-module acceptance, PCI probe/reset/address discovery and
registration of both interfaces. It does not validate interface open, ring
formation, TX/RX, interrupt delivery, sustained DMA, bridge power margins,
jumper correctness, or unload/teardown. Physical power/jumper/cabling and exact
card model remain unverified. Namespace execution and traffic require separate
user approval; no unload, reboot, commits or pushes were performed.

First fiber-test authorization: the user approved the two-card namespace
configuration and bounded bidirectional ping test with cleanup. Fresh read-only
preflight passed: fddi0/fddi1 are DOWN and unaddressed, correct external driver,
NetworkManager unmanaged. Ethernet remains connected and owns the default
route. Baseline interface/routes/namespaces/kernel logs were saved locally
outside the repository. Sudo requires interactive password entry, so the
approved harness must be launched in the user's terminal. No namespaces or
traffic have been created by the agent; actual execution results are pending.

## First fiber smoke attempt: FAIL before traffic (2026-10-22)

The user ran the approved namespace harness. It created defpa-c4dbd30247-a,
moved fddi0 and attempted interface open; the kernel logged an IOMMU DMA
fault at requester 03:00.0 (reason 0x41, scalable-mode context not present),
then fddi0 DMA command request failure and adapter open failure. No pings ran;
fddi1 was not moved/opened. The cleanup error obscured the original command
because the immediate sysfs recovery check found fddi0 temporarily absent.

Read-only follow-up confirms both interfaces returned DOWN and unaddressed,
no leftover named namespaces, correct module binding and connected management
Ethernet/default route. No manual network recovery or module unload occurred.
The loaded signed module remains 0.1.1, unchanged. Hardware data-path testing
is blocked at command DMA during first open; this is not a successful ring,
ARP, IPv4 or interrupt qualification result.

The harness was fixed to bound waiting for transient namespace return and
retain original failure details even if cleanup also fails. Four meaningful
regression tests were added; make test now passes 22 Python tests and both
C fixtures. These fixes do not fix the DMA hardware failure. No repeat live
test was run and no module code/rebuild/signature was changed in this step.

The exact-source bridge-alias/scalable-context review and proposed one-boot
intel_iommu=sm_off diagnostic are in docs/IOMMU_DIAGNOSTIC.md. This hypothesis
still needs testing. No boot settings, Secure Boot or IOMMU protection were
changed. New reboot/boot-parameter approval is required before the diagnostic.
Local kernel/baseline/recovery/test logs stay outside the repository. No
commits or pushes. Final separate offline RHEL qualification remains pending.

One-boot IOMMU diagnostic authorization: the user explicitly approved a
temporary GRUB edit adding intel_iommu=sm_off and reboot for the same
distribution kernel. No saved GRUB/BLS files are to be changed. IOMMU DMA
translation and Secure Boot are to remain enabled; verify both after boot.
The user will perform the interactive GRUB edit. Module autoload is not
configured, so insertion after reboot still requires explicit approval.

Approved diagnostic boot verified: /proc/cmdline contains intel_iommu=sm_off
with the same 6.12.0-211.16.1.el10_2.0.1.x86_64 kernel. The boot journal
explicitly says “Scalable mode is disallowed”, “Default domain type: Translated”
and Intel VT-d enabled with IRQ remapping. Secure Boot is enabled and the lab
certificate loads from MOK at boot. Both endpoints enumerate and are unbound;
the external module is absent after reboot. Signed module hash/kernel match
were rechecked. Ethernet is UP. No live retry has run in this boot yet.
The user can explicitly reload the signed module in their terminal, followed
by the already-approved corrected namespace test if the load succeeds.

Per-group protection correction: actual sysfs checks show groups 14 and 23
report identity, as do the sampled NVMe and management groups. The early boot
“Default domain type: Translated” message does not establish the later chosen
per-group domains. Exact intel/iommu.c lines 2965-2970 call
iommu_set_default_passthrough(false) for platform-opt-in enablement when
dmar_disabled was the distribution default. CONFIG_INTEL_IOMMU_DEFAULT_ON=n
and the current command line lacks intel_iommu=on; this explains the identity
domains. The same source/config suggests the prior scalable boot may also
have used identity domains, but no prior per-group snapshot confirms that.
Thus the earlier promise that this setup preserved translated DMA protection
for the cards was too broad. IOMMU remains enabled, but identity domains do
not confine DMA to driver-allocated buffers. No group type was changed by
the agent. The diagnostic remains a test of alias handling, not proof of DMA
isolation. No additional boot changes or traffic were performed.

Diagnostic-boot reload: the user explicitly ran the signed module's insmod
command and it succeeded. Both endpoints again bind to the external driver
and register fddi0/fddi1; both remain DOWN/unaddressed and NetworkManager
unmanaged. Ethernet remains connected. Corrected read-only harness preflight
passes. The reviewed insertion log contains no new DMA fault, crash or driver
warning beyond the expected out-of-tree notice. This still does not exercise
interface open or data-path DMA. Sudo requires a password in the user's own
terminal, so the already-approved smoke retry is awaiting interactive launch.

## Legacy-mode smoke retry: interfaces open, no replies (2026-10-22)

The user reran the corrected harness during the approved intel_iommu=sm_off
boot. Both namespaces were created and both interfaces opened without the
previous DMA-command/IOMMU failure. The first 56-byte-payload ping failed:
30 reported transmissions, zero replies, 100% loss over the 30-second deadline.
The remaining directions/sizes were not run. Ping's reported transmissions
are not proof that frames reached the wire. The count can exceed -c 5 under
this failure/deadline behavior; the test remained bounded by -w 30.

Read-only follow-up confirms no named test namespaces remain, both interfaces
are DOWN/unaddressed and Ethernet is connected. fddi0 has 30 TX drops, zero
completed TX and zero RX; fddi1 has zero completed TX/RX. No new IOMMU fault,
command failure, driver warning or crash appeared in the reviewed journal.
This supports successful command-DMA/interface open in legacy mode, but does
not validate data-path DMA, ARP, ring formation or packet delivery. IRQ 17 is
not registered after interfaces close; no live interrupt sample was captured.

TX source drops packets if the hardware is not LINK_AVAIL, as well as on
preparation/map failure. These counters are consistent with no usable ring,
but do not uniquely identify the cause. No driver binary was changed.
The harness now captures namespace link counters, neighbor tables, routes
and the shared IRQ line on failure before cleanup. Diagnostic errors cannot
skip cleanup or hide the primary error. make test passes 23 Python tests plus
both C fixtures; no repeat live test has been run after this tooling change.

The user reports top duplex pair to top pair and bottom pair to bottom pair,
with both A/B LEDs flashing together; the LED color is unspecified. If label
orientation matches, this is A-to-A/B-to-B, inconsistent with the DEC two-DAS
connection procedure. Exact port labels and fiber TX/RX polarity must still
be confirmed. DEC FDDIcontroller/PCI Installation EK-DEFPA-IN. C01 (July 1996),
pages 2-20/2-21, specifies B-to-A and A-to-B with TX-to-RX per fiber. Table 1-2
(page 1-10) describes flashing green as connection negotiation/no cable,
flashing amber as illegal topology and steady green as PHY connection complete.
These interpretations apply to the documented model family; exact local card
model remains unconfirmed. Evaluate LEDs during active interface operation.
Primary-manual mirror: https://www.ardent-tool.com/NIC/dec_defpa-in.pdf

Next: user checks/reconnects the two lab-only duplex links using A/B labels
and TX/RX polarity, then retries the already-approved bounded smoke test.
No production/GBR networks, module operations or further boot changes are
involved. Source and package artifacts remain uncommitted; no push occurred.

## First successful fiber smoke test: 2026-10-22

After the user changed the two duplex connections to A-to-B and B-to-A, they
reran the approved namespace harness and reported success (“that fixed it”).
The agent observed the live second-direction ping process during this run;
a fresh namespace pair defpa-a14629f410-a/b was active at that point. The
terminal's complete successful ping output was not captured by the agent,
so precise per-probe RTT/loss figures are not recorded.

Post-test observations confirm real traffic on both cards:

| Interface | RX packets / bytes | TX completed packets / bytes | RX/TX errors | Cumulative TX drops |
| --- | --- | --- | --- | --- |
| fddi0 | 22 / 15896 | 22 / 16424 | 0 / 0 | 31 |
| fddi1 | 22 / 15896 | 22 / 16424 | 0 / 0 | 0 |

The configured smoke test uses five pings per direction for 56-byte and
1472-byte ICMP payloads (84-byte and 1500-byte IPv4 packets) with fresh dynamic
ARP state in two separate namespaces. The user-reported pass and counters
are consistent with both sizes/directions completing over physical fiber;
there was no same-namespace local-delivery shortcut or static-neighbor setup.
No packet capture was collected, so wire-byte ARP decoding is not claimed.

fddi0 had 30 TX drops before this run and 31 afterward, an increase of one.
Startup/ring-convergence loss is a possible explanation, not a verified cause;
track fresh counter deltas in future tests. Do not describe this as a zero-drop
or performance qualification result.

Cleanup is confirmed: no named test namespaces or harness/ping processes
remain, both FDDI interfaces are DOWN and unaddressed, and the corrected
read-only preflight passes again. Ethernet remains connected with its default
route unchanged. The reviewed kernel log has no new IOMMU fault, DMA-command
failure, driver warning or crash associated with this test. This exercises
interface open/close, command DMA and bidirectional packet TX/RX on this lab
hardware. It does not qualify repeated lifecycle/teardown robustness.

Conditions: Rocky 10.2 kernel 6.12.0-211.16.1.el10_2.0.1.x86_64, signed external
module 0.1.1, Secure Boot enabled, temporary intel_iommu=sm_off boot, identity
IOMMU domains for the two lab groups. The earlier default scalable-mode
command-DMA fault remains unresolved; the boot edit is temporary and this is
not a permanent fix. Correct A/B mapping resolved the later no-traffic
symptom in the diagnostic boot, independently of the earlier IOMMU problem.

Still pending: exact card model, adapter electrical/power/jumper qualification,
wire capture/ARP details, full 4470-byte FDDI MTU, IPv6, sustained TCP/UDP,
repeat open/close, fiber-break/dual-ring recovery, unload/reload, normal-boot
behavior, translated IOMMU domains, independent-host interoperability, and each
final offline RHEL kernel/hardware. No further live tests, module operations,
permanent boot/network changes, commits or pushes were performed by the agent.

## Full-MTU test preparation: 2026-10-22

The user requested the next test after the initial bidirectional smoke pass;
this authorizes the bounded full-MTU IPv4 namespace check. Current boot still
has intel_iommu=sm_off, module 0.1.1 loaded, both interfaces DOWN/unaddressed,
MTU 4470 and no named test namespaces. Both card identities and external
module binding were rechecked; management Ethernet is UP.

Added --full-mtu to the existing harness. It checks both existing MTUs are
4470 before any network mutation and adds a 4442-byte ICMP echo payload
(20-byte IPv4 + 8-byte ICMP headers = 4470 total) in each direction with
fragmentation prohibited. Existing 56/1472-byte payloads remain baseline
probes; each command is bounded by 30 seconds and the default is five replies.
No MTU, module binary, signing identity or boot settings were changed.

make test passed 26 Python tests and both C fixtures. New tests check MTU
mismatch rejection before mutation, actual full-size command construction
with DF/interface binding in both directions, and cleanup after maximum-size
failure. Read-only --full-mtu preflight passes on the real host. These are
preparation/tooling results; the full-MTU hardware test has NOT RUN yet.
Baseline counters, addresses, routes and logs were saved outside the checkout.
Interactive sudo requires the user to launch the approved test in their own
terminal. Complete output is to be saved in ignored build-results/full-mtu-test.log
so precise probe statistics can be retained. No commits or pushes.

## Full-MTU IPv4 hardware test: PASS (2026-10-23)

The user ran the approved --full-mtu namespace harness and saved its complete
output to ignored build-results/full-mtu-test.log. The agent read this log
and the user's pasted copy, then independently checked post-test state.
The saved log SHA-256 is c65c9b9067d1a77027d5b0f82324af0b9909923a99760646e6ce3a71f11b3fad. Namespace pair was defpa-89cee764b8-a/b.

| IPv4 packet bytes | Direction | Sent / received | Loss | RTT min / avg / max (ms) |
| --- | --- | --- | --- | --- |
| 84 | fddi0 -> fddi1 | 5 / 5 | 0% | 0.274 / 203.750 / 1017.078 |
| 84 | fddi1 -> fddi0 | 5 / 5 | 0% | 0.147 / 0.287 / 0.399 |
| 1500 | fddi0 -> fddi1 | 5 / 5 | 0% | 0.692 / 0.784 / 0.855 |
| 1500 | fddi1 -> fddi0 | 5 / 5 | 0% | 0.755 / 0.829 / 0.950 |
| 4470 | fddi0 -> fddi1 | 5 / 5 | 0% | 1.720 / 1.922 / 2.107 |
| 4470 | fddi1 -> fddi0 | 5 / 5 | 0% | 1.742 / 1.966 / 2.101 |

All 30 echo requests received replies. Full-size probes used a 4442-byte
ICMP payload plus 28 header bytes, with ping -M do prohibiting fragmentation.
The first small-packet reply took approximately 1.017 seconds; subsequent
small-packet replies were below 1 ms. Neighbor resolution/ring convergence
is a possible cause of the initial delay, not proven without a capture.

Counter deltas from the saved pre-test baseline:

| Interface | RX packets / bytes | TX completed packets / bytes | New RX/TX errors | New RX/TX drops |
| --- | --- | --- | --- | --- |
| fddi0 | 32 / 60596 | 33 / 61416 | 0 / 0 | 0 / 0 |
| fddi1 | 32 / 60596 | 32 / 61364 | 0 / 0 | 0 / 0 |

fddi0's cumulative TX drops remain 31 from prior testing; none were added.
Different cumulative packet/byte counts include ARP and FDDI overhead and do
not imply ping loss. No packet capture was collected to decode every frame.

Cleanup is independently confirmed: both interfaces DOWN/unaddressed, no
named test namespaces, and read-only full-MTU preflight passes again. Ethernet
management is connected and its default route remains intact. No new IOMMU
fault, adapter-open failure, driver WARN/Oops or crash appears in the reviewed
kernel log. No module unload/reload or further boot changes were performed.

Separate hardware observation: the boot journal includes one correctable PCIe
physical-layer Receiver Error (RxErr) on root port 0000:80:1d.0, upstream of
bridge 83:00.0 and the second DEFPA card. The event was logged at Oct 23
00:01:57; the test log modification time is 00:06:44 America/New_York. It must
not be attributed to these pings solely by proximity. Sysfs currently reports
one correctable AER event and zero fatal/nonfatal events on that root port.
No pre-test AER-counter snapshot exists. Track fresh AER deltas during later
load tests; do not claim the PCIe path has no recorded errors.

This verifies native FDDI IPv4 echo traffic at the full current 4470-byte MTU
in both directions on this one-host/two-card lab. Conditions remain Rocky
10.2 / 6.12.0-211.16.1.el10_2.0.1.x86_64, signed module 0.1.1, Secure Boot
enabled, temporary intel_iommu=sm_off and identity IOMMU domains. It does not
qualify sustained throughput, IPv6, data integrity beyond ping, translated
IOMMU operation, dual-ring fault recovery, repeated lifecycle robustness,
normal-boot scalable mode, or the final offline RHEL systems.

No driver source or tests were changed during result verification; no extra
hardware test, commits or pushes were performed. Logs/counter snapshots stay
outside commits; the validation summary is reviewable in the repository.

## TCP test preparation: 2026-10-23

The user explicitly requested TCP tests, authorizing the existing isolated
namespace configuration and bounded TCP traffic. Iperf3 was absent; the user
installed it through normal DNF repositories in their terminal. Exact package:
iperf3-3.17.1-6.el10_2.1.x86_64 (cJSON 1.7.15). Its local help confirms all
required options, including --bind-dev, --connect-timeout, -1, -R and -J.

Added --tcp / --seconds (5–60, default 30 per direction) to the existing
namespace harness. The new tools/tcp_probe.py supplies sequential forward and
reverse, single-stream TCP iperf3 transfers. Server binds only 192.0.2.2/fddi1
in its private namespace; client binds 192.0.2.1/fddi0 in the other namespace.
Fresh one-shot listeners use ports 5201/5202. Readiness uses ss without
consuming a client connection. The client has a duration+20-second process
timeout and 5-second connect timeout. Owned server termination/reaping always
precedes namespace cleanup. No UDP, external addresses, management listener,
firewall/offload/buffer changes or automatic kernel/module operations.

Unique ignored build-results/tcp-* directories retain commands, iperf version,
client/server JSON, sender/receiver throughput, retransmits, before/after FDDI
stats and upstream AER counters. Snapshots in that directory bracket the TCP
phase following baseline pings; host-level snapshots outside the checkout
cover the whole invocation. Summary may report incomplete on failure, with
all artifacts retained. Review counter deltas even after transfer completion.

make test passes 34 Python tests plus both C fixtures. Eight new tests cover
lab-only namespace/address/device binding, single-stream/one-shot constraints,
server exit/client timeout/TERM-to-KILL ownership cleanup, zero/short transfer
rejection, counter/summary retention on error, duration bounds and namespace
cleanup after a TCP callback timeout. The actual transfer function also passed
a 1-second forward/reverse local-loopback self-check using installed iperf3,
rewriting addresses/ports only in an external scratch script. Those numbers
are loopback results, not FDDI throughput and must not be presented as such.

Real-host read-only --tcp --seconds 30 preflight passes. Both FDDI interfaces
remain DOWN/unaddressed on the same temporary sm_off boot. TCP hardware
execution has NOT RUN. Sudo still needs the user's terminal password, so the
approved harness is ready for interactive launch with a captured console log.
No module binary, signing identity, boot configuration, commits or pushes
were changed during TCP preparation. No additional hardware traffic ran.

## First bounded TCP hardware tests: transfers PASS, PCIe errors recur (2026-10-23)

The user ran the approved --tcp --seconds 30 harness. Complete console and
client/server JSON are retained in ignored build-results/tcp-test.log and
build-results/tcp-f83b4f8f6c7c. The agent independently read all four iperf3 JSON
files, confirmed no iperf errors and verified the sender retransmit counters.
Namespace pair was defpa-28652652fc-a/b. Baseline pings passed 20/20 replies;
the first reply took approximately 1.022 seconds, like the earlier cold-start
smoke/full-MTU runs. Its cause remains unproven without capture.

| Direction | Receiver Mbps | Receiver bytes | Receiver seconds | Sender Mbps | TCP retransmits |
| --- | --- | --- | --- | --- | --- |
| fddi0 -> fddi1 | 96.967785 | 363986944 | 30.029515 | 97.408129 | 0 |
| fddi1 -> fddi0 | 96.989772 | 363724800 | 30.001085 | 97.434431 | 0 |

These are sequential one-stream IPv4 TCP application throughput measurements,
not simultaneous full duplex, UDP, file integrity or long-term reliability
qualification. Both endpoints use the same host kernel and CPU. No zero-copy,
parallel stream, window, buffer, offload or driver tuning was applied.

TCP-phase counter deltas (after warm-up pings):

| Interface | RX packets / bytes | TX completed packets / bytes | New RX/TX errors | New RX/TX drops |
| --- | --- | --- | --- | --- |
| fddi0 | 123946 / 370973948 | 123847 / 373920747 | 0 / 0 | 0 / 0 |
| fddi1 | 123847 / 370948419 | 123946 / 373948652 | 0 / 0 | 0 / 0 |

Full-invocation post-test counters also show no added FDDI errors/drops;
fddi0's cumulative TX-drop count remains 31 from prior tests.

PCIe finding: root port 0000:80:1d.0 (serving bridge 83:00.0 and fddi1) had
correctable physical-layer RxErr count 1 before TCP and 16 after TCP: +15.
TOTAL_ERR_COR and rootport_total_err_cor likewise increased by 15. These
represent the same reported events in multiple counters, not 45 events.
The first card's upstream root port 0000:00:06.0 showed zero AER deltas.
Both ports' fatal and uncorrectable nonfatal counters remained zero. The
journal confirms recurring correctable RxErr messages during the test window.
TCP delivery was successful, but this adapter/slot link is not a clean
hardware qualification. Source of the reception errors (adapter, seating,
slot/link signal quality, power path or firmware behavior) is not identified.
Do not attribute them to fiber loss or the FDDI driver without evidence.
Investigate the second PCIe path before longer stress tests; do not hide AER
messages, disable protection, or change PCIe settings as a shortcut.

Cleanup is independently verified: no named test namespaces, both cards DOWN
and unaddressed, NetworkManager still reports them unmanaged, and Ethernet
management/default route remain intact. No iperf3 or harness process remained;
a read-only TCP preflight passes again. No new IOMMU DMA fault, adapter-open
failure, driver WARN/Oops or crash appeared in the reviewed log. The PCIe
correctable errors are retained explicitly, not treated as a clean log.

Conditions remain Rocky 10.2 / kernel 6.12.0-211.16.1.el10_2.0.1.x86_64,
module 0.1.1 signed with the enrolled lab certificate, Secure Boot enabled,
temporary intel_iommu=sm_off and identity IOMMU domains. Scalable-mode DMA,
translated-domain testing, adapter electrical qualification, IPv6, UDP,
repeated lifecycle/link-failure recovery and final offline RHEL remain open.
No extra live tests, hardware/PCIe changes, module operations, reboot,
permanent configuration changes, commits or pushes were performed by the
agent during verification. Raw logs remain outside commits; summaries are
reviewable in this validation record.

## Second bounded TCP test: transfers PASS, PCIe errors persist (2026-10-23)

The user completed a second run with the same 30-second sequential forward/
reverse harness. Raw JSON is in ignored build-results/tcp-e39c33921881;
the agent verified all four client/server JSON files have no iperf error and
both measured receive intervals exceed 30 seconds. No additional test ran.

| Direction | Receiver Mbps | Received bytes | Receiver seconds | Sender Mbps | Retransmits |
| --- | --- | --- | --- | --- | --- |
| fddi0 -> fddi1 | 97.003175 | 364118016 | 30.029369 | 97.408165 | 0 |
| fddi1 -> fddi0 | 96.989746 | 363724800 | 30.001093 | 97.363384 | 0 |

The first run received 96.967785/96.989772 Mbps with zero retransmits.
The second run likewise added no FDDI RX/TX errors or drops on either card.
The second adapter's root port 0000:80:1d.0 added 2 correctable RxErr events
(16 -> 18), compared with +15 during the first TCP phase. Its fatal and
uncorrectable nonfatal deltas stayed zero; the first adapter's upstream
AER counters had no changes. The journal confirms the two RxErr messages.
This is fewer observed events, not an error-free PCIe path or proof that
seating caused or fixed the issue. The user reported the card felt wobbly,
but the agent has no confirmed description of a physical adjustment, and
these two short runs do not establish a statistically stable error rate.

Cleanup is independently confirmed: no named test namespaces or iperf3
process, both interfaces DOWN/unaddressed, Ethernet management connected
with its default route intact. Kernel command line still includes the
temporary intel_iommu=sm_off setting. No IOMMU fault or driver crash is shown
in the reviewed journal; recurring correctable AER events are preserved.
The existing lab qualification and offline RHEL limitations remain unchanged.

Continue investigating the adapter/slot/power/mechanical path before longer
stress qualification. No root-port, boot, networking, module, hardware or
firmware settings were changed by the agent during review. No commits/pushes.

## UDP preparation: 2026-10-23

The user explicitly requested UDP tests following two successful bounded TCP
runs. Added mutually exclusive --udp/--tcp modes using the existing isolated
namespace lifecycle and shared process owner in tools/tcp_probe.py. UDP mode
uses fixed 10/50/90 Mbps application rates, one stream sequentially in each
direction for each rate, 1472-byte payloads (1500-byte IPv4), and --dont-fragment.
Requested initial command uses --seconds 15: six 15-second transfers, plus
baseline pings, approximately two minutes total. No unbounded/saturation mode
or parallel streams. Existing address/device binding and process timeouts apply.
No driver binary, module load/unload or boot changes were made.

The installed iperf3 3.17.1 help confirms UDP/rate/length/DF options. Loss,
packet-count and jitter summaries use the actual receiver's JSON (server
forward, client reverse), and retain actual sender/receiver throughput.
Nonzero loss is reported without being mislabeled as TCP retransmissions
or silently treated as zero. Unique ignored udp-* result directories retain
complete client/server JSON plus before/after FDDI/AER evidence for each
rate/direction and the complete UDP phase, including on partial failure.

make test passes 41 Python tests and both C fixtures. Seven new tests cover
receiver selection with nonzero loss/jitter, bounded rate and fixed packet
size/DF, rejection of unlimited/out-of-profile rates, all six ordered phases,
per-phase/aggregate evidence on timeout, sender-only report rejection, and
TCP/UDP CLI exclusivity before network mutation. Both actual forward/reverse
1-second UDP transfers at 10 Mbps also passed a loopback-only self-check with
the installed iperf3. Those numbers are not FDDI hardware results. No repeat
TCP hardware run or UDP fiber traffic has been performed by the agent.

Real-host read-only UDP preflight passes. Both cards remain DOWN/unaddressed
with no named test namespaces on the same temporary sm_off diagnostic boot.
Host baseline counters, AER, addresses/routes and journal were saved outside
the checkout. UDP hardware execution is NOT RUN and awaits interactive sudo
in the user's terminal. No commits or pushes. Existing PCIe, power/jumper,
scalable-IOMMU and offline-RHEL qualification gaps remain open.

## Initial bounded UDP tests: zero reported loss, PCIe errors persist (2026-10-23)

The user ran the approved --udp --seconds 15 harness. Result directory is
ignored build-results/udp-374a3ddbff10, with console output in udp-test.log.
The agent read the aggregate summary and all twelve client/server JSON
reports, checked actual-receiver metrics and per-phase counter snapshots.
All six transfers completed with nonzero receive data over at least 15
seconds, and no iperf error was reported. One 1472-byte payload stream was
used per phase (1500-byte IPv4 packet), DF requested. No parallel traffic.

| Offered Mbps | Direction | Received Mbps | Reported datagrams | Lost | Receiver jitter ms |
| --- | --- | --- | --- | --- | --- |
| 10 | fddi0 -> fddi1 | 9.999101 | 12737 | 0 | 0.023146 |
| 10 | fddi1 -> fddi0 | 9.999447 | 12738 | 0 | 0.026170 |
| 50 | fddi0 -> fddi1 | 49.995834 | 63685 | 0 | 0.177260 |
| 50 | fddi1 -> fddi0 | 49.997253 | 63690 | 0 | 0.160464 |
| 90 | fddi0 -> fddi1 | 89.992327 | 114633 | 0 | 0.196961 |
| 90 | fddi1 -> fddi0 | 89.993455 | 114640 | 0 | 0.195080 |

Total receiver-reported datagrams across six phases: 382123, zero reported
lost datagrams (0%). This is iperf3 sequence/loss measurement, not an
independent payload hash/integrity test or wire capture. Jitter is the
receiver's reported metric, not end-to-end latency. Rates are UDP application
payload Mbps, not raw FDDI wire bitrate. Full 4470-byte UDP and simultaneous
bidirectional load were not tested.

Both interfaces' aggregate and per-phase RX/TX error/drop deltas were zero.
The second adapter's root port 0000:80:1d.0 added no AER errors during the
10 or 50 Mbps phases. At 90 Mbps forward it added 5 correctable RxErr events
and 1 correctable BadTLP flag; at 90 Mbps reverse it added 1 RxErr. Aggregate
rootport correctable-event count rose 18 -> 24 (+6); RxErr likewise +6,
BadTLP 0 -> 1. The journal shows a combined RxErr/BadTLP report (status 0x41),
so do not sum this as seven independent events. Fatal and uncorrectable
nonfatal counters stayed zero. The first adapter's upstream AER deltas were
zero. These observations associate the new events with the high-rate phases
of this run, but do not prove root cause or a repeatable load threshold.
Successful UDP delivery does not establish an error-free PCIe hardware path.

Cleanup is independently confirmed: no named test namespaces or iperf3
process, both FDDI interfaces DOWN/unaddressed, read-only UDP preflight passes,
and management Ethernet/default route are unchanged. The reviewed journal
has the recorded AER messages but no new IOMMU DMA fault, adapter-open failure,
driver WARN/Oops or crash. No further traffic or physical/boot/driver changes
were performed during verification. Raw logs and hash manifests are retained
outside commits. No commits or pushes.

Conditions remain the same Rocky 10.2 / 6.12.0-211.16.1.el10_2.0.1.x86_64,
signed module 0.1.1, Secure Boot enabled, temporary intel_iommu=sm_off and
identity IOMMU domains. UDP at these bounded rates now has initial evidence;
ring-break/reconnect/failover, longer reliability runs, full-MTU UDP, IPv6,
independent-host interoperability, normal scalable-mode DMA, adapter/power/
jumpers, translated IOMMU domains and final offline RHEL remain unqualified.

## Commit checkpoint: 2026-10-23

The user requested committing and pushing the current lab work before further
experimental directions. Fresh non-hardware verification passed: make test
(41 Python tests plus the portable ARP and mocked TX C fixtures), then
make clean and make W=1 KCFLAGS=-Werror against
6.12.0-211.16.1.el10_2.0.1.x86_64. MODPOST/link passed; BTF generation was
skipped because the development tree lacks vmlinux. All five vendored source
hashes remain unchanged. Rebuilding only updates the unsigned checkout binary;
it does not replace the separately signed copy or the running module.
No additional hardware traffic, module operations, boot or network changes
were performed for this checkpoint. Keys, binaries and raw machine logs are
excluded from commits. Secure Boot documentation now distinguishes confirmed
enrollment/loading from its historical preparation entries.

Scalable-mode repair remains a design investigation, with no corrective patch
implemented or tested. Candidate directions are Intel IOMMU bridge-alias
context handling or a narrowly scoped early PCI alias quirk. Setup, shared
requester ownership, failure unwind and teardown must be considered together;
a DEFPA-only DMA-buffer change does not establish a fix. Future kernel
experiments require separate approval and must preserve the distribution
kernel for recovery. Correctable PCIe AER errors remain independently open.

## UDP fragmentation test preparation: 2026-10-23

The user requested building a fragmentation test after describing IPv4 UDP
port 18001, IHL 5, TTL 30, literal ToS byte 4 and DF clear. The ToS description
as maximum throughput is inconsistent with the original whole-byte encoding;
the test preserves the stated byte without claiming that interpretation.
ALHP/protocol 61 and IHL 10 remain separate, unimplemented test cases.

Added --fragmentation as a mutually exclusive harness mode, with no iperf3
requirement and no driver/kernel changes. Existing native-card identity,
DOWN/unaddressed, management separation and namespace cleanup checks apply.
The mode requires existing MTU 4470 and includes full-MTU baseline pings.
It sends five synthetic UDP payloads at each of 4442, 4443, 8192, 32768 and
65507 bytes, sequentially in both directions (50 data messages). Both source
and destination ports are 18001; the real application's source-port rule and
precise sub-64-KB size limit remain unconfirmed.

Python UDP sockets explicitly select IP_PMTUDISC_DONT (Linux UAPI option
IP_MTU_DISCOVER=10, value=0), bind the private test addresses and devices, and
read back socket settings. No manually constructed IP fragments or global
socket/sysctl changes. Each received message is checked byte-for-byte against
a nonce/sequence-dependent pattern, with SHA-256/length/sequence in a small
acknowledgement checked by the sender. There are no retries, only one message
outstanding and a 50 ms pause after each acknowledgement. Socket and process
deadlines bound failures. Owned sender and receiver children are reaped before
namespace deletion, including Python-handled interruption/failure paths.

Each phase saves commands, worker reports/logs, FDDI/AER and namespace IPv4
SNMP snapshots/deltas in ignored build-results/fragmentation-*. Passing requires
complete integrity reports and kernel fragment/reassembly evidence for the
large messages, zero FragFails/ReasmFails, and no fragmentation for the
4442-byte control. Missing counter evidence fails. Original transfer errors
survive a secondary counter-collection failure. This provides kernel evidence,
not a wire capture or production application compatibility claim.

Verification on Rocky kernel 6.12.0-211.16.1.el10_2.0.1.x86_64, Python 3.12.14:

- make test: PASS, 56 Python tests and both ARP/TX C fixtures. Fifteen new tests
  cover entire-payload corruption, truncation, wrong peer/token, duplicates,
  timeout/ack failure, explicit socket settings, namespace-only commands,
  per-phase counters, lack of fragment evidence, process ownership on timeout/
  interrupt, failure records, CLI exclusivity, read-only preflight and mocked
  namespace recovery after a callback failure.
- python3 -m py_compile on both new helpers and lab-smoke.py: PASS.
- Actual UDP loopback-only self-check: all 50 messages across all sizes and
  both directions passed byte/hash/ack checks using 127.0.0.1 and 127.0.0.2,
  device lo and port 18001. Socket options read back PMTU discovery 0, TTL 30,
  ToS 4. No interface MTU or network configuration was changed. Loopback's MTU
  does not establish FDDI fragmentation or physical traffic success.
- Vendor integrity: all five pinned v6.12 files pass make test verification.
- git diff --check: PASS. No module rebuild was needed for Python-only changes.

Read-only host checks now show the same kernel but no intel_iommu=sm_off boot
argument, no loaded defpa_external/defxx module and no fddi0/fddi1 interfaces.
Both 1011:000f PCI endpoints still enumerate. The concrete --fragmentation
preflight therefore fails safely on missing fddi0 sysfs, before any mutation.
The previous successful diagnostic boot/module state must not be assumed.
No hardware fragmentation traffic, namespaces, module load/unload, boot/Secure
Boot changes or network reconfiguration was performed. Restore an explicitly
approved test setup before proposing fiber execution. Scalable-mode DMA,
identity-domain protection caveat, PCIe AER, electrical and offline RHEL gates
remain unresolved. These changes are uncommitted and have not been pushed.


Fragmentation hardware-run readiness follow-up (2026-10-23): the user approved
restoring the temporary sm_off boot, signed-module loading and the bounded
namespace fragmentation test. /proc/cmdline confirms intel_iommu=sm_off on the
same exact kernel; Secure Boot remains enabled, the lab certificate is enrolled
and the signed module hash matches the prior record. Both lab groups still
report identity, not translated DMA confinement. The user ran insmod in their
terminal; defpa_external 0.1.1 is loaded and both endpoints bind/register as
fddi0/fddi1. Both are DOWN/unaddressed and unmanaged, with no named namespaces.
The management Ethernet/default route remain present. The reviewed insertion
log has the expected out-of-tree notice but no new DMA fault or driver crash.
Read-only --fragmentation preflight passes, including both MTUs at 4470.
Pre-test interface/AER snapshots are retained outside the checkout. Hardware
fragmentation execution still awaits the user's interactive sudo launch;
no network configuration or additional traffic was performed by the agent.


## Initial physical UDP fragmentation/integrity test: PASS (2026-10-23)

The user completed the approved --fragmentation namespace test. The agent
reviewed build-results/fragmentation-test.log and all ten phase snapshots,
commands and twenty worker reports in ignored
build-results/fragmentation-c2ff27e52b1a. The console SHA-256 is
b9dd142fb99b27d8105d6bf9bdfc4b285eae4f2b65f64f744502e326bebf5406.
A result-file hash manifest and pre/post evidence stay outside commits.

All 50 data messages passed exact received-byte checking and sender receipt
verification, with no application retries. The agent independently regenerated
each payload from the saved command's nonce, size and sequence and recomputed
all report digests; sender/receiver records match. Every socket report reads
PMTU discovery 0, TTL 30 and literal ToS byte 4. Both source and destination
ports were 18001; no ALHP or production application message format was used.

The following measured deltas hold separately for each direction (five data
messages per size/direction):

| UDP payload bytes | Sender FragOKs / FragCreates | Receiver ReasmOKs / ReasmReqds |
| --- | --- | --- |
| 4442 | 0 / 0 | 0 / 0 |
| 4443 | 5 / 10 | 5 / 10 |
| 8192 | 5 / 10 | 5 / 10 |
| 32768 | 5 / 40 | 5 / 40 |
| 65507 | 5 / 75 | 5 / 75 |

All FragFails/ReasmFails deltas were zero. In total, 40 fragmented datagrams
were reassembled from 270 IP fragments, plus ten unfragmented controls.
The largest UDP payload corresponds to 65535 bytes including UDP/IPv4 headers
and required 15 fragments per message. This is kernel counter evidence and
complete application payload verification, not a decoded wire capture.
All six preceding ping groups passed, five replies each at 84/1500/4470 IPv4
bytes in both directions (30/30).

Each phase's FDDI RX/TX error/drop deltas were zero. Across UDP phases each
card added 165 RX packets/583170 bytes and 165 TX packets/587130 bytes.
Whole-invocation counters differ: fddi0 TX drops rose from zero at the saved
pre-test baseline to one before the first UDP snapshot, remaining one through
completion. This occurred during baseline setup/pings; startup/convergence
is possible but unproven. Do not report the entire invocation as zero-drop.
Both cards ended with 197 RX and 197 completed TX packets and no RX/TX errors.

All available PCIe AER counters along both lab paths showed zero per-phase
and whole-invocation deltas against the independently saved pre-test baseline.
The reviewed boot journal has no new RxErr/BadTLP event, DMA fault, adapter
failure, WARN/Oops/BUG associated with the run. This clean bounded low-rate
run does not resolve prior higher-rate correctable PCIe errors.

Recovery is independently verified: no named namespaces or Python test
workers remain, both interfaces are DOWN/unaddressed and read-only preflight
passes. Ethernet management address/default route remain intact. No extra
hardware test, module operation or boot/network setting change was performed
during verification. The module remains loaded. Conditions: exact Rocky kernel
6.12.0-211.16.1.el10_2.0.1.x86_64, signed module 0.1.1, Secure Boot enabled,
temporary intel_iommu=sm_off and identity groups. Scalable-mode DMA, translated
DMA protection, sustained fragmented load, deliberate fragment loss, ALHP,
actual application compatibility and final offline RHEL remain unqualified.
Documentation records this result; no commit or push was performed.

## Read-only investigation of the first TX discard: 2026-10-23

Traced all active xmt_discards writers, the registered replacement TX callback,
open/interrupt/flush handling and the saved fragmentation baseline/logs.
docs/TX_DROP_INVESTIGATION.md records the evidence and diagnostic proposal.
The one discard predates UDP and final close. Zero tx_errors disfavors an
invalid-length drop, and full-ring BUSY does not directly increment the drop
counter. First-ARP transmission while the ring is not LINK_AVAIL is the
leading hypothesis, supported by a 1016.813 ms first echo response followed
by sub-millisecond small responses. The original echo request did receive a
reply. A startup descriptor flush or preparation/DMA failure cannot be
excluded; there is no per-reason record or packet capture from that moment.
No repeat test, module build/load/unload, tracing configuration or network
change was performed. No commit/push. Existing interfaces remain DOWN and
unaddressed with the same cumulative drop count.


## Promiscuous packet-recording preparation: 2026-10-23

The user asked about a listen/record mode to extract MAC/IP addressing from
FDDI traffic. Source inspection confirms the existing driver registers
ndo_set_rx_mode=dfx_ctl_set_multicast_list, which enables LLC individual/group
promiscuous reception on IFF_PROMISC. No kernel/module changes are needed for
this prepared tooling. The driver is not a raw PHY/token/SMT analyzer and
continues normal FDDI participation when UP; no zero-transmit promise is made.

Added tools/lab-capture.py: one explicitly selected unused native lab card,
read-only preflight default, --execute --isolated-lab required for capture.
It reuses existing device/driver/address/route/master/DOWN safeguards, moves
only that card to a private namespace, disables IPv6 before UP, assigns no IP
and sends no probe/application traffic. Bounded tcpdump promiscuous capture
has no BPF filter, 5–60 seconds (default 30), at most 10000 records with 4608
snapshot bytes. Parent-owned stdout preserves native FDDI PCAP; numeric verbose
text decoding extracts host-visible MAC/IP addresses, protocols, ports and
fragment information. Before/after FDDI/AER counters and tcpdump drop logs are
retained. Child ownership/flush/reap precede namespace cleanup and final
DOWN/unaddressed validation. No Ethernet/production interface support or
unbounded background capture was added. Raw result directory mode is 0700.

make test passes 65 Python tests plus both C fixtures. Nine new tests cover
read-only/no-lab-ack safeguards, bounded unfiltered commands, time-limit SIGINT,
error/interrupt child reaping, namespace recovery/no probes/no addresses,
uncreated-namespace protection, error preservation, native PCAP validation and
actual tcpdump offline decoding. Synthetic FDDI fixtures decode canonical MACs,
IPv4 source 224.0.0.1, multicast destination 239.1.18.52, UDP port 18001,
protocol 61, 40-byte IPv4 headers/options and non-initial fragments. No live
packet socket was opened for these tests. This does not establish actual
promiscuous receive coverage or availability of every frame on hardware.

Real-host read-only capture preflight passes on fddi0; tcpdump is installed.
Both interfaces remain DOWN/unaddressed on the same sm_off boot. No live
capture, interface move/UP, multicast-group join, test traffic, module load/
unload, boot change, commit or push was performed. Execution requires explicit
approval for its namespace/interface changes. All GBR/production equipment
remains off-limits; references to other rings have not changed that scope.
See docs/PACKET_CAPTURE.md for operational limits and the future procedure.


## Fragmentation/capture commit checkpoint: 2026-10-23

The user requested committing/pushing the current work and deferred live
capture testing until an offline installation is available. Fresh make test
passed all 65 Python tests and both portable/mock C fixtures; all five vendor
hashes passed. Python byte-compilation of the changed/new executable tools and
git diff --check passed. No driver source changed in this checkpoint, so no
module rebuild, signing, loading or extra hardware testing was performed.

The capture guide now records offline runtime prerequisites and the need to
transfer the complete source tree, stage target-distribution RPM dependencies,
and build/sign/qualify against the exact target kernel. tcpdump/libpcap on the
lab host are 4.99.4-10.el10.x86_64 and 1.10.4-7.el10.x86_64 respectively.
Offline operation does not establish qualification or extend network scope.
The fragmentation hardware pass and first-TX-discard investigation remain
recorded separately from synthetic/offline capture tests. Live promiscuous
capture, actual application traffic, scalable-mode repair and final offline
RHEL compatibility remain unvalidated. Raw logs, packet data, generated
binaries and private signing material are excluded from the commits.
