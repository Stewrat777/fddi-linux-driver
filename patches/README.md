# Reviewed generated-source patch

`defxx-safety.patch` is derived from Linux v6.12 `drivers/net/fddi/defxx.c`.
The original copyright and GPL notices remain in the generated file; the
patch follows the original GPL terms. See vendor/COPYING and the manifest.

`tools/prepare_driver.py` verifies vendor hashes, applies this patch using
`git apply --whitespace=error` in a temporary directory, and atomically
publishes `.defpa-build/defxx.c`. Incompatible input fails the build. Generated
files are ignored and excluded from source transfer archives. No vendor file
is edited. The header include adjustment accommodates the generated layout.

See docs/SOURCE_AUDIT.md for the functional changes and their limits. TX is
replaced separately in src/tx.h. Do not claim hardware validation from the
portable tests or compilation. Regenerate and review this patch deliberately
if the pinned upstream source changes.
