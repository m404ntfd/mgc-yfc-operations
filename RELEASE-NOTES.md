# CoastYouth Retail Confirmations and Staff Access — v0.80.0

Pickup and delivery confirmations now cover manually added appointments as well as approved online requests. This release also includes the pending clock-in requirements, mobile PIN keypad improvements, and scheduling time controls.

## Appointment confirmation texts

- With automatic appointment confirmations enabled in OFFICE, the first scheduling of a reservation queues one confirmation containing the date, time window, and full address.
- Later saves, status changes, server restarts, or changes to message wording do not send another automatic confirmation. Failed or uncertain attempts require a reviewed manual resend.
- Staff with permission to create appointments or approve requests can use **Resend confirmation** on a scheduled appointment. They review the recipient and message before sending; a queued message cannot be duplicated.
- Existing confirmation wording is retained. Any missing date, time, or address information is appended, and OFFICE previews show the complete message.
- Past appointments are not texted retroactively. If a queued confirmation's schedule, address, or phone changes, staff must review and resend it.

## Staff access and mobile sign-in

- DESK and STORE OPS require employees to clock in unless their permissions allow use of that application without clocking in. Clocking in remains an explicit action and keeps existing location requirements.
- Users with OFFICE access can sign in to OFFICE at any time on any installed device, without clocking in.
- Mobile PIN entry uses the on-screen number buttons without opening the device keyboard. Username/password entry continues to support the normal keyboard.
- Existing drafts and sales remain in place when the clock-in prompt appears.

## Scheduling

- Start and end time controls offer minute choices of **00, 15, 30, and 45**.
- Staff can also type the date, hour, and exact minutes. Typed entries and the picker remain synchronized.
- Existing shift times, including times between quarter hours, are preserved.

## Installation and data preservation

Operations Server / Server Admin / Computer Setup: **0.80.0**. The all-in-one includes DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0**. Desktop launcher versions are unchanged because these updates are supplied by the Operations server.

Update the actual Operations server in its existing installation and data folders, then fully close and reopen DESK, OFFICE, and STORE OPS. Clients already running the listed desktop versions do not need a separate launcher reinstall for these changes. Publishing does not install or restart the live server.

The upgrade adds confirmation-tracking metadata without replacing existing operational records. Sales, reports, timecards, open punches and breaks, reservations, attachments, receipts, allocations, employee identities, permissions, terminal registrations, texting credentials, and message history are retained.

Verification includes populated upgrades, backup, repeated startup, and rollback, with no real customer texts used in testing.

The customer survey remains an unpublished preview. Onboarding remains separate, and Clover card payments remain disabled.

This release continues the authorized unsigned approach while Microsoft publisher signing is pending. The version-specific exception is limited to v0.80.0; Windows protection settings remain enabled.
