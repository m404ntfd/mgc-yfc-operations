# CoastYouth Retail Dispatch Text Notifications — v0.74.0

Dispatch can send configurable Mobiz texts when staff set a pickup or delivery to In Route / In Progress or Completed. Automatic sending starts off; live Mobiz connection and an authorized test are completed after installation.

- OFFICE → Store Ops Settings → Dispatch → Dispatch notifications provides message wording, sample previews and independent automatic-send switches for on-our-way and thank-you texts.
- Administrators can save encrypted Mobiz credentials and check authorization without sending a text. Credential entry requires a secure connection or direct access on the server. Message editing can be delegated with the dispatch-notification settings permission.
- Manual Text: On Our Way checks message history and asks whether to resend a previously accepted or uncertain message. A text still waiting to send cannot be duplicated.
- Status changes are saved independently of network availability. Sending runs in the background, with retained history and clear failure or uncertain-result messages. Provider acceptance is not described as confirmed delivery.
- Automatic texts are sent once per appointment milestone. Old appointments are not texted retroactively. Uncertain sends are not automatically retried, and changing/disconnecting the Mobiz account turns automatic texts off and cancels queued sends.
- Backups and offline restore include the matching texting encryption key. Incomplete connection backups are rejected before replacing data.
- Settings and prompts retain the user's theme on desktop and mobile. Normal phone calls remain available; prerecorded calls are deferred.

## Installation

Operations Server / Server Admin / Computer Setup: **0.74.0**. The all-in-one download includes compatible DESK **1.27.0**, OFFICE **1.23.0** and STORE OPS **1.10.0** installers. Their native desktop versions are unchanged because the new screens and dispatch processing are supplied by the server.

Install the full update on the actual Operations server first, using its existing installation and data folders, so the offline restore utility is updated too. Reopen OFFICE afterward. Computers already running the desktop versions listed above do not need a separate desktop reinstall for this feature. Save/check Mobiz credentials from secure OFFICE, confirm the account's sending permissions and sender identity, and arrange an authorized test before enabling automatic texts. Do not paste credentials into chat.

Publication does not install or restart the live server. Migrations add texting settings/history tables without rewriting existing operational records. Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipt allocations, employee records and terminal registrations are retained. The separate employee invitation and onboarding preview is not included.

## Verification

Checks cover settings persistence, private credential handling, authorization-only connection checks, permissions, duplicate prevention, stale edits, disconnect resets, network failures and backup/restore. Browser tests use simulated messages and cover desktop/mobile, Save/Discard and theme readability. The populated v0.73.0 upgrade check verifies existing rows, receipt allocations and attachments, backup, repeated startup and rollback. Windows installation checks remain required before publication.

The owner authorized publication of v0.74.0 using the same unsigned release approach as recent updates while Microsoft publisher signing remains pending. This exception applies only to v0.74.0. Windows protection settings should remain enabled.
