# CoastYouth Retail Employee Jobs and Time & Schedule — v0.79.0

Employee work assignments now use managed job choices, and STORE OPS calls Employee Home **Time & Schedule** throughout its navigation and related OFFICE settings.

## Employee job management

- Assigned jobs use a dropdown with multiple selections. Primary job is a dropdown limited to the employee's assigned jobs.
- In **OFFICE → Store Ops Settings → Jobs**, administrators and users with scheduling-management permission can create, rename, remove, and restore jobs.
- Removing a job retires it from new selections. Existing assignments, shifts, timecards, reports, and audit history remain available. Renaming retains the prior job names as aliases so existing records still match the correct job.
- Save and Discard work for job choices and employee assignments. Existing removed assignments remain visible and can be retained.
- Existing STORE OPS page permissions and saved starting pages continue to work with the new Time & Schedule label.

## Installation and data preservation

Operations Server / Server Admin / Computer Setup: **0.79.0**. The all-in-one includes DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0**. Desktop launcher versions are unchanged because these functions are supplied by the Operations server.

Update the actual Operations server in its existing installation and data folders, then fully close and reopen OFFICE and STORE OPS. Clients already running the listed desktop versions do not require a separate launcher reinstall for these changes. Publishing does not install or restart the live server.

The upgrade adds a job catalog and aliases without replacing existing operational records. Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipts, allocations, employee identities, permissions, terminal registrations, Mobiz settings, and communication history are retained.

Release verification covers job permissions and lifecycle, assignment dropdowns, desktop/mobile screens, and a populated v0.78.0 upgrade with backup, repeated startup, and rollback.

The customer survey remains an unpublished preview. Onboarding remains separate, and Clover card payments remain disabled.

This release continues the authorized unsigned approach while Microsoft publisher signing is pending. The version-specific exception is limited to v0.79.0; Windows protection settings remain enabled.
