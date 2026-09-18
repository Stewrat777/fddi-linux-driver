# SPDX-License-Identifier: GPL-2.0-only
ifneq ($(KERNELRELEASE),)
obj-m += defpa_external.o
defpa_external-y := src/driver.o src/fddi_core.o
ccflags-y += -I$(src)/include
else
KDIR ?= /lib/modules/$(shell uname -r)/build
PYTHON ?= python3
.PHONY: all clean verify test
all: verify
	$(MAKE) -C "$(KDIR)" M="$(CURDIR)" modules
clean:
	$(MAKE) -C "$(KDIR)" M="$(CURDIR)" clean
verify:
	$(PYTHON) tools/verify_vendor.py
test: verify
	$(PYTHON) -m unittest discover -s tests -v
	mkdir -p build-results
	$(CC) -std=c99 -Wall -Wextra -Werror tests/arp_compat_test.c -o build-results/arp_compat_test
	./build-results/arp_compat_test
endif
