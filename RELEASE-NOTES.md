# CoastYouth Retail Checkout and Customer Display — v0.86.0

DESK now supports partial cash and store-credit payments, with each applied payment and the remaining balance shown to the cashier and customer. Store-credit accounts are selected in a searchable popup, with Okay, Cancel, and Change controls. Searches include account, customer, and employee names.

The customer touchscreen can answer the round-up question directly. Payment screens default to cash totals and display any configured cash rounding. Completed transactions show larger change due. Both receipt and customer views show the subtotal before discounts and taxes, a total-discount line, and item savings including allocated transaction discounts. The top-right Reservations link is now Store Ops.

## Payment preservation

Applied payments are recorded atomically and protected against duplicate retries. Partial payments survive reopening and interrupted connections. Partly paid transactions cannot be discarded or silently voided at end of day; they remain available to finish. Store-credit debits, refunds, cash drawer totals, shift reports, training transactions, and inventory reservations are covered by isolated regression tests. Card payments remain disabled.

## Installation

Update the actual Operations server to **0.86.0**, then fully close and reopen DESK and its customer display. Refresh browser pages. Computers already running DESK **1.28.0**, OFFICE **1.24.0**, and STORE OPS **1.11.0** do not need their desktop launchers reinstalled for these server-delivered changes. The all-in-one installer bundles the current application installers.

## Validation and existing data

Checkout accounting and browser tests cover partial payments, multiple credit accounts, refunds, connection interruption recovery, customer round-up choices, discount displays, and desktop layouts. Upgrade checks use an isolated populated database and verify existing records and attachments, open time punches and breaks, backup, repeated startup, and rollback. Installer tests also check that reinstalling preserves existing data and configuration files.

The update adds payment storage without replacing existing sales, accounts, reports, receipts, timecards, reservations, registrations, or settings. Publishing does not install the update on the live server.

Microsoft publisher signing remains pending; this version follows the owner's authorization to publish unsigned without disabling Windows protection.
