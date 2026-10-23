/* SPDX-License-Identifier: GPL-2.0-only */
#include "compat.h"
#include <linux/netdevice.h>
#include "arp_compat.h"

static int defpa_register_netdev(struct net_device *dev);

/* Build from a verified vendor baseline plus the explicit safety patch. */
#define register_netdev defpa_register_netdev
#include "../.defpa-build/defxx.c"
#undef register_netdev

/* With CONFIG_FDDI disabled, arp_create() writes hardware type 774 rather
 * than RFC 1390's type 1. Its receive path still rejects 774. Correct only
 * this known outgoing form, after the kernel has finished constructing ARP.
 * A header_ops.create hook is too early: arp_create fills ARP after it runs.
 */
static int defpa_prepare_arp(struct sk_buff *skb)
{
	if (!IS_ENABLED(CONFIG_FDDI) && skb->protocol == htons(ETH_P_ARP)) {
		unsigned char buffer[DEFPA_ARP_FRAME_LEN];
		const unsigned char *frame;

		frame = skb_header_pointer(skb, 0, sizeof(buffer), buffer);
		if (frame && defpa_arp_needs_fix(frame, sizeof(buffer))) {
			if (skb_ensure_writable(skb, sizeof(buffer))) {
				return -ENOMEM;
			}
			defpa_fix_arp(skb->data, sizeof(buffer));
		}
	}
	return 0;
}

#include "tx.h"

/* Same operations as the pinned upstream table except the TX wrapper. */
static const struct net_device_ops defpa_netdev_ops = {
	.ndo_open = dfx_open,
	.ndo_stop = dfx_close,
	.ndo_start_xmit = defpa_start_xmit,
	.ndo_get_stats = dfx_ctl_get_stats,
	.ndo_set_rx_mode = dfx_ctl_set_multicast_list,
	.ndo_set_mac_address = dfx_ctl_set_mac_address,
};

static int defpa_register_netdev(struct net_device *dev)
{
	dev->netdev_ops = &defpa_netdev_ops;
	return register_netdev(dev);
}

MODULE_VERSION("0.1.1");
