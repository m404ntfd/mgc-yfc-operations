# Operations server control panel preview

This work follows the published v0.68.0 release and is included in v0.69.0.
The owner reviewed the preview and approved publication on December 1, 2026.
Previously published v0.68.0 installers remain unchanged.

The native server window now uses a dark sidebar and green-accented cards inspired
by the supplied reference. Overview, Updates, Connections, Backups, and Server
settings fit within the window. Long connection lists and release notes use
Previous/Next buttons, with no scroll bars. The layout has been checked at
1120×740, 980×640, and 1280×680.

An administrator sign-in popup appears at launch or when returning from the tray
if there is no valid saved session. A valid Windows-protected local session is
reused. Reopening an already-running application signals its existing window
instead of starting a second server.

The default inactivity timeout is 60 minutes. Administrators can set 1–1440
minutes under Server settings. The server enforces expiration using persisted
activity, and automatic status checks do not renew it. Expired or signed-out
panels clear privileged information and reject late results from older requests.
Only an authenticated administrator can use the explicit Exit server command.

Signing out, closing the popup, or minimizing the window does not stop the
supervisor or server. Previously accepted backup/update operations remain under
server control. Existing update coordination, backup verification, logs, and
restart confirmations are retained.

Session activity and controller settings use new tables. The original session
table remains compatible with the previous release for rollback. Existing
operational records, application IDs, data paths, registrations, and updater
compatibility are preserved. Old local sessions require one fresh sign-in after
this policy is first installed.

Validation completed:

- 12 session, activity-controller, daily-login, and legacy saved-session checks.
- Native dashboard login, remembered sessions, expiry, editing timeout values,
  paged content, and three window sizes; no scroll bars or clipped controls.
- Native dashboard against an isolated running server, including backup status
  and sign-out while the server continues answering requests.
- Host launch popup, second-launch event, tray hide/restore, and sign-out without
  stopping or restarting the isolated fake process.
- Populated v0.68.0 → v0.69.0 upgrade, backup, repeated startup and code
  rollback: all existing rows, open punches/breaks, and attachments retained.

No production database was used or changed. Install the server component of the
v0.69.0 all-in-one package to receive the native dashboard; a web-only update
cannot replace the installed server window.
