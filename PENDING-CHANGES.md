# Pending changes since v0.91.0

Published v0.91.0 from 54d489d. All release checks passed including the populated v0.90.0 upgrade, backup and rollback. See RELEASE-NOTES.md.

## Print Shop website

Website version 7 is live on yfcprintshop.coastyfc.com. The public storefront offers shirt customization and quote inquiries while the catalog is empty. Desktop and phone checks passed with simulated catalog responses and submissions blocked.

## Follow-up

Verify the upgraded Operations server exposes the public store endpoint, then confirm prices and contents in OFFICE before publishing any products. No live listings were available for price verification at launch.

## OFFICE and Operations Server - Print Shop ZIP tools

- Import ZIP files up to 256 MB in 3 MB parts with upload progress. The expanded ZIP and combined catalog media are each limited to 256 MB. Individual files remain limited to 8 MB. Temporary uploads expire after 15 minutes of inactivity or are removed after import.
- Verified an exact 256 MB ZIP in OFFICE with 32 hidden drafts and private files, rejection one byte over, incomplete and out-of-order uploads, duplicate confirmation, and no public catalog change. Existing catalog, storefront and updater compatibility tests passed.
