/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "compat.h"

/* Upstream's standalone core exports its helpers. We link them privately
 * into this composite module, so suppress only this translation unit's
 * exports. module.h was already included by compat.h.
 */
#undef EXPORT_SYMBOL
#define EXPORT_SYMBOL(symbol)

#include "../vendor/fddi.c"
