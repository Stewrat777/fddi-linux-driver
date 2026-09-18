#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Read-only inventory: does not load drivers, change networking or touch GBR.
set -u
printf '\n== OS and kernel ==\n'
cat /etc/os-release
uname -r
printf '\n== Installed kernel packages ==\n'
rpm -q kernel-core kernel-devel kernel-modules kernel-modules-extra 2>&1 || true
printf '\n== FDDI configuration ==\n'
grep -E 'CONFIG_(FDDI|DEFXX|PCI|X86_64|HAS_IOPORT)(=| )' "/boot/config-$(uname -r)" || true
printf '\n== DEC FDDI PCI functions (1011:000f) ==\n'
lspci -nnk -d 1011:000f
printf '\n== Available driver metadata ==\n'
modinfo defxx 2>&1 || true
modinfo defpa_external 2>&1 || true
printf '\n== Secure Boot ==\n'
if command -v mokutil >/dev/null; then mokutil --sb-state; fi
printf '\n== Network device identity ==\n'
for path in /sys/class/net/*; do
    printf '%s: type=' "${path##*/}"
    cat "$path/type"
    readlink -f "$path/device" || true
    readlink -f "$path/device/driver/module" || true
done
