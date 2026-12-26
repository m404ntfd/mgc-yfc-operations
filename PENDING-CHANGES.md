# Pending changes since v0.92.0

Published v0.92.0 from a57e2f9. All release checks passed including the populated v0.91.0 upgrade, backup and rollback. See RELEASE-NOTES.md.

## Print Shop website

Website version 7 is live on yfcprintshop.coastyfc.com. The public storefront offers shirt customization and quote inquiries while the catalog is empty. Desktop and phone checks passed with simulated catalog responses and submissions blocked.

## Follow-up

Verify the upgraded Operations server exposes the public store endpoint, then confirm prices and contents in OFFICE before publishing any products. No live listings were available for price verification at launch.

## OFFICE - Application manuals (unpublished)

- System > Application manuals and settings search open eight guides for OFFICE, DESK, STORE OPS, Print Shop Order Manager, Operations Server, Remote Manager, Computer Setup & Registration and Customer Display. Each guide has a one-page PDF download and an email draft containing the instructions.
- OFFICE bundles the suite version and latest release highlights with the guides. The release workflow checks the manual review version. Previously downloaded PDFs and sent emails are snapshots.
- Verified all eight PDF downloads and extracted text, email draft contents without sending, settings search, phone width, navigation across 20 themes/modes and the updater size limit.

## v0.93.0 release validation

- Owner authorized unsigned distribution for v0.93.0 only, conditional on all required checks passing. Windows protection remains enabled.
- Align Remote Manager version with the suite release so the existing no-repeat updater check remains effective. Static manuals are available to signed-in OFFICE users without granting access to operational settings; report-only regression coverage now verifies this distinction. Full CI rerun required.

- Hardened checkout choice editor form binding and choice ID generation; added browser diagnostics and a saved-preset assertion. The earlier CI checkout failure is not considered resolved until the new run passes.
