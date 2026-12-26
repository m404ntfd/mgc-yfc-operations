# Standing data-integrity requirement

Every update must preserve all live data throughout generation, installation, restart and rollback. This applies to automatic updates, manual installs, reinstalls and all-in-one installers for every application.

- Protect completed, active, partially paid and held sales, payment and refund history, store credit, drawer and shift records, reports, receipts, employee accounts, permissions, payroll, schedules, settings, registrations, encryption keys and every other operational record.
- Before installing on a live server, verify a recoverable backup and coordinate a safe handoff so no accepted writes are lost. Defer installation if an active operation cannot be preserved. Never force a sale closed or clock anyone out to install an update. Verify records after restart. Roll back program files without overwriting newer live data.
- Block release or installation when a preservation check fails. Investigate before proceeding.

- Preserve existing timecards, clock punches, breaks, audit history, reservations/dispatch appointments, identifiers, account relationships, timestamps, statuses, notes, and attachments during upgrades.
- Use additive, backward-compatible migrations. Never reset, replace, truncate, or silently rewrite operational data to implement a UI change or resolve a migration problem.
- Before a release, test upgrades against an isolated populated database, verify that existing records and relationships survive, and verify backup/rollback behavior. Include checks for completed and open transactions, held carts, partial payments, open punches and breaks, historical records, audit entries, and reservation attachments.
- Keep production databases, customer records, backups, credentials, and environment settings out of Git and release assets. Tests must use isolated data and backup destinations.
- If a requested change actually requires modifying existing operational records, make that change explicit, preserve an appropriate backup and audit trail, and resolve any ambiguity with the owner before the destructive step.

These requirements apply to future releases as well as the scheduling redesign.

# CoastYouth Retail naming and application direction

The user selected CoastYouth Retail as the suite name, CoastYouth Retail DESK
for checkout, and CoastYouth Retail OFFICE for POS configuration. Custom icons
will be provided later. Preserve existing installation IDs, device configuration
paths, employee/account identifiers, and updater compatibility during rebranding.
DESK and OFFICE must use the existing Operations server data rather than duplicate
or migrate timecards/reservations into a separate application database.
Reference: https://support.bowlingvision.com/search?collectionId=662181b6be54930e8933c65e&query=sync+office
Use Office task sections and Desk product groups as inspiration, retaining retail
functions and excluding bowling-lane controls. This development version is not
published; prepare preview screens before release.

## Release tracking

Keep PENDING-CHANGES.md current as changes are completed. Group entries by application and include the user-visible effect and any targeted checks. Before publishing, reconcile the list with the changes since the last release and show it to the owner for review. Hold full builds, release testing and publication until explicitly requested. Flag conflicting updates early. After publication, preserve the released entries in the release notes and start the next list from the published version.

## OFFICE application manuals

Update APPLICATION-MANUALS.txt in the same change as any user-facing workflow change. Add a guide when adding a suite app. Before each release, compare all guides against the changes since the last release, update affected steps, and set the first line to the reviewed VERSION. Keep guides in plain ASCII with four heading and paragraph pairs per application. The build regenerates OFFICE, downloadable guides and email text together. Keep the current version first in RELEASE-NOTES.md with public bullet points before the first separator. Run test_office_manuals_ui.py to check release coverage, navigation, downloads and email drafts without sending email.
