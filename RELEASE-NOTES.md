# CoastYouth Retail OFFICE Settings and Dispatch Messages — v0.75.0

Employee Profiles and Roles & Permissions now use native OFFICE settings pages. Dispatch texts use approved messages, and staff can sign in with four-digit or existing six-digit PINs.

- Employee Profiles provides the employee directory, profile details, access, work assignments, password and PIN controls in the OFFICE layout. Roles & Permissions provides searchable permissions, role editing and Save/Discard controls. Existing permission boundaries remain enforced.
- Staff PINs may contain four or six digits, including leading zeros. Existing PINs remain valid; duplicate PIN protection and sign-in attempt limits remain in place.
- On Our Way and Thank You automatic texts are limited to one automatic attempt per reservation milestone. Changing a status again does not send another automatic message. Staff can review message history and choose to resend manually.
- Completed reservations show Text Thank You. Staff can choose OFFICE-managed preset messages; typing a custom dispatch text is disabled.
- New dispatch texts end with: "To contact your driver, please call the store. Drivers cannot see replies to this text." Saved message wording and historical texts are retained. Previews show the complete outgoing message with readable colors in the user's theme.
- Presets can be added, edited, copied and removed in OFFICE. Removed presets retain their historical message records. Incoming driver replies and prerecorded calls remain deferred.

## Installation

Operations Server / Server Admin / Computer Setup: **0.75.0**. The all-in-one download includes compatible DESK **1.27.0**, OFFICE **1.23.0** and STORE OPS **1.10.0** installers. Their native desktop versions are unchanged because these updates are supplied by the server.

Update the actual Operations server using its existing installation and data folders, then reopen OFFICE, DESK and STORE OPS. Computers already running the desktop versions listed above do not need a separate desktop reinstall for these changes. The current Mobiz connection, automatic-send switches and saved templates are retained.

Publication does not install or restart the live server. Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipt allocations, employee records, permissions, PINs, terminal registrations and texting history are retained. The separate employee invitation and onboarding preview is not included. Clover card payments remain disabled.

## Verification

Checks cover native employee/role editing, permissions, four- and six-digit PINs, duplicate prevention, message history, preset management and blocked custom messages. Browser checks cover desktop/mobile, Save/Discard and theme readability using simulated messages. The populated v0.74.0 upgrade check verifies existing records, encrypted texting credentials and key, message settings/history, backup, repeated startup and rollback. Windows installation checks remain required before publication.

The owner authorized publication of v0.75.0 using the previously approved unsigned release approach while Microsoft publisher signing remains pending. This exception applies only to v0.75.0. Windows protection settings should remain enabled.
