# CoastYouth Retail Scheduling, Receipts & Update Recovery — v0.68.0

Employee Home brings existing scheduling, timekeeping, requests, and messages into one workspace. Employees, managers, and administrators share a consistent layout, with management tools available according to their existing permissions.

## Employee workspace

- Home shows upcoming shifts, scheduled hours, pending requests, and today's time clock status.
- The Time clock card includes Clock in/out and Start/End break controls. Open time clock remains at the bottom of the card. Existing location checks and punch protections apply to both screens.
- Home, Schedule, Messages, Requests, and More navigation stays accessible on phones. Larger screens use the same navigation above the page.
- The top View Panel and Menu controls remain accessible on phones, with larger touch targets and dropdowns that fit the screen. Menus close when selecting a page, tapping outside, or pressing Escape.
- The personal schedule identifies today, displays shift notes and locations, and distinguishes overnight shifts. Weekly time clock totals remain available.
- Time-off requests support whole days or part of one day. Availability changes show the approved restrictions and pending changes. Request tabs separate awaiting approval, approved, declined, and historical requests.
- Existing timecards, receipts, profile, appearance settings, and operations pages remain accessible under More.
- Employee Home is an additional starting-page choice. Existing choices are preserved.
- Light, dark, and liquid-glass themes remain supported.

## Scheduling and approvals

- Managers can filter the team schedule by employee, job, and location, and see scheduled hours plus conflicts with approved and pending requests.
- Desktop screens retain the weekly grid. Phones show a day-by-day list with access to the existing shift editor.
- Request review shows the affected scheduled shifts and the employee's current approved availability before a decision.
- Approving a request preserves scheduled shifts; managers can adjust affected shifts separately. Review decisions and request history remain available.
- Timecard correction, audit, payroll, work-site setup, and schedule printing retain their existing permission checks.

## Installation and automatic updates

- OFFICE includes **Accounting → Receipts & Accounting** for administrators and staff with permission to view all users' receipts. It uses the same receipts, reimbursement requests, reports, and permissions as Operations.
- Receipt images and PDFs open inside the signed-in application, with **Save copy** and **Print receipt**. Files no longer depend on a separate browser's sign-in. PDF previews render locally in the application and can print all pages, without sending receipts to an outside viewer.
- Receipt category maintenance remains administrator-only. Existing employee receipt ownership and other access restrictions remain enforced by the server.
- Desktop updates wait for the installed application file to be released before replacing it. If another window or process still holds it, the update stops with instructions to close the application or restart Windows; an **Open installer log** button helps diagnose installer failures. Existing settings backups are retained.

- Server / Server Admin / Computer Setup: **0.68.0**
- DESK: **1.26.0**
- OFFICE: **1.22.0**
- STORE OPS desktop: **1.8.0**

Update the Operations server first. It supplies the scheduling screens to the web app and connected desktop clients. The all-in-one installer updates selected applications over their existing installations; retain the existing server address and terminal registration.

Install the server component of the all-in-one package once to add the local PDF preview library. Core web updates remain compatible with the existing updater size limit. Without the PDF library, images still preview and print, and PDFs offer Save copy for opening and printing in a PDF application. Later web updates retain the installed library.

**Publisher signing:** The owner authorized this v0.68.0 release without Microsoft signing on December 1, 2026 while Azure support is pending. These applications and installers are unsigned, so Windows Smart App Control may still block them. This release does not change Windows protection settings. The exception applies only to v0.68.0; future versions require signing unless separately authorized.

## Data preservation

This update does not replace or reset the database. Existing sales, reports, credit accounts, timecards, open punches and breaks, audit entries, requests, reservations, attachments, users, and terminal registrations are retained. Existing starting-page preferences are unchanged unless the user chooses a different page.

Release validation includes an isolated populated **0.67.0 → 0.68.0** upgrade, backup, repeated startup, and code rollback. Production data and credentials are excluded from release assets. Clover card payments remain disabled.
