# CoastYouth Retail Communications Hub — v0.78.0

Employees can clearly find message deletion and remove entire conversations from their own view. This update includes the previously published STORE OPS login, page permissions, appointment confirmation texts, and other application fixes.

## Communications Hub

- **Delete message** is visible beside each message on desktop and mobile, including when opening Messages from Employee Home.
- **Delete** beside a conversation in the list, and **Delete conversation** in its header, remove the current conversation history only from the signed-in employee's view. Both direct and group conversations are supported; group membership is retained.
- Confirmation explains that other participants keep their copies and authorized administrators retain the complete original messages and attachments. Deletions are recorded in the audit history.
- Canceling leaves messages and drafts unchanged. Confirming deletion of the open conversation also clears its local draft after an explicit warning. Drafts on another signed-in device are preserved when deletion synchronizes there.
- Deletions follow the employee across devices and remove the deleted content from their Saved messages and Files views. They do not delete anyone else's copies or the underlying saved-message history.
- A new message brings the conversation back without restoring deleted messages. Messages received while confirmation is open are preserved. New messages already read on another device still appear in the conversation list.

## Installation and data preservation

Operations Server / Server Admin / Computer Setup: **0.78.0**. The all-in-one includes DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0**; their desktop launcher versions are unchanged because these functions are supplied by the Operations server.

Update the actual Operations server using its existing installation and data folders, then fully close and reopen the applications. Existing clients at the listed desktop versions do not need a separate launcher reinstall for these changes. Publishing does not install or restart the live server.

The migration adds only personal conversation-deletion metadata. Installing the update does not hide any existing conversations. Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipts, allocations, employee identities, permissions, terminal registrations, Mobiz settings, and communication history are retained.

Release checks include desktop/mobile messaging, authorization, cross-device deletion, cancellation and draft handling, attachment retention, and a populated v0.77.0 upgrade with backup, repeated startup, and rollback.

Clover card payments remain disabled and further integration work is deferred. Onboarding remains separate. The customer survey remains an unpublished review preview and is not connected to live texts or email.

This release continues the authorized unsigned approach while Microsoft publisher signing is pending. The exact-version exception is limited to v0.78.0; Windows protection settings remain enabled.
