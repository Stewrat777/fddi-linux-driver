/* SPDX-License-Identifier: GPL-2.0-only */
/* Derived from Linux v6.12 drivers/net/fddi/defxx.c, dfx_xmt_queue_pkt.
 * Copyright Digital Equipment Corporation 1996.
 * Original author: Lawrence V. Stefani. See vendor/defxx.c for full notices.
 *
 * Keep the vendor baseline intact. This replacement checks ring space before
 * touching the skb or descriptor, and consumes failed DMA mappings as drops
 * rather than returning BUSY with a stopped queue and no completion to wake it.
 */
static netdev_tx_t defpa_start_xmit(struct sk_buff *skb, struct net_device *dev)
{
	DFX_board_t *bp = netdev_priv(dev);
	dma_addr_t dma_addr;
	unsigned long flags;
	u8 prod, next;
	PI_XMT_DESCR *descr;

	netif_stop_queue(dev);
	spin_lock_irqsave(&bp->lock, flags);

	if (!IN_RANGE(skb->len, FDDI_K_LLC_ZLEN, FDDI_K_LLC_LEN)) {
		bp->xmt_length_errors++;
		goto drop;
	}
	if (bp->link_available == PI_K_FALSE) {
		if (dfx_hw_adap_state_rd(bp) != PI_STATE_K_LINK_AVAIL)
			goto drop;
		bp->link_available = PI_K_TRUE;
	}

	prod = bp->rcv_xmt_reg.index.xmt_prod;
	next = (u8)(prod + 1);
	if (next == bp->rcv_xmt_reg.index.xmt_comp) {
		/* The interrupt completion path will wake the queue. No DMA mapping,
		 * header correction, PRH push or descriptor write has happened.
		 */
		spin_unlock_irqrestore(&bp->lock, flags);
		return NETDEV_TX_BUSY;
	}

	/* PDQ uses one contiguous buffer and prepends three PRH bytes. Do not
	 * rely on every caller providing a linear, writable skb with headroom.
	 * These skb helpers use atomic allocation and are safe under this lock.
	 */
	if (skb_linearize(skb) || skb_cow_head(skb, 3) ||
	    defpa_prepare_arp(skb))
		goto drop;
	skb_push(skb, 3);
	skb->data[0] = DFX_PRH0_BYTE;
	skb->data[1] = DFX_PRH1_BYTE;
	skb->data[2] = DFX_PRH2_BYTE;
	dma_addr = dma_map_single(bp->bus_dev, skb->data, skb->len,
				  DMA_TO_DEVICE);
	if (dma_mapping_error(bp->bus_dev, dma_addr)) {
		skb_pull(skb, 3);
		goto drop;
	}
	/* Descriptor addresses are 32-bit. Reject an unexpected wider mapping
	 * instead of silently truncating it; a failed map must not be unmapped.
	 */
	if (upper_32_bits(dma_addr)) {
		dma_unmap_single(bp->bus_dev, dma_addr, skb->len, DMA_TO_DEVICE);
		skb_pull(skb, 3);
		goto drop;
	}

	descr = &bp->descr_block_virt->xmt_data[prod];
	descr->long_0 = PI_XMT_DESCR_M_SOP | PI_XMT_DESCR_M_EOP |
		(skb->len << PI_XMT_DESCR_V_SEG_LEN);
	descr->long_1 = (u32)dma_addr;
	bp->xmt_drv_descr_blk[prod].p_skb = skb;
	bp->rcv_xmt_reg.index.xmt_prod = next;
	dma_wmb();
	dfx_port_write_long(bp, PI_PDQ_K_REG_TYPE_2_PROD,
			    bp->rcv_xmt_reg.lword);
	/* Stop proactively when the last free descriptor was consumed. */
	if ((u8)(next + 1) != bp->rcv_xmt_reg.index.xmt_comp)
		netif_wake_queue(dev);
	spin_unlock_irqrestore(&bp->lock, flags);
	return NETDEV_TX_OK;

drop:
	bp->xmt_discards++;
	netif_wake_queue(dev);
	spin_unlock_irqrestore(&bp->lock, flags);
	dev_kfree_skb_any(skb);
	return NETDEV_TX_OK;
}
