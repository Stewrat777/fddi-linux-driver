/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef DEFPA_EXTERNAL_COMPAT_H
#define DEFPA_EXTERNAL_COMPAT_H

#include <linux/kconfig.h>
#include <linux/module.h>

/* First qualification target: x86-64 PCI DEFPA only. */
#if !defined(CONFIG_X86_64) || !defined(CONFIG_PCI)
#error "defpa_external currently targets x86-64 PCI kernels only"
#endif
#if defined(CONFIG_EISA) || defined(CONFIG_TC)
#error "EISA and TURBOchannel kernels are outside this port's initial scope"
#endif

/* Older x86 kernels have port I/O but predate the HAS_IOPORT option. */
#ifndef CONFIG_HAS_IOPORT
#define CONFIG_HAS_IOPORT 1
#endif

/* Link our own FDDI helpers even when the host has CONFIG_FDDI disabled.
 * These names are local to our module and never exported to other modules.
 */
#define alloc_fddidev defpa_alloc_fddidev
#define fddi_type_trans defpa_fddi_type_trans

#endif
