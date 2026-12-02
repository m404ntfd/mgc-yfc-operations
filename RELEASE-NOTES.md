# CoastYouth Retail STORE OPS Settings and App Updates — v0.71.0

STORE OPS now keeps day-to-day work separate from shared administration. Its page buttons appear across the header, and the current page follows STORE OPS in green. Run report and Print align with the report filters; Export CSV is centered beneath them. Dashboard notes and report footers remain readable in light, dark and glass themes.

- Dispatch Reports clearly identifies dispatch reporting. HR / Onboarding is available through OFFICE rather than the STORE OPS menu.
- OFFICE has a global Store Ops Settings area for page colors, backups, server updates, recent changes, scheduling jobs, dispatch vehicles and receipt categories. Existing records and server-enforced permissions are reused.
- Every signed-in STORE OPS desktop user can choose Check for App Update. The app checks automatically after login once initial dialogs are complete. A compatible update announces a five-second restart countdown, with a Later option; unfinished work prevents the restart.
- Updates target only STORE OPS on the current computer. An older Operations server prompts the user to ask an administrator to update it first. Download verification, session and work checks run before installer handoff. A failed download leaves the app open.
- Browser users receive server-update guidance; desktop installers are not launched from an ordinary web browser.

## Versions and installation

Operations Server / Server Admin / Computer Setup: **0.71.0**. STORE OPS desktop: **1.10.0**. Compatible DESK **1.27.0** and OFFICE **1.23.0** installers are included; their desktop version numbers are unchanged because this release supplies their shared screens through the server.

Update the actual Operations server first, then install STORE OPS 1.10.0 on each computer that uses it. This one-time desktop installation enables the new login and manual update flow. OFFICE and DESK receive the shared interface changes when reopened after the server update. Use the existing installation and data folders.

Publishing does not install or restart the live server. This update changes no business-data schema and does not replace sales, timecards, breaks, reservations, reports, employee records, receipt attachments or registrations. The new onboarding journey remains in its separate preview.

## Verification

Release checks cover current-device update compatibility, failed downloads, unsaved work, authenticated sessions, permissions, report alignment, desktop/mobile navigation, theme readability, Windows installation and the populated 0.70.0 to 0.71.0 upgrade with backup and rollback preservation.

Microsoft publisher signing is still pending. This version follows the owner's authorization to publish without signing; Windows protection settings should remain enabled.
