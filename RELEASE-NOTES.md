# CoastYouth Retail STORE OPS Access & Appointment Texts — v0.77.0

STORE OPS now opens to staff PIN sign-in, offers sign-out at the bottom of each signed-in page, and uses OFFICE-configured starting pages and role page access. Dispatch can send a configurable confirmation text once a request is approved and scheduled.

## STORE OPS login and navigation

- Sign in with the existing 4- or 6-digit staff PIN using the touch keypad, or switch to username and password. Existing secure-connection requirements and failed-login limits remain in place.
- A bottom **Sign out** button is available throughout the signed-in application, including the starting-page chooser. Unsaved work prompts before discarding; active saves and uploads must finish first. Signing out does not clock the employee out.
- In OFFICE → Staff → Employee profiles & access → **STORE OPS start**, choose an employee's default page and whether they may choose their starting page.
- In OFFICE → Staff → Roles & permissions, select the **STORE OPS pages** available to each role: Dispatch, Paging, Receipts & Accounting, Dashboard, Employee Home, Communications Hub, and Settings. Existing action permissions still govern what users can do within those pages.
- Existing roles retain their current page access until edited. Administrators retain all pages. An unavailable starting page falls back to an allowed page; users assigned no pages can still sign out.

## Appointment confirmation texts

- In OFFICE → Store Ops Settings → **Dispatch notifications**, review the new **Appointment confirmation** message and enable **Send automatically**. This new switch starts off; existing on-the-way and thank-you settings remain unchanged.
- When staff approve a pending pickup or delivery request and save it as Scheduled or Confirmed with a valid time window, one confirmation is queued through the existing Mobiz connection. Past appointments are not texted by installing or enabling this update.
- Templates support `{customer}`, `{type}`, `{date}`, `{time}`, and `{end_time}`. Dates and times use the appointment's store-local schedule. Store contact instructions remain appended.
- Subsequent edits and repeated status changes do not automatically send another confirmation. **Text customer… → Appointment confirmation** allows a reviewed manual send, including an explicit resend warning when a confirmation was previously accepted or its outcome is uncertain.
- If the appointment time or phone number changes while a message is waiting, that stale message is not sent. Missing phone numbers or texting failures do not undo the approved appointment. Acceptance status and timestamp appear in the reservation's message history.

## Installation and data preservation

Operations Server / Server Admin / Computer Setup: **0.77.0**. The all-in-one includes DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0**; their desktop launcher versions are unchanged because the Operations server supplies these screens and functions.

**Update the actual Operations server to 0.77.0**, retaining its existing installation and data folders, then fully close and reopen OFFICE and STORE OPS. Computers already running the listed desktop versions do not need a separate launcher reinstall for these server-supplied changes. Publishing does not install or restart the live server.

Migrations only add settings and confirmation context tables. Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipts, allocations, employee identifiers, roles, permissions, terminal registrations, Mobiz credentials and message history are retained. Onboarding remains separate and Clover card payments remain disabled.

Release verification covers PIN/password sign-in, role navigation, default-page settings, mobile/desktop message previews, approval and duplicate safeguards, manual resend, and a populated v0.76.0 upgrade with backup, repeated startup and rollback. Tests use isolated data and fake texting services.

This release continues the previously authorized unsigned approach while Microsoft publisher signing is pending. The exception applies only to v0.77.0. Windows protection settings should remain enabled.
