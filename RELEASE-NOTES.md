# CoastYouth Retail Appointment Emails — v0.84.0

Customers can receive appointment emails when a pickup or delivery is scheduled, the driver is on the way, the appointment is canceled, and the appointment is completed. Emails use the existing outgoing Gmail connection and work independently of text messages, including when the customer's phone cannot receive texts.

## Customer notifications

- Each selected stage sends once automatically per appointment. Repeated saves, status changes, and server restarts do not resend it. Existing appointments do not receive historical status emails after upgrading.
- Emails use the messages configured in OFFICE's Dispatch notifications and include the customer, appointment type, date, time, and address. Cancellation wording follows the first selected reason: customer requested or canceled by store.
- Completion emails include the appointment's survey link when surveys are enabled. The email and thank-you text use the same survey invitation.
- An optional Customer email field is available in the appointment editor on desktop and mobile. Existing online-request emails are recognized without rewriting the original request notes. An older open form cannot overwrite a newly changed customer email address.
- OFFICE → Customers → Customer messages → Reservation emails includes separate switches and sample previews for scheduled, on-the-way, canceled, and completed emails. The existing master delivery setting and Gmail connection are retained. These four status options default on when automatic email delivery is enabled.
- Delivery history records accepted, skipped, failed, and uncertain messages. Uncertain delivery requires an explicit check of Gmail Sent before a retry. Emails with outdated appointment details or recipient addresses are not sent.
- Optional reminder enrollment and historical email records remain available. Legacy enrolled confirmation emails remain supported when automatic scheduled-status emails are disabled.

## Installing this update

Operations Server / Server Admin / Computer Setup: **0.84.0**. DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0** launcher versions are unchanged.

Update the actual Operations server, then fully close and reopen OFFICE and STORE OPS. Refresh browser and mobile pages. Existing desktop launchers do not need reinstalling for this change. The all-in-one installer includes the current installers for every application. Publication does not install or restart the live server.

## Data preservation and checks

The new email milestone table is additive. Existing sales, reports, timecards, clock punches, open breaks, reservations, attachments, receipts, employee accounts, permissions, terminal registrations, message history, and encrypted credentials are retained.

Checks cover all four email stages, duplicate and concurrent submissions, landline/SMS failure independence, cancellation reasons, website-request approval, survey-link reuse, stale addresses, uncertain delivery, settings compatibility, and desktop/mobile editing. Populated upgrade checks verify the previous release's records, backup, repeated startup, and code rollback. All tests use fictional data and simulated delivery.

All earlier published updates are included. Item color-tag selection is the next development task and is not included in this release. Clover card payments remain disabled. This release continues the owner-authorized unsigned publication while Microsoft Artifact Signing setup is pending.
