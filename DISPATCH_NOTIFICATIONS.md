# Dispatch text notifications — development checkpoint

This work is based on published v0.73.0. It has not been released. Onboarding remains separate.

## Implemented and tested with a fake transport

- OFFICE → Store Ops Settings → Dispatch → Dispatch notifications: editable on-our-way and thank-you messages, independent automatic-send switches, sample preview, Save/Discard, delegated `manage_dispatch_notifications` permission.
- Status transitions through both the status dialog and appointment editor queue a text in the same transaction as the saved status. A separate server worker handles sending; network failures cannot undo an appointment change.
- A durable additive outbox tracks queued, sending, accepted, failed and uncertain sends. Provider acceptance is not described as confirmed delivery. No automatic replay after an ambiguous failure/restart, no duplicate automatic milestone, and no past-appointment backfill.
- Manual Text: On Our Way checks history, blocks duplicate queued sends, and asks Yes/No before resending. Lost-response retries reuse a request identifier. Ordinary `tel:` calls remain unchanged.
- When service setup is unavailable, the phone-composer fallback remains explicit and is never logged as a confirmed sent message.
- Changing/removing a job does not delete SMS history. Queue entries expire after 15 minutes and are checked for cancellation, completed/on-way mismatch, changed phone numbers and automatic-send disablement before sending.

## Pending: Mobiz account integration

The owner confirmed **Mobiz**, with **sms.coastyfc.com** as the existing subdomain. Do not replace the provider or use the branded subdomain as a guessed API endpoint.

`dispatch_sms_service()` deliberately returns `None` until the actual account API is confirmed. Automatic switches cannot be enabled without a connected adapter. Tests patch this function with a fake sender; screenshots showing a connection are simulated previews, not evidence of a live connection.

Official Mobiz documentation describes API-triggered automations using a Client ID, Client Secret and account-specific trigger URL:
https://help.getmobiz.com/creating-an-api-automation-with-mobiz-mobiz-help-center

The current account's API/send contract, field mappings, sender identity, opt-out handling and response semantics must be confirmed after sign-in. Do not guess authorization or message payload formats. Keep credentials on the Operations server, out of source, logs, browser responses and release assets. Do not create marketing subscriptions as a side effect of a dispatch notification. No customer SMS or test charge has been authorized for this development check.

Browser tab 27 in this chat is at Mobiz sign-in. Request manual sign-in/verification and resume from the account dashboard. This development PC is not the production Operations server. Do not deploy credentials or enable customer sends here.

Recorded automatic phone calls are deferred by the user's request to finish texts first. Later work should add uploaded audio/configuration, retained call history and a repeat-call warning while preserving normal interactive calls/voicemail.

## Validation

- `python -m unittest test_dispatch_notifications test_server test_web_assets -q`: 12 tests passed.
- `python test_dispatch_notifications_ui.py`: passed; fake sender only, desktop/mobile, Save/Discard, both automatic milestones, Yes/No resend, waiting guard, normal call link, and 32 theme/mode combinations.
- The migration/backup test preserves existing synthetic jobs, photos and audit entries and verifies SMS history survives initialization and backup. Complete the full populated release-upgrade/rollback suite before publishing.
- Previews and logs are ignored under `output/preview/dispatch-messages` and `output/dispatch-*.log`.

Before release: finish the Mobiz adapter/configuration, verify failures and opt-outs with documented provider responses, arrange an explicitly approved test to an owner's test number, review previews, and run release checks. No live operational database has been modified.
