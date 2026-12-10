# CoastYouth Retail Checkout, Surveys and Calendar — v0.85.0

This release adds product color-tag selection, full-screen DESK and STORE OPS windows, individual survey results in OFFICE, and controls for blocking online pickup dates.

## Checkout and desktop applications

- OFFICE product settings can enable color tags per item. DESK shows color-matched tag buttons with readable discount labels above the unit-price keypad. Existing products remain unchanged until enabled.
- DESK and STORE OPS use the entire desktop display without a title bar or taskbar. Exit through the application's buttons. DESK retains its exit-password and unfinished-sale safeguards; STORE OPS confirms exit and protects unsaved work. Recovery screens also provide an exit control.
- OFFICE retains its maximized desktop layout.

## Customer surveys

- OFFICE → Reports → Customer feedback → Customer surveys lists individual responses for authorized users.
- Filter by date, pickup/delivery, or customer/reference. Open a result to see recorded customer details, assigned drivers, answers, comments, and email status.
- The dedicated View customer surveys permission controls access. Viewing results does not send or resend emails. Mail accepted by Gmail does not guarantee delivery to the recipient's inbox.

## Online pickup calendar

- In STORE OPS, users with request-review permission can select Block out dates in the requests area, add a date or range, and remove a block later.
- The shared public pickup-request calendar disables blocked dates. The server also checks all selected dates when a new online pickup request is submitted, including if availability changes while the customer fills out the form.
- Existing reservations, staff-created appointments, and historical requests are retained. No holiday dates are preconfigured by this update.
- The public website calendar update is deployed separately; install this Operations server update to activate its blockout controls.

## Installation

Operations Server / Server Admin / Computer Setup: **0.85.0**. DESK **1.28.0**, OFFICE **1.24.0**, STORE OPS **1.11.0**.

Update the actual Operations server first, then update desktop applications with the all-in-one installer or their app updater. Fully close and reopen the apps. Refresh browser/mobile pages; mobile devices do not need a Windows installer. Publication does not restart or upgrade the live server automatically.

## Preservation and validation

The blocked-date table is additive. Existing sales, receipts, reports, timecards, punches, open breaks, reservations, photos, accounts, permissions, registrations, notification history, and encrypted settings are retained. An isolated populated upgrade from v0.84.0 checks backup, repeated startup, and rollback; the release pipeline also tests an older populated baseline and installation over existing data.

Focused checks cover pricing, readable color buttons, native exit protection, survey access controls, blocked-date permissions, stale edits, all preferred dates, and desktop/mobile layouts. Test data and simulated notifications are isolated from production.

Microsoft publisher signing remains pending. This release follows the owner's authorization to publish unsigned; Windows protection is not disabled. Clover card payments remain disabled.
