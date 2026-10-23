# SPDX-License-Identifier: GPL-2.0-only
ifneq ($(KERNELRELEASE),)
obj-m += defpa_external.o
defpa_external-y := src/driver.o src/fddi_core.o
ccflags-y += -I$(src)/include
$(src)/.defpa-build/defxx.c: $(src)/vendor/defxx.c $(src)/vendor/defxx.h \
		$(src)/vendor/manifest.json $(src)/patches/defxx-safety.patch \
		$(src)/tools/prepare_driver.py $(src)/tools/verify_vendor.py
	python3 "$(src)/tools/prepare_driver.py"
$(obj)/src/driver.o: $(src)/.defpa-build/defxx.c
clean-files += .defpa-build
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
	$(CC) -std=c99 -Wall -Wextra -Werror tests/tx_test.c -o build-results/tx_test
	./build-results/tx_test
endif
