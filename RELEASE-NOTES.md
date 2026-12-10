# CoastYouth Retail Customer Surveys & Dispatch — v0.82.0

Completed Thrift Mart pickups and deliveries can include a private survey link in their thank-you texts. OFFICE includes survey setup, outgoing Gmail verification, delivery status, and dashboard averages.

## Customer surveys

- The approved survey is published at the hidden Thrift Mart `/s/` route. It is excluded from navigation and the sitemap and requests no search indexing.
- Each completed appointment receives a unique opaque link. The link contains no customer name, address, telephone, email, or driver names, and the public page does not expose those details.
- Responses are saved once. Retrying a submission cannot create duplicate responses or email deliveries.
- Each response is emailed separately to **office@coastyfc.com** and **director@coastyfc.com**. Customer details, appointment date/time and assigned drivers appear above the complete survey. Missing contact information is labeled as not recorded.
- After submitting, all customers can return to the Thrift Mart website or leave a Google review, regardless of their answers.
- OFFICE and STORE OPS dashboard reports show rating averages, counts, arrival timing, follow-up requests and comments. Filter by submission date and pickup/delivery. N/A answers are excluded from rating averages.
- Survey links are disabled until configured. Enabling them affects future thank-you texts; no old appointments are texted. The existing one-automatic-thank-you-per-appointment rule remains in place. Manual resends reuse the same link.

## Setup on the actual Operations server

1. Update the existing Operations server to **0.82.0**, then fully close and reopen OFFICE.
2. In **Store Ops Settings → Dispatch → Dispatch notifications**, find **Appointment-linked customer survey → Outgoing Gmail connection**.
3. An administrator enters the sending Gmail/Google Workspace address, sender name and 16-letter Google app password, then chooses **Save & verify email**. This verifies Gmail authentication without sending an email. The credential is encrypted on the server and never returned by an API. No restart is required.
4. Enable **Include a survey in thank-you texts** and save. Keep automatic thank-you texts enabled in dispatch texting settings. The shorter survey wording replaces the regular thank-you template while this option is on.
5. Review the default 90-day link lifetime and message preview. Mobiz opt-out wording may affect the final number of SMS segments.

The outgoing sender is shared by reservation emails and survey responses. HR retains its separate sender and credential. Connecting Gmail does not change the reservation-email enabled setting, templates, contacts, or customer preferences. Existing environment-based Gmail credentials remain supported until replaced in OFFICE. Do not paste passwords into a support chat.

## Appointment scheduling and cancellation

- Staff selections close after a choice or an outside tap. Vehicle controls release focus after selection.
- Appointment time controls offer :00, :15, :30 and :45 while preserving manually typed dates and times.
- The first canceled save asks whether the customer requested cancellation or the store canceled it. Dismissing the choice retains the draft without saving.
- OFFICE provides separate cancellation messages for those reasons. Only one cancellation text can be sent automatically per appointment, including after later status changes. Existing canceled records do not receive retroactive texts. Authorized staff can resend manually.

## Installation and data preservation

Operations Server / Server Admin / Computer Setup: **0.82.0**. DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0** launcher versions are unchanged. Updating the actual Operations server supplies these screens to existing clients; close and reopen desktop apps and refresh mobile pages afterward.

All existing sales, reports, timecards, punches, breaks, reservations, attachments, receipts, employees, permissions, terminal registrations, message history and credentials are retained. New survey and email-connection tables are additive. Backups include the outgoing email encryption key, and restore checks reject incomplete or mismatched keys. Publication does not install or restart the live server.

Release checks include fictional customer survey flows, permissions, independent email deliveries, retries, Gmail verification without sending, desktop/mobile layouts, and populated upgrades with backup and rollback. No real customer message was sent during testing.

Onboarding remains separate. Clover card payments remain disabled. This release continues the owner-authorized unsigned publication while Microsoft Artifact Signing setup is pending.
