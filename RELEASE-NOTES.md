# CoastYouth Retail Operations Server Dashboard — v0.69.0

The Operations Server application now has a dark sidebar, green accents, and separate Overview, Updates, Connections, Backups, and Server settings pages. Existing update, backup, and server controls remain available in a layout without scroll bars. Long connection lists and release notes use Previous/Next buttons.

## Sign-in and continuous operation

- Opening the server application or returning from its tray icon shows an administrator sign-in popup when needed. A valid Windows-protected session is reused, so checking for updates does not require signing in every time.
- The default inactivity timeout is **60 minutes**, adjustable from 1 to 1440 minutes under **Server settings**. Automatic status checks do not extend the session.
- Signing out, reaching the timeout, closing the popup, or minimizing the window keeps the server running. Connected DESK, OFFICE, STORE OPS, and web users continue using Operations.
- Launching an already-running server application brings up its existing window instead of starting another server.
- Explicitly stopping the server still requires an authenticated administrator and confirmation.
- Existing local administrator sessions require one fresh sign-in after this update.

## Installation

- Server / Server Admin / Computer Setup: **0.69.0**
- DESK: **1.26.0** (unchanged)
- OFFICE: **1.22.0** (unchanged)
- STORE OPS desktop: **1.8.0** (unchanged)

**On the server computer, install the server component of the all-in-one installer over the existing installation.** Retain the existing installation location, data folder, server address, and registrations. The normal web update supplies the server changes, but the full installer is required to replace the native server window. Other computers do not need their desktop applications reinstalled for this server-only redesign.

Installation requires the normal brief server restart. Once running, signing out of the control panel never stops the server.

**Publisher signing:** This release continues the owner's instruction to publish without Microsoft signing while Azure support is pending. The applications and installers are unsigned, so Windows Smart App Control may still block them. No Windows protection settings are changed. The release exception is limited to v0.69.0; subsequent versions require signing unless separately authorized.

## Data preservation and validation

Existing sales, reports, timecards, open punches and breaks, audit history, reservations, attachments, users, credit accounts, and terminal registrations are retained. Session activity and timeout settings use additive tables compatible with rollback. No production database or credentials are included in the release.

Validation covers administrator authentication, idle expiration, remembered sessions, launch/tray behavior, server continuity after sign-out, layout at three window sizes, and an isolated populated **v0.68.0 → v0.69.0** upgrade with backup, repeated startup, and code rollback. Full automated release checks must pass before publication. Clover card payments remain disabled.
