/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef DEFPA_ARP_COMPAT_H
#define DEFPA_ARP_COMPAT_H

/* Byte-based access is deliberate: FDDI's 21-byte header leaves ARP unaligned.
 * A complete Ethernet-address/IPv4 ARP payload is 28 bytes.
 */
#define DEFPA_ARP_FRAME_LEN 49

static inline int defpa_arp_needs_fix(const unsigned char *p, unsigned int len)
{
	return len >= DEFPA_ARP_FRAME_LEN &&
		(p[0] & 0xf0) == 0x50 && /* asynchronous LLC */
		p[13] == 0xaa && p[14] == 0xaa && p[15] == 0x03 &&
		p[16] == 0 && p[17] == 0 && p[18] == 0 && /* SNAP OUI */
		p[19] == 0x08 && p[20] == 0x06 && /* ARP EtherType */
		p[21] == 0x03 && p[22] == 0x06 && /* ARPHRD_FDDI (774) */
		p[23] == 0x08 && p[24] == 0 && /* IPv4 protocol */
		p[25] == 6 && p[26] == 4 && /* MAC/IP address lengths */
		p[27] == 0 && (p[28] == 1 || p[28] == 2);
}

static inline int defpa_fix_arp(unsigned char *p, unsigned int len)
{
	if (!defpa_arp_needs_fix(p, len))
		return 0;
	p[21] = 0;
	p[22] = 1; /* RFC 1390 hardware type; all other bytes preserved */
	return 1;
}

#endif
