/* SPDX-License-Identifier: GPL-2.0-only */
/* Execute the actual patched dfx_close with mocked hardware/IRQ callbacks. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define PI_PDQ_K_REG_HOST_INT_ENB 1
#define PI_HOST_INT_K_DISABLE_ALL_INTS 0
#define PI_PDATA_A_RESET_M_SKIP_ST 2
#define DFX_K_SUCCESS 0
#define DBG_printk(...) ((void)0)
typedef struct { unsigned int words[16]; } PI_CONSUMER_BLOCK;
typedef struct {
 void *bus_dev;
 struct { unsigned int lword; } cmd_req_reg, cmd_rsp_reg, rcv_xmt_reg;
 PI_CONSUMER_BLOCK *cons_block_virt;
} DFX_board_t;
struct net_device { DFX_board_t *bp; int irq; const char *name; };
static int tx_disabled, irq_registered, interrupts_enabled, bus_enabled;
static int bus_master, reset_result, errors, tx_flushed, rx_flushed;
static void *netdev_priv(struct net_device *dev) { return dev->bp; }
static void netif_tx_disable(struct net_device *dev) { (void)dev; tx_disabled=1; }
static void dfx_port_write_long(DFX_board_t *bp, int reg, int value) {
 (void)bp; assert(reg==1 && value==0); interrupts_enabled=0;
}
static void free_irq(int irq, struct net_device *dev) {
 (void)irq; (void)dev;
 assert(tx_disabled && !interrupts_enabled && !tx_flushed && !rx_flushed);
 /* Model an in-flight handler that finishes by reenabling its interrupt. */
 interrupts_enabled=1; irq_registered=0;
}
static void dfx_bus_uninit(struct net_device *dev) { (void)dev; bus_enabled=0; }
static int dfx_hw_dma_uninit(DFX_board_t *bp, int type) {
 (void)bp; (void)type; assert(!irq_registered && !interrupts_enabled && !bus_enabled);
 return reset_result;
}
static int dev_is_pci(void *dev) { (void)dev; return 1; }
static void *to_pci_dev(void *dev) { return dev; }
static void pci_clear_master(void *dev) { (void)dev; bus_master=0; }
#define pr_err(...) (++errors)
static void dfx_xmt_flush(DFX_board_t *bp) {
 assert(tx_disabled && !irq_registered && !interrupts_enabled && !bus_enabled && !bus_master);
 assert(bp->rcv_xmt_reg.lword==0x1234); tx_flushed++;
}
static void dfx_rcv_flush(DFX_board_t *bp) {
 unsigned int i;
 assert(tx_flushed==1 && !irq_registered && !bus_master);
 assert(!bp->rcv_xmt_reg.lword && !bp->cmd_req_reg.lword && !bp->cmd_rsp_reg.lword);
 for(i=0;i<16;i++) assert(!bp->cons_block_virt->words[i]);
 rx_flushed++;
}
#include "close.inc"
int main(void) {
 int failure;
 for(failure=0;failure<2;failure++) {
  PI_CONSUMER_BLOCK consumer;
  DFX_board_t bp;
  struct net_device dev={&bp,11,"fddi-test"};
  memset(&bp,0,sizeof(bp)); memset(&consumer,0xff,sizeof(consumer));
  bp.cons_block_virt=&consumer;
  bp.cmd_req_reg.lword=bp.cmd_rsp_reg.lword=bp.rcv_xmt_reg.lword=0x1234;
  tx_disabled=errors=tx_flushed=rx_flushed=0;
  irq_registered=interrupts_enabled=bus_enabled=bus_master=1;
  reset_result=failure;
  assert(dfx_close(&dev)==0);
  assert(tx_flushed==1 && rx_flushed==1 && errors==failure);
 }
 puts("PASS: actual close ordering, IRQ reenabling and reset-timeout paths (mocked).");
 return 0;
}
