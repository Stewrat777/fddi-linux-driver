/* SPDX-License-Identifier: GPL-2.0-only */
/* Execute the actual replacement TX function with mocked kernel/hardware
 * primitives. This verifies branch ownership and descriptor publication,
 * not real skb allocation, DMA, interrupt concurrency or card behavior.
 */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t dma_addr_t;
typedef int netdev_tx_t;
#define NETDEV_TX_OK 0
#define NETDEV_TX_BUSY 1
#define PI_K_FALSE 0
#define PI_K_TRUE 1
#define PI_STATE_K_LINK_AVAIL 1
#define FDDI_K_LLC_ZLEN 13
#define FDDI_K_LLC_LEN 4491
#define DFX_PRH0_BYTE 0x20
#define DFX_PRH1_BYTE 0x38
#define DFX_PRH2_BYTE 0
#define PI_XMT_DESCR_M_SOP 0x80000000U
#define PI_XMT_DESCR_M_EOP 0x40000000U
#define PI_XMT_DESCR_V_SEG_LEN 16
#define PI_PDQ_K_REG_TYPE_2_PROD 0x2c
#define DMA_TO_DEVICE 1
#define IN_RANGE(v, lo, hi) ((v) >= (lo) && (v) <= (hi))
#define upper_32_bits(v) ((u32)((v) >> 32))
struct sk_buff { unsigned char *data; unsigned int len; };
typedef struct { u32 long_0, long_1; } PI_XMT_DESCR;
typedef struct {
	int lock, link_available, xmt_length_errors, xmt_discards;
	void *bus_dev;
	struct { PI_XMT_DESCR xmt_data[256]; } *descr_block_virt;
	union {
		u32 lword;
		struct { u8 xmt_prod, xmt_comp, unused[2]; } index;
	} rcv_xmt_reg;
	struct { struct sk_buff *p_skb; } xmt_drv_descr_blk[256];
} DFX_board_t;
struct net_device { DFX_board_t *priv; int stopped; };

static int lock_held, hw_link, map_fails, linear_fails, cow_fails, arp_fails;
static int mapped, unmapped, freed, published, barrier, prepared;
static dma_addr_t address;
static unsigned int map_len, unmap_len;
static unsigned char *map_data;
#define netdev_priv(dev) ((dev)->priv)
#define netif_stop_queue(dev) ((dev)->stopped = 1)
#define netif_wake_queue(dev) ((dev)->stopped = 0)
#define spin_lock_irqsave(lock, flags) \
	do { (void)(lock); (flags) = 0; assert(!lock_held); lock_held = 1; } while (0)
#define spin_unlock_irqrestore(lock, flags) \
	do { (void)(lock); (void)(flags); assert(lock_held); lock_held = 0; } while (0)
static int dfx_hw_adap_state_rd(DFX_board_t *bp)
{ (void)bp; return hw_link; }
static int skb_linearize(struct sk_buff *skb)
{ (void)skb; return linear_fails; }
static int skb_cow_head(struct sk_buff *skb, unsigned int room)
{ (void)skb; assert(room == 3); return cow_fails; }
static int defpa_prepare_arp(struct sk_buff *skb)
{ (void)skb; prepared++; return arp_fails; }
static void skb_push(struct sk_buff *skb, unsigned int n)
{ skb->data -= n; skb->len += n; }
static void skb_pull(struct sk_buff *skb, unsigned int n)
{ skb->data += n; skb->len -= n; }
static dma_addr_t dma_map_single(void *dev, void *data, unsigned int len, int direction)
{
	(void)dev; assert(lock_held && direction == DMA_TO_DEVICE);
	mapped++; map_len = len; map_data = data; return address;
}
static int dma_mapping_error(void *dev, dma_addr_t addr)
{ (void)dev; assert(addr == address); return map_fails; }
static void dma_unmap_single(void *dev, dma_addr_t addr, unsigned int len, int direction)
{
	(void)dev; assert(addr == address && direction == DMA_TO_DEVICE);
	unmapped++; unmap_len = len;
}
static void dev_kfree_skb_any(struct sk_buff *skb)
{ (void)skb; assert(!lock_held); freed++; }
static void dma_wmb(void)
{ assert(lock_held); barrier++; }
static void dfx_port_write_long(DFX_board_t *bp, int reg, u32 val)
{
	assert(lock_held && barrier == 1 && reg == PI_PDQ_K_REG_TYPE_2_PROD);
	assert(val == bp->rcv_xmt_reg.lword); published++;
}

#include "../src/tx.h"

