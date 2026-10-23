# Secure Boot signing readiness

## Current lab status: 2026-10-23

The user completed enrollment of the local lab certificate and loaded the
separately signed module 0.1.1 with Secure Boot enabled. Enrollment was
verified with mokutil, the boot journal confirms certificate loading, and
runtime module signature acceptance was demonstrated. The checkout build
remains unsigned; the loaded signed copy and protected private key are outside
the repository. Rebuilding does not update or re-sign that separate copy.
See VALIDATION.md for the certificate fingerprint, module hashes and evidence.
No automatic module loading or DKMS signing is configured. Final offline RHEL
trust setup remains unqualified. Ask before further enrollment, module
load/unload, reboot or Secure Boot changes.

The following entries record preparation before enrollment and loading.

## Historical signing-tool readiness

The Rocky lab reports Secure Boot enabled and kernel integrity lockdown.
The checkout defpa_external.ko is unsigned and has never been loaded.
A separately signed lab copy was prepared on 2026-10-22; see below.
The current MOK inventory lists the Rocky root CA; no project key is enrolled.

A disposable signing check succeeded using the exact kernel-devel
`scripts/sign-file`, SHA-256, a temporary RSA-2048 certificate and a copy of
the module. The detached CMS signature was verified with OpenSSL and the
unsigned payload matched the original byte for byte. The temporary key,
certificate and signed copy were removed. No MOK import/enrollment, reboot,
module insertion or Secure Boot changes occurred. This proves signing tools
work; it does not prove the running kernel trusts a project certificate.

Before loading, agree on a protected private-key location and either an
already trusted suitable certificate or a project certificate enrollment
procedure. Enrollment normally needs user interaction and a reboot; request
approval before that work. Keep private keys outside the checkout, archives
and chat. Do not disable Secure Boot to bypass signing.

After an approved certificate/trust setup, sign the final built module using
that exact kernel's sign-file with sha256, inspect `modinfo` signer/hash,
verify enrollment/trust, and ask before loading. Any module rebuild requires
signing again; do not strip or alter it after signing. Runtime acceptance,
DKMS signing and final offline RHEL trust setups remain unvalidated.

## Prepared local identity: 2026-10-22

An RSA-3072 lab key and three-year code-signing certificate have now been
prepared outside the checkout, along with a separately signed module copy.
The private key has mode 0600 in a mode-0700 directory; it is unencrypted.
No private key is in the repository, outputs or transfer archive. See the
2026-10-22 validation entry for fingerprint, hashes and precise trust status.
The certificate is not enrolled and no enrollment request was submitted.

Enrolling this identity would trust other modules signed with the same key.
Obtain explicit approval before mokutil import and reboot. The user must enter
a one-time enrollment password in their own terminal and complete the MOK
console dialog. Do not send or record that password in chat. After reboot,
verify the certificate is enrolled and the running kernel still matches the
signed module; then obtain approval for the initial module load. Keep Ethernet
management available and review NetworkManager ownership before any load/test.

Reference: [Red Hat signing and MOK enrollment procedure](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/managing_monitoring_and_updating_the_kernel/signing-a-kernel-and-modules-for-secure-boot).
