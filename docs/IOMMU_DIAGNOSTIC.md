# First interface-open failure and proposed diagnostic

The approved 2026-10-22 namespace smoke test failed while bringing fddi0 UP.
No pings ran and the second interface was not moved. The boot journal shows:

```text
DMAR: [DMA Read NO_PASID] Request device [03:00.0] fault addr 0x24821000 [fault reason 0x41] SM: Present bit in Context Entry is clear
fddi0: DMA command request failed!
fddi0: Adapter open failed!
```

Both physical cards are back in the initial namespace, DOWN and unaddressed.
No test namespace remains; the management Ethernet/default route are intact.
The immediate cleanup check raced asynchronous namespace destruction and
hid the failing ip command. The harness now waits up to three seconds for a
missing returned interface and preserves the original error, command, stdout
and stderr even if cleanup also fails. All 22 Python tests plus ARP/TX C
fixtures pass. Recovery was checked read-only; no repeat hardware test ran.

## Exact-source evidence

Sources came from the same signature-verified exact Rocky kernel SRPM.
Additional file hashes are in reference/rocky-iommu-audit.json.

- The running config enables INTEL_IOMMU_SCALABLE_MODE_DEFAULT_ON. The fault
  explicitly reports SM, supporting that scalable mode is active.
- The endpoint is 03:01.0 behind ASM1083/1085 bridge 02:00.0. Its blocked DMA
  requester is 03:00.0, consistent with PCIe-to-PCI bridge aliasing.
- drivers/pci/search.c pci_for_each_dma_alias supplies the subordinate-bus
  device-0/function-0 identity with the bridge as callback pdev.
- drivers/pci/quirks.c contains the existing ASMedia 1b21:1080 bridge-alias
  quirk; it is conditional for bridges lacking PCIe capability, not a new
  fix to apply blindly.
- drivers/iommu/intel/pasid.c pci_pasid_table_setup skips an alias callback
  when its pdev differs from the endpoint dev. In this topology that can skip
  the bridge alias context needed by 03:00.0. The legacy context-mapping path
  in iommu.c processes bridge aliases instead.

This is a strong source-backed explanation, not a tested fix. Physical
power/jumpers, other hardware issues and further driver bugs are not excluded.
Do not disable DMA protection globally or pretend the failure is fiber loss.
Changing FDDI packet framing would not address this context-table fault.

## Proposed one-boot diagnostic — approval required

Use the same distribution kernel with the temporary parameter
`intel_iommu=sm_off`. This selects legacy VT-d mode and keeps the IOMMU enabled. Actual
per-device DMA protection must be checked; global enablement is insufficient. It does not replace the kernel or change Secure Boot.
It affects IOMMU mode for the whole host during that boot; hardware relying on
scalable-mode features may behave differently. The exact kernel documents
this parameter and its parser accepts it. No boot settings have been changed.

After user approval, save work and reboot. At the GRUB menu select the same
6.12.0-211.16.1.el10_2.0.1.x86_64 kernel and press e. Append
`intel_iommu=sm_off` to the line starting linux/linuxefi, leaving all existing
arguments intact. Boot with Ctrl-X or F10. This edit lasts for that boot only;
boot normally without editing to revert. Do not edit saved GRUB/BLS files.

Before rerunning anything, inspect /proc/cmdline, the kernel journal, Secure
Boot, IOMMU translated-domain state, both PCI identities and Ethernet. The
module is not installed for autoload, so another explicit load authorization
is needed after reboot. Verify the signed module still matches the kernel.
Use the corrected harness only after those checks and approved module load;
existing approval covers this two-card namespace test and cleanup. If the
same DMA fault recurs, stop and retain logs. Do not add iommu=pt or
intel_iommu=off as an unapproved shortcut.

Success would qualify this diagnostic boot only. Any permanent workaround
needs separate review; final offline RHEL kernels/hardware remain unqualified.

## Diagnostic boot verified, per-group caveat

The user booted the same kernel with intel_iommu=sm_off. Kernel logs confirm
scalable mode disallowed, VT-d and IRQ remapping enabled; Secure Boot is
enabled and the lab MOK certificate loads. Both endpoints are visible and
unbound after reboot; signed-module hash/kernel match.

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

## First legacy-mode retry

Both interfaces opened and reached the ping stage without the original DMA
fault. The first ping received zero replies and fddi0 recorded 30 TX drops
with no completed TX/RX. Cleanup succeeded. The user's reported top-to-top
and bottom-to-bottom duplex cabling needs checking against A-to-B/B-to-A
and TX-to-RX. See VALIDATION.md and the DEC installation manual cited there.
This is progress past command initialization, not successful ring operation.

## Successful smoke test after cabling correction

The user corrected the links to A-to-B/B-to-A and reported the smoke retry
passed. Post-test counters show 22 RX and 22 completed TX packets on each
card, zero RX/TX errors, and successful namespace cleanup. fddi0's cumulative
TX drops increased from 30 to 31; the cause of the additional drop is not
proven. This establishes basic bidirectional fiber traffic on the temporary
legacy-mode boot, not a fix for scalable-mode DMA or DMA-isolation proof.
No full successful terminal log or packet capture was collected. See the
2026-10-22 success entry in VALIDATION.md for evidence and remaining gates.
