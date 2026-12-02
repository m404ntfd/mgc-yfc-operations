# Dispatch text notifications — development checkpoint

This work is based on published v0.73.0. The owner approved the screen and authorized publication as v0.74.0 on December 2, 2026, continuing the unsigned release process while Microsoft signing is pending. Publication checks are in progress. Onboarding remains separate.

## Implemented and tested with a fake transport

- OFFICE → Store Ops Settings → Dispatch → Dispatch notifications: editable on-our-way and thank-you messages, independent automatic-send switches, sample preview, Save/Discard, delegated `manage_dispatch_notifications` permission.
- Status transitions through both the status dialog and appointment editor queue a text in the same transaction as the saved status. A separate server worker handles sending; network failures cannot undo an appointment change.
- A durable additive outbox tracks queued, sending, accepted, failed and uncertain sends. Provider acceptance is not described as confirmed delivery. No automatic replay after an ambiguous failure/restart, no duplicate automatic milestone, and no past-appointment backfill.
- Manual Text: On Our Way checks history, blocks duplicate queued sends, and asks Yes/No before resending. Lost-response retries reuse a request identifier. Ordinary `tel:` calls remain unchanged.
- When service setup is unavailable, the phone-composer fallback remains explicit and is never logged as a confirmed sent message.
- Changing/removing a job does not delete SMS history. Queue entries expire after 15 minutes and are checked for cancellation, completed/on-way mismatch, changed phone numbers and automatic-send disablement before sending.

## Mobiz account integration

The owner confirmed **Mobiz**, with **sms.coastyfc.com** as the existing subdomain. Do not replace the provider or use the branded subdomain as a guessed API endpoint.

The Mobiz adapter is implemented, with real credentials still pending. Automatic switches cannot be enabled without verified credentials. Tests use simulated provider responses; screenshots showing a connection are previews, not evidence of a live connection.

Official Mobiz documentation and the referenced OpenAPI specification were retrieved directly after the documentation page failed to load in the owner's browser:
https://mobz.ly/external-api/client-docs
https://mobz.ly/external-api/client-specs

Credential generation guide:
https://help.getmobiz.com/creating-an-api-automation-with-mobiz-mobiz-help-center

The documented direct-message API accepts the message text from OFFICE, without creating contacts or marketing subscriptions. It does not use the automation's configured message body. OAuth uses `POST https://auth.mobiz.co/oauth/token` with Client ID/Secret, `audience=api-mobiz-smart` and `grant_type=client_credentials`. Sending uses `POST https://mobz.ly/external-api/v1/direct-message`, Bearer authorization and JSON `data.type=directMessages` with `phone` (E.164) and `message` attributes. HTTP 202 is acceptance, not delivery; there is no documented message ID. Explicit rejections are distinguished from uncertain network/5xx outcomes. Without a documented idempotency key, uncertain sends are never automatically replayed.

Only an administrator may save/check/disconnect credentials, over HTTPS or directly on the server's localhost. The check requests only an OAuth token and cannot send a text. Tokens stay in memory; credentials are encrypted in the shared database using a separate `dispatch-sms-encryption.key` in the server data folder. Raw credentials, tokens and provider errors are never returned in public settings or logs. Only the two documented HTTPS endpoints are allowed, with redirects rejected.

Changing/disconnecting credentials turns both automatic switches off and cancels queued texts while retaining message wording and history. Revision checks reject stale saves, and message editing is protected during connection checks. A refresh failure after a successful save is reported accurately and blocks stale edits. Complete backups include and verify the encryption key; offline restore rejects missing/mismatched keys before replacing data. Update backups also retain the key. Missing keys are never silently replaced, and older backups without a texting account remain supported.

The owner is signed into Mobiz on another computer through Chrome Remote Desktop, and prefers instructions for what to click. The API automation screen showed blank Client ID/Secret fields with a Generate control. Have the owner generate credentials privately and leave the automation disabled during setup. Do not ask for secrets in chat or screenshots. After release approval and installation on the actual Operations server, enter them into the new secure OFFICE form and run the no-send check. These fields are not yet in the owner's published version.

The live account's sender identity, direct-message permission and opt-out handling still need confirmation. Credential verification alone does not prove sending or delivery. Arrange an explicitly authorized test to an owner's designated number before enabling automatic sends. No customer SMS or test charge has been authorized, and no live data or account configuration has been changed. This development PC is not the production server; do not deploy credentials or enable customer sends here.

Recorded automatic phone calls are deferred by the user's request to finish texts first. Later work should add uploaded audio/configuration, retained call history and a repeat-call warning while preserving normal interactive calls/voicemail.

## Validation

- `test_mobiz_sms` validates documented payloads, token refresh, rejection/uncertain handling, secrets protection, admin/revision checks, network calls outside the shared lock, encryption-key backup and restoration.
- `test_dispatch_notifications`, `test_server`, `test_web_assets`, `test_updater` and `test_remote` cover status hooks, outbox idempotency, permissions, retained history, packaging and shared-server regressions.
- `python test_mobiz_setup_ui.py`: passed; authorization-only checks, private inputs, dirty-form protection, failed refresh after successful save, disconnect resets and mobile layout.
- `python test_dispatch_notifications_ui.py`: passed; fake sender only, desktop/mobile, Save/Discard, both automatic milestones, Yes/No resend, waiting guard, normal call link, and 32 theme/mode combinations.
- The migration/backup test preserves existing synthetic jobs, photos and audit entries and verifies SMS history survives initialization and backup. Complete the full populated release-upgrade/rollback suite before publishing.
- The populated v0.73.0 to v0.74.0 release-upgrade test passed locally, preserving every existing row and attachment through upgrade, backup, repeated startup and rollback, including sales, timecards, open breaks and terminal registrations. The CI installer check is still required before publication.
- Previews and logs are ignored under `output/preview/dispatch-messages` and `output/dispatch-*.log`.

Before release: review previews and run the full populated upgrade/rollback release checks. After installing on the actual server, verify credentials and sender/opt-out behavior and arrange an explicitly approved test to an owner's number. Recorded calls and onboarding remain separate. No live operational database has been modified.
