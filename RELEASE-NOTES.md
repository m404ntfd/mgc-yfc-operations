# CoastYouth Retail Scheduling and Desktop Updates — v0.70.0

This release combines the completed scheduling, messaging, OFFICE navigation and receipt review, and desktop controls. The new employee-invitation and HR onboarding journey remain in preview; existing HR features remain available. Dispatch SMS and new online Giving card processing are not part of this release. Clover card payments remain disabled.

## Scheduling and messages

- Managers can drag a shift to another employee assigned to the same job and an eligible work site. Its date, time, location, notes, and planned break stay attached to the shift.
- **Hours after break** appears beside Hours. New shifts default to a 30-minute planned break, configurable in **OFFICE → Staff → Timekeeping → Scheduling settings** and adjustable per shift. Existing shifts keep their saved estimate; older shifts use 30 minutes. These estimates do not change recorded punches, breaks, timecards, or payroll.
- Creating, editing, moving, or copying shifts checks approved time-off and availability requests. Conflicts offer **Continue anyway**, **Go back & make changes**, or **Delete shift**; copying offers cancellation. Overrides and deletions are audited.
- **Delete for me** removes direct or group messages from the requesting user's view across devices. Other participants retain their messages, and authorized administrators retain access to message history and attachments.

## OFFICE and desktop controls

- OFFICE separates **Store tools** from **Global** functions, with a store selector and active-store status inside the store group. Layouts remain usable on smaller screens.
- Authorized accounting users can browse submitted receipts in a searchable, sortable, paged table, preview their files, save copies, and print. Receipt files remain protected by permissions.
- DESK, OFFICE, and STORE OPS open maximized and stay fitted to the desktop work area. Minimize and Close remain available; resizing to a smaller window is disabled.
- DESK adds a permission-protected minimize lock. When locked, Minimize is unavailable. The window's Close control uses the same approval and unfinished-work checks as Exit POS.
- OFFICE terminal setup adds **Check for Update**, followed by an explicit update-and-restart choice when a newer version is available. Unsaved work blocks the restart.

## Installation

- Operations Server / Server Admin / Computer Setup: **0.70.0**
- DESK: **1.27.0**
- OFFICE: **1.23.0**
- STORE OPS desktop: **1.9.0**

**Update the server first.** Install Computer Setup over the existing installation using the same data folder, server address, and registrations. Select the applications already used on that computer. Updating the server delivers scheduling, messaging, navigation, and receipt changes to connected clients after reopening. Install the new desktop versions on each DESK, OFFICE, or STORE OPS computer to receive native window and update controls; their startup update checks can also offer these versions.

The public Operations web app remains available and uses the same server data. Server installation involves a brief restart; signing out of the server control panel does not stop Operations. Preview users, sample requests, test databases, and credentials are not included in the release.

**Publisher signing:** This release continues the owner's instruction to publish without Microsoft signing while Azure support is pending. Applications and installers remain unsigned, so Windows Smart App Control may still block them. No Windows protection settings are changed. This exception applies only to v0.70.0.

## Data preservation and validation

Existing sales, reports, timecards, open punches and breaks, audit history, reservations, attachments, users, credit accounts, and terminal registrations are preserved. Changes use additive, backward-compatible tables. No production database or credentials are included in the release.

Validation covers a populated **v0.69.0 → v0.70.0** upgrade, backup, repeated startup, and code rollback, plus scheduling conflicts, per-user message deletion, receipt permissions, and desktop controls. Automated Windows, Linux, browser, and installed-application checks must pass before publication.
