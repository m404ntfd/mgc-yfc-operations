# Pending changes since v0.93.0

Published v0.93.0 from ce30827; all required release jobs passed.

## DESK - Clover pilot (v0.94.0)

- Retain the existing administrator-only network check and add local-only sample payment practice on a configured native register.
- Simulate approved, declined, canceled and interrupted outcomes; require simulated status check before retry. No live payment or sale writes. Real authorization remains disabled.
- Target POS 1 for physical testing after release, with recoverable backup and safe server handoff. Full release validation required. Owner authorized unsigned v0.94.0 only.

## Existing follow-up

Verify Print Shop public endpoint and confirm draft product prices and contents before publishing listings.

- Corrected stale DESK v1.29.0 references in the all-in-one installer to v1.30.0 and added a version-consistency check. Run #263 passed five required jobs; the corrected build requires fresh validation.
