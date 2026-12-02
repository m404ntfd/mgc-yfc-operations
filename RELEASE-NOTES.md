# CoastYouth Retail Receipt Accounting — v0.72.0

Receipt uploads now require the full receipt amount, including tax. Multiple Categories is always the first category choice. New totals appear in receipt history, the OFFICE receipt list, CSV exports and printed lists. Existing receipts retain their original files and information; totals that were never recorded display as Not recorded.

- Administrators and users with View all users' receipts permission can choose Allocate categories beside View on a Multiple Categories receipt. The original receipt opens alongside editable category line items.
- Each line accepts an amount before tax and defaults to Add tax checked. The editable receipt tax rate starts at 7.000%. Each line displays its total including tax, with tax rounded to cents per line.
- The allocation window shows the receipt total, allocated amount and amount left to allocate. Partial allocations can be saved; allocations exceeding the original receipt total are rejected. Original totals and attachments are unchanged.
- Allocation revisions retain an audit history. Permission checks, concurrent-edit protection and safe retries prevent unauthorized edits, lost changes and duplicate saves.
- Receipt category settings now keep Save changes and Discard changes above the category list. The status clearly identifies unsaved changes, successful saves and failures. Saving or discarding clears the navigation warning; failed saves retain entered categories.
- Desktop and mobile layouts keep the controls usable and follow the selected application theme.

## Installation

Operations Server / Server Admin / Computer Setup: **0.72.0**. The all-in-one download includes compatible DESK **1.27.0**, OFFICE **1.23.0** and STORE OPS **1.10.0** installers. Their native desktop versions are unchanged because these receipt changes are supplied by the server.

Update the actual Operations server first using its existing installation and data folders. Reopen OFFICE and STORE OPS afterward to load the updated receipt screens. Computers already running the desktop versions listed above do not need a separate desktop reinstall for these screens.

Publication does not install or restart the live server. The update adds receipt amount and allocation tables without replacing existing receipts, sales, reports, timecards, open punches or breaks, reservations, attachments, employee records or terminal registrations. The unfinished onboarding journey remains in its separate preview.

## Verification

Release checks cover required totals, exact currency calculations, default tax and tax-free lines, partial allocations, safe retries, concurrent edits, permission revocation, accounting exports, Save/Discard navigation, desktop/mobile layouts and Windows installation. A populated 0.71.0 to 0.72.0 upgrade checks original rows and attachments, backup, repeated startup and rollback. Allocation tests also verify that saved revision history survives a full backup.

Microsoft publisher signing remains pending. This release continues the owner's authorization to publish without signing; Windows protection settings should remain enabled.
