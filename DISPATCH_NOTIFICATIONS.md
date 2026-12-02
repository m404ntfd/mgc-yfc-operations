# Dispatch text notifications — development checkpoint

The initial dispatch texting integration was published in v0.74.0 on December 2, 2026. The release build and populated upgrade/rollback checks passed; the all-in-one installer was downloaded and its published SHA-256 verified. The owner installed it, enabled Mobiz and confirmed both automatic messages work. Onboarding remains separate.

## Current unpublished refinement

The owner requested one automatic on-way and one automatic thank-you text per reservation, manual sends thereafter, a completed-status **Text Thank You** button, OFFICE-managed presets and a driver-written custom message option.

- Automatic milestone IDs and existing send history remain permanent. Status toggles, settings edits, restart and failed/uncertain attempts do not create another automatic attempt. Manual preset/custom messages do not consume either automatic milestone.
- Completed reservations show Text Thank You; its preview and resend warning use completion history. Other reservations show Text On Our Way.
- Text customer… offers OFFICE presets and Custom message. Staff need the existing schedule/text permissions. A custom message supports up to 1,000 characters and is reviewed with the customer/number before explicit sending. It is not interpreted as a template or saved as a shared preset.
- OFFICE dispatch notifications includes Add/Edit/Copy/Delete presets under the existing settings permission. Presets use a new additive table and stable IDs; deletion hides a choice without deleting sent-message records. Automatic switches, credentials and existing templates are independent.
- The server rejects stale recipient revisions and changed/deleted message presets before queuing. Identical pending texts cannot be duplicated, and accepted/uncertain repeats require confirmation. Lost-response retries retain the same reviewed content and request ID.
- Validation: 26 dispatch/Mobiz/asset unit checks, dispatch desktop/mobile checks including 48 theme/mode combinations, Mobiz setup UI checks and native OFFICE settings regression checks passed with isolated data and fake transport. No live messages or production data were touched. Full release upgrade/rollback checks remain required when this refinement is authorized for publication.

## Implemented and tested with a fake transport

- OFFICE → Store Ops Settings → Dispatch → Dispatch notifications: editable on-our-way and thank-you messages, independent automatic-send switches, sample preview, Save/Discard, delegated `manage_dispatch_notifications` permission.
- Status transitions through both the status dialog and appointment editor queue a text in the same transaction as the saved status. A separate server worker handles sending; network failures cannot undo an appointment change.
- A durable additive outbox tracks queued, sending, accepted, failed and uncertain sends. Provider acceptance is not described as confirmed delivery. No automatic replay after an ambiguous failure/restart, no duplicate automatic milestone, and no past-appointment backfill.
- Manual Text: On Our Way checks history, blocks duplicate queued sends, and asks Yes/No before resending. Lost-response retries reuse a request identifier. Ordinary `tel:` calls remain unchanged.
- When service setup is unavailable, the phone-composer fallback remains explicit and is never logged as a confirmed sent message.
- Changing/removing a job does not delete SMS history. Queue entries expire after 15 minutes and are checked for cancellation, completed/on-way mismatch, changed phone numbers and automatic-send disablement before sending.

## Mobiz account integration

The owner confirmed **Mobiz**, with **sms.coastyfc.com** as the existing subdomain. Do not replace the provider or use the branded subdomain as a guessed API endpoint.

The Mobiz adapter is implemented and the owner has configured the live connection themselves. Automatic switches cannot be enabled without verified credentials. Development tests still use simulated provider responses; screenshots showing a connection are previews.

Official Mobiz documentation and the referenced OpenAPI specification were retrieved directly after the documentation page failed to load in the owner's browser:
https://mobz.ly/external-api/client-docs
https://mobz.ly/external-api/client-specs

Credential generation guide:
https://help.getmobiz.com/creating-an-api-automation-with-mobiz-mobiz-help-center

The documented direct-message API accepts the message text from OFFICE, without creating contacts or marketing subscriptions. It does not use the automation's configured message body. OAuth uses `POST https://auth.mobiz.co/oauth/token` with Client ID/Secret, `audience=api-mobiz-smart` and `grant_type=client_credentials`. Sending uses `POST https://mobz.ly/external-api/v1/direct-message`, Bearer authorization and JSON `data.type=directMessages` with `phone` (E.164) and `message` attributes. HTTP 202 is acceptance, not delivery; there is no documented message ID. Explicit rejections are distinguished from uncertain network/5xx outcomes. Without a documented idempotency key, uncertain sends are never automatically replayed.

Only an administrator may save/check/disconnect credentials, over HTTPS or directly on the server's localhost. The check requests only an OAuth token and cannot send a text. Tokens stay in memory; credentials are encrypted in the shared database using a separate `dispatch-sms-encryption.key` in the server data folder. Raw credentials, tokens and provider errors are never returned in public settings or logs. Only the two documented HTTPS endpoints are allowed, with redirects rejected.

Changing/disconnecting credentials turns both automatic switches off and cancels queued texts while retaining message wording and history. Revision checks reject stale saves, and message editing is protected during connection checks. A refresh failure after a successful save is reported accurately and blocks stale edits. Complete backups include and verify the encryption key; offline restore rejects missing/mismatched keys before replacing data. Update backups also retain the key. Missing keys are never silently replaced, and older backups without a texting account remain supported.

Credentials are entered privately into the secure OFFICE form; never ask for secrets in chat or screenshots. The setup check does not send a text. No account configuration changes are needed for this refinement.

The owner reports that on-way and completed texts both work. Credential verification alone does not prove delivery. No real customer messages are sent during development tests. This development PC is not the production server; do not deploy credentials or enable customer sends here.

Recorded automatic phone calls are deferred by the user's request to finish texts first. Later work should add uploaded audio/configuration, retained call history and a repeat-call warning while preserving normal interactive calls/voicemail.

## Validation

- `test_mobiz_sms` validates documented payloads, token refresh, rejection/uncertain handling, secrets protection, admin/revision checks, network calls outside the shared lock, encryption-key backup and restoration.
- `test_dispatch_notifications`, `test_server`, `test_web_assets`, `test_updater` and `test_remote` cover status hooks, outbox idempotency, permissions, retained history, packaging and shared-server regressions.
- `python test_mobiz_setup_ui.py`: passed; authorization-only checks, private inputs, dirty-form protection, failed refresh after successful save, disconnect resets and mobile layout.
- `python test_dispatch_notifications_ui.py`: passed; fake sender only, desktop/mobile, Save/Discard, both automatic milestones, Yes/No resend, waiting guard, normal call link, and 32 theme/mode combinations.
- The migration/backup test preserves existing synthetic jobs, photos and audit entries and verifies SMS history survives initialization and backup. Complete the full populated release-upgrade/rollback suite before publishing.
- The populated v0.73.0 to v0.74.0 release-upgrade test passed locally, preserving every existing row and attachment through upgrade, backup, repeated startup and rollback, including sales, timecards, open breaks and terminal registrations. The v0.74.0 CI installer check passed before publication.
- Previews and logs are ignored under `output/preview/dispatch-messages` and `output/dispatch-*.log`.

Before publishing this refinement: review previews and run the full populated upgrade/rollback release checks. The existing Mobiz connection remains in place after installation. Recorded calls and onboarding remain separate. No live operational database has been modified.
