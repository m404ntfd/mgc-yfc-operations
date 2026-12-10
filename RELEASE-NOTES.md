# CoastYouth Retail Automatic Onboarding Usernames — v0.83.0

OFFICE now creates a new employee's onboarding username from the first initial and last name. Entering Matthew Shackelford shows **MShackelford** automatically; the username no longer needs to be entered manually.

## Onboarding invitations

- The username preview updates as the employee's first and last names are entered. Middle names do not change it.
- The server checks existing usernames and login aliases without regard to capitalization. If a name is already used, it adds a number, such as **MShackelford2**, without changing the existing employee's account.
- The final username appears in the invitation result and invitation email and works with the existing temporary-password and first-login password-change flow.
- Duplicate submissions do not create duplicate accounts. Simultaneous invitations receive distinct usernames, and resending an existing invitation retains its original username.
- Spaces and punctuation are removed from generated usernames; accented letters are retained. Existing users, usernames, PINs, permissions, invitations and onboarding records are unchanged.

## Installing this update

Operations Server / Server Admin / Computer Setup: **0.83.0**. DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0** launcher versions are unchanged.

Update the actual Operations server, then fully close and reopen OFFICE to load the new form. Existing desktop launchers do not need reinstalling for this change. Refresh any open browser or mobile pages. The all-in-one installer includes the current installers for every application. Publishing this release does not install or restart the live server.

All v0.82.0 survey, outgoing Gmail, appointment scheduling and cancellation-text improvements remain included. Survey texting still requires its outgoing email connection and survey option to be configured in OFFICE; this release does not enable or send messages automatically.

## Data preservation and verification

No database migration or existing-account rewrite is needed for this change. Existing sales, reports, timecards, clock punches, breaks, reservations, attachments, receipts, employee relationships, permissions, terminal registrations, message history and credentials are retained.

Release checks cover generated usernames, collisions with existing account names and aliases, concurrent invitations, duplicate requests, reinvites, the invitation email, and the first-login password-change flow. Browser checks cover the OFFICE preview and an employee using the generated login. Populated upgrade checks exercise v0.82.0 and v0.77.0 data, backup, repeated startup and code rollback. Tests use isolated fictional records and do not send real emails or texts.

Clover card payments remain disabled. This release continues the owner-authorized unsigned publication while Microsoft Artifact Signing setup is pending.
