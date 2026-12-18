# Pending changes since v0.87.1

See RELEASE-NOTES.md for the released Print Shop, staff and dispatch changes, including website order alerts.

## Installer and login updates

- Computer Setup offers Print Shop Order Manager as an order station preset and a separate custom selection. Selecting both STORE OPS and Order Manager uses a single installation and registration. The dedicated shortcut and update restart open only the order board.
- DESK, OFFICE and Print Shop Order Manager check for updates each time an authorized user signs in. Any such user can choose Update and restart or Later. STORE OPS retains its existing login update and manual check, including on repeated logins. Browser sessions can offer a reload at login after a server version change. Server and remote administration check on login without granting staff permission to update the shared server.
- Verified installer definitions, restart mode, simulated login offers and failed downloads, repeat sign-ins, and active work protections. Run the isolated Windows installation tests for the order station and combined selections during release testing.

## STORE OPS

- The Dispatch and Print Shop navigation underlines pulse yellow for pending pickups and new shirt orders, including while another page is open. Reduced motion uses steady yellow. Checked independent clearing, cancellations, refunds, order stages, permission checks and web asset packaging.

- Shared PIN clock, Time & Schedule and the sign-in clock now offer Request code or Cancel for early or unscheduled clock-ins when enabled. Location checks still apply. Shared clocks can require PIN re-entry while waiting. Unexpired codes still work after PIN re-entry.

- Added **Print Shop Order Manager** as a Print Shop order station option in Computer Setup, with its own desktop and Start menu shortcuts and a stacked red rings and shirt icon. It shares STORE OPS program files and connection settings. The station opens only the full-screen order board, with sound controls, incoming web and register orders, artwork, completed history and Exit.
- In OFFICE, assign only the Print Shop orders page and choose View Print Shop orders for a monitor or Manage Print Shop order board for full controls. Enable Use STORE OPS without clocking in for an unattended account. No account is created by the installer.
- Operations Server authorizes only order requests for this session. Polling renews access across midnight. Exit, a new desktop launch, server version change, loss of access or 24 hours without contact require sign-in again. No password is stored on the station.
- Checked Windows full-screen bounds and exit, isolated browser sign-in and refresh, sample order through pickup and history, server session renewal, revoked permissions and version changes. Verify the station installation and upgrade paths during release testing.

## DESK

- DESK sign-in uses the same manager approval prompt, with service acceptance or failure feedback. No approval requirement for breaks or clock-out.

## Operations Server

- Clock-ins use the latest published shifts only, including overnight shifts. The server texts eligible managers one employee-specific four-digit code through Mobiz. Duplicate requests reuse the pending code. The requesting employee and their phone are excluded. Codes expire after five wrong guesses, successful clock-in, a policy change or server restart. Request and verification events are audited without codes.
- Passed 17 isolated clock, access and scheduling tests. Verified OFFICE settings and recipient changes, mobile STORE OPS, the shared PIN clock and DESK in a browser with simulated texts. Live SMS delivery remains untested.

## OFFICE

- Employee profiles & access → Work assignments now includes Show on employee schedule (on by default) and administrator-only Allow clock-in without a manager code (off by default). Hidden employees are omitted from team scheduling, shift choices and week copies. Existing shifts still count for clock-in checks. Exemptions leave location and timekeeping requirements in place. Verified both switches in OFFICE with a sample employee and passed 19 isolated tests.

- Administrators can select manager text recipients under Employee profiles & access → Work assignments. Recipients need a valid profile phone and administrator, schedule management or time card approval access. Re-enable after a number change.
- Scheduling settings now includes an optional clock-in approval rule, off until configured. Default early allowance is 5 minutes and code validity is 15 minutes. Verify Mobiz and select recipients before turning on. No eligible recipient means an exception cannot be approved.

- Roles & permissions now offers View Print Shop orders under Point of Sale. Viewers see order summaries and history without customer details, artwork or order controls. Managers retain full access. Clearing the Print Shop orders page denies both levels in STORE OPS and Print Shop Order Manager. Checked role changes, blocked actions and hidden pages with isolated accounts and verified the viewer display in a browser.

## Release review

- Added active sales, Pay Later carts and partial payments to the populated upgrade, backup, restart and rollback checks. Protect all live operational data during every install.

Hold publication until requested.
