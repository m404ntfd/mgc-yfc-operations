# CoastYouth Retail Color Tag Layout — v0.85.1

Color-discount buttons in DESK now wrap into visible rows without a separate scrollbar inside the color choices. The unit-price keypad is wider on desktop so the usual color choices fit across it, while smaller screens retain a responsive layout.

This is a layout-only fix. Tag colors, discounts, product prices, checkout behavior, permissions, and existing data are unchanged. It includes all updates previously released in v0.85.0.

## Installation

Update the actual Operations server to **0.85.1**, then fully close and reopen DESK. Refresh browser/mobile pages. Computers already running DESK **1.28.0**, OFFICE **1.24.0**, and STORE OPS **1.11.0** do not need their desktop launchers reinstalled for this layout fix. The all-in-one installer bundles these current application installers.

## Validation and preservation

The color-tag desktop/mobile walkthrough passed, including readable colors across all themes, keyboard and touch input, fixed-price and weighed products, cancellation, and stale-price protection. Upgrade checks use isolated populated data and verify existing rows, attachments, open time punches and breaks, backup, repeated startup, and rollback.

No database migration is introduced by this fix. Existing sales, reports, receipts, timecards, reservations, accounts, registrations, and settings are preserved. Publishing does not install an update on the live server.

Microsoft publisher signing remains pending; this version follows the owner's authorization to publish unsigned without disabling Windows protection. Clover card payments remain disabled.