static DFX_board_t bp;
static struct net_device dev;
static struct sk_buff skb;
static unsigned char packet[4500], original[sizeof(packet)];
static PI_XMT_DESCR saved[256];
static void reset(void)
{
	memset(&bp, 0, sizeof(bp));
	/* Use an independent descriptor array: no actual kernel memory layout. */
	static struct { PI_XMT_DESCR xmt_data[256]; } descriptors;
	memset(&descriptors, 0xa5, sizeof(descriptors));
	bp.descr_block_virt = (void *)&descriptors;
	memcpy(saved, descriptors.xmt_data, sizeof(saved));
	bp.link_available = 1;
	dev.priv = &bp; dev.stopped = 0;
	memset(packet, 0xab, sizeof(packet)); memcpy(original, packet, sizeof(packet));
	skb.data = packet + 3; skb.len = 49;
	lock_held = hw_link = map_fails = linear_fails = cow_fails = arp_fails = 0;
	mapped = unmapped = freed = published = barrier = prepared = 0;
	address = 0x123400; map_len = unmap_len = 0; map_data = NULL;
}

int main(void)
{
	int i;
	/* Full ring: retry owns the untouched packet; never map or publish it. */
	reset(); bp.rcv_xmt_reg.index.xmt_comp = 1;
	assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_BUSY);
	assert(!mapped && !unmapped && !freed && !published && !prepared);
	assert(dev.stopped && !lock_held && skb.len == 49 && skb.data == packet + 3);
	assert(!memcmp(packet, original, sizeof(packet)));
	assert(!memcmp(saved, bp.descr_block_virt->xmt_data, sizeof(saved)));

	/* Failed mapping is consumed as a drop, without leaving TX stopped. */
	reset(); map_fails = 1;
	assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_OK);
	assert(mapped == 1 && !unmapped && freed == 1 && !published);
	assert(!dev.stopped && !lock_held && bp.xmt_discards == 1);
	assert(skb.len == 49 && skb.data == packet + 3);
	assert(!bp.rcv_xmt_reg.index.xmt_prod);
	assert(!memcmp(saved, bp.descr_block_virt->xmt_data, sizeof(saved)));

	/* A successfully mapped but unrepresentable DMA address is released. */
	reset(); address = UINT64_C(1) << 32;
	assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_OK);
	assert(mapped == 1 && unmapped == 1 && freed == 1 && !published);
	assert(map_len == 52 && unmap_len == map_len && !dev.stopped);

	for (i = 0; i < 3; i++) {
		reset(); linear_fails = i == 0; cow_fails = i == 1; arp_fails = i == 2;
		assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_OK);
		assert(freed == 1 && !mapped && !published && !dev.stopped && !lock_held);
	}
	reset(); bp.link_available = 0;
	assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_OK);
	assert(freed == 1 && !mapped && !dev.stopped);
	for (i = 0; i < 2; i++) {
		reset(); skb.len = i ? FDDI_K_LLC_LEN + 1 : FDDI_K_LLC_ZLEN - 1;
		assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_OK);
		assert(bp.xmt_length_errors == 1 && freed == 1 && !mapped && !dev.stopped);
	}

	/* Success, including valid DMA address zero and producer wraparound. */
	for (i = 0; i < 2; i++) {
		reset(); bp.link_available = 0; hw_link = PI_STATE_K_LINK_AVAIL;
		bp.rcv_xmt_reg.index.xmt_prod = i ? 255 : 0;
		bp.rcv_xmt_reg.index.xmt_comp = 200; if (i) address = 0;
		assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_OK);
		assert(mapped == 1 && !unmapped && !freed && published == 1 && !lock_held);
		assert(skb.len == 52 && map_len == 52 && map_data == packet);
		assert(packet[0] == 0x20 && packet[1] == 0x38 && packet[2] == 0);
		assert(!memcmp(packet + 3, original + 3, sizeof(packet) - 3));
		assert(bp.rcv_xmt_reg.index.xmt_prod == (i ? 0 : 1));
		assert(bp.xmt_drv_descr_blk[i ? 255 : 0].p_skb == &skb);
		assert(bp.descr_block_virt->xmt_data[i ? 255 : 0].long_1 == (u32)address);
		assert(bp.descr_block_virt->xmt_data[i ? 255 : 0].long_0 ==
		       (PI_XMT_DESCR_M_SOP | PI_XMT_DESCR_M_EOP | (52U << 16)));
		assert(!dev.stopped && bp.link_available);
	}
	reset(); bp.rcv_xmt_reg.index.xmt_comp = 2;
	assert(defpa_start_xmit(&skb, &dev) == NETDEV_TX_OK);
	assert(dev.stopped && published == 1); /* Last free slot consumed. */
	puts("PASS: actual TX function: full-ring ownership, DMA failures, packet preparation, descriptor publication and wraparound (mocked primitives).");
	return 0;
}
