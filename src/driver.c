/* SPDX-License-Identifier: GPL-2.0-only */
#include "compat.h"
#include <linux/netdevice.h>
#include "arp_compat.h"

static int defpa_register_netdev(struct net_device *dev);

/* Keep the hardware implementation byte-for-byte traceable to upstream. */
#define register_netdev defpa_register_netdev
#include "../vendor/defxx.c"
#undef register_netdev

/* With CONFIG_FDDI disabled, arp_create() writes hardware type 774 rather
 * than RFC 1390's type 1. Its receive path still rejects 774. Correct only
 * this known outgoing form, after the kernel has finished constructing ARP.
 * A header_ops.create hook is too early: arp_create fills ARP after it runs.
 */
static netdev_tx_t defpa_start_xmit(struct sk_buff *skb, struct net_device *dev)
{
	if (!IS_ENABLED(CONFIG_FDDI) && skb->protocol == htons(ETH_P_ARP)) {
		unsigned char buffer[DEFPA_ARP_FRAME_LEN];
		const unsigned char *frame;

		frame = skb_header_pointer(skb, 0, sizeof(buffer), buffer);
		if (frame && defpa_arp_needs_fix(frame, sizeof(buffer))) {
			if (skb_ensure_writable(skb, sizeof(buffer))) {
				DFX_board_t *bp = netdev_priv(dev);

				bp->xmt_discards++;
				dev_kfree_skb_any(skb);
				return NETDEV_TX_OK;
			}
			defpa_fix_arp(skb->data, sizeof(buffer));
		}
	}
	return dfx_xmt_queue_pkt(skb, dev);
}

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

MODULE_VERSION("0.1.0");
