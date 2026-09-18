/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../src/arp_compat.h"

static const unsigned char request[DEFPA_ARP_FRAME_LEN] = {
	0x54, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
	0x08, 0, 0x2b, 1, 2, 3,
	0xaa, 0xaa, 3, 0, 0, 0, 0x08, 0x06,
	0x03, 0x06, 0x08, 0, 6, 4, 0, 1,
	0x08, 0, 0x2b, 1, 2, 3, 192, 0, 2, 1,
	0, 0, 0, 0, 0, 0, 192, 0, 2, 2
};

int main(void)
{
	unsigned char frame[DEFPA_ARP_FRAME_LEN + 8], expected[sizeof(frame)];
	unsigned int i;
	const unsigned int reject_offsets[] = {0, 13, 14, 15, 16, 17, 18, 19,
		20, 21, 22, 23, 24, 25, 26, 27, 28};

	/* Both requests and replies: exactly two bytes may change, including
	 * with trailing padding. A second call must be a no-op.
	 */
	for (i = 1; i <= 2; i++) {
		memset(frame, 0xcc, sizeof(frame));
		memcpy(frame, request, sizeof(request));
		frame[28] = (unsigned char)i;
		memcpy(expected, frame, sizeof(frame));
		expected[21] = 0;
		expected[22] = 1;
		assert(defpa_fix_arp(frame, sizeof(frame)) == 1);
		assert(memcmp(frame, expected, sizeof(frame)) == 0);
		assert(defpa_fix_arp(frame, sizeof(frame)) == 0);
	}
	/* Every short length, including zero, is rejected without modification. */
	for (i = 0; i < sizeof(request); i++) {
		memcpy(frame, request, sizeof(request));
		assert(defpa_fix_arp(frame, i) == 0);
		assert(memcmp(frame, request, sizeof(request)) == 0);
	}
	/* Non-ARP, non-SNAP, wrong lengths, existing valid hardware types,
	 * and unsupported operations must not be rewritten.
	 */
	for (i = 0; i < sizeof(reject_offsets) / sizeof(reject_offsets[0]); i++) {
		memcpy(frame, request, sizeof(request));
		frame[reject_offsets[i]] ^= 0x80;
		memcpy(expected, frame, sizeof(request));
		assert(defpa_fix_arp(frame, sizeof(request)) == 0);
		assert(memcmp(frame, expected, sizeof(request)) == 0);
	}
	puts("PASS: ARP request/reply normalization, byte preservation, idempotence, short frames and nonmatching frames.");
	return 0;
}
