# CoastYouth Retail OFFICE Settings & Receipt Management — v0.76.0

OFFICE employee and role settings use the current OFFICE theme. The obsolete embedded Operations security page route has been removed. Cards, settings search, and employee shortcuts open the same native OFFICE editors, with the existing Save/Discard controls and permissions.

## Receipt management

- Authorized staff now see **Manage** beside **View** on every submitted receipt, including receipts originally uploaded under a single category.
- The popup shows the original receipt above the category editor. Use Zoom in, Zoom out, Fit receipt, or drag the preview to inspect it. PDF pages remain available, and Save copy and Print receipt keep the original attachment.
- Add or remove category/code line items below, enter pre-tax amounts, and choose whether each line needs tax. New lines include tax by default at the existing editable 7.000% default rate.
- Totals show the amount allocated and what remains. Over-allocation is rejected; partial allocations can be saved. Save remains visible while scrolling through lines.
- For an older receipt with no recorded total, enter the printed total explicitly. It is recorded only with a successful allocation save and an audit entry. Existing recorded totals and original receipt categories/files are retained.
- Allocation revisions, permission checks, unsaved-change warnings, retry protection and concurrent-edit checks remain in place.

## Installation

Operations Server / Server Admin / Computer Setup: **0.76.0**. The all-in-one includes DESK **1.27.0**, OFFICE **1.23.0** and STORE OPS **1.10.0**. Their native desktop versions are unchanged because the Operations server supplies these settings and receipt screens.

**Update the actual Operations server to 0.76.0**, keeping its existing installation and data folders, then fully close and reopen OFFICE. Updating only the OFFICE desktop launcher does not update these server-supplied pages. Computers already running the listed desktop versions do not need a separate desktop reinstall for these changes.

Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipts, allocations, employee identifiers, roles, permissions, terminal registrations and texting history are preserved. No schema migration or automatic rewrite of old receipt totals is introduced. Onboarding remains separate and Clover card payments remain disabled. Publishing does not install or restart the live server.

## Verification

Release checks cover packaged employee/role navigation, desktop/mobile themes, authorized receipt saves and original downloads/printing, and a populated v0.75.1 upgrade with backup, repeated startup and rollback. Windows installer checks verify that upgrading retains customer files. Checks use isolated sample data and do not send live texts.

This release continues the previously authorized unsigned release approach while Microsoft publisher signing is pending. The exception applies only to v0.76.0. Windows protection settings should remain enabled.
