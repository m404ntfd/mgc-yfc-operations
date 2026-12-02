# CoastYouth Retail OFFICE Store Ops Settings — v0.73.0

Store Ops Settings now opens directly in OFFICE with the current user's theme. Page colors, backups, server updates, recent changes, scheduling jobs, dispatch vehicles and receipt categories use consistent OFFICE headings, forms, lists and navigation instead of an embedded Operations window.

- Shared settings are clearly labeled Global / Applies across all stores.
- Save changes and Discard changes stay visible above editable forms. Unsaved edits block navigation; failed saves retain entered values for retry.
- Page colors include color swatches and default-color restoration. Backup settings include verification status, archive information and the existing create-backup action.
- Recent changes has a searchable audit list. Jobs preserve the existing safeguards for employee assignments and saved shifts. Vehicles can be added without exposing appointment records to users who only manage vehicles.
- Server updates retain administrator approval for changing the update source, connected-user readiness, safe cancellation while waiting, and completion/reconnection handling.
- Receipt categories retain Multiple Categories as the first upload choice. Existing receipt totals, category allocations, revision history and files remain unchanged.
- Layouts support desktop and mobile and retain the user's OFFICE colors, including dark and liquid-glass themes.

## Installation

Operations Server / Server Admin / Computer Setup: **0.73.0**. The all-in-one download includes compatible DESK **1.27.0**, OFFICE **1.23.0** and STORE OPS **1.10.0** installers. Their native desktop versions are unchanged because these settings screens are supplied by the server.

Update the actual Operations server first, using its existing installation and data folders. Reopen OFFICE afterward. Computers already running the desktop versions listed above do not need a separate desktop reinstall for this redesign.

Publication does not install or restart the live server. This release does not reset or migrate operational data. Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipt allocations, employee records and terminal registrations are retained. The separate employee invitation and onboarding preview is not included.

## Verification

Release checks cover settings persistence, failed-save recovery, Save/Discard navigation, permission boundaries, stale-response cleanup, administrator approval and coordinated server updates. Readability checks cover 20 combinations of OFFICE themes and light/dark mode; existing navigation and desktop/mobile checks also run. A populated v0.72.0 upgrade verifies existing rows, receipt allocations and attachments, backup, repeated startup and rollback. Windows installation checks verify application startup and preservation of existing data files.

Microsoft publisher signing remains pending. This release continues the owner's authorization to publish without signing; Windows protection settings should remain enabled.
