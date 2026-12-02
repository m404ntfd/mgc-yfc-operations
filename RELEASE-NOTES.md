# CoastYouth Retail Dispatch Message Status — v0.75.1

Dispatch message status now shows “Accepted by texting service” followed by the acceptance date and time. The duplicate explanation underneath accepted messages is removed.

- On-our-way, thank-you and preset message summaries use the recorded status timestamp, displayed in the user's local time.
- Failed or uncertain messages retain their useful error information.
- This is a display-only change. Sending behavior, automatic-send limits, preset messages, Mobiz credentials and saved message history remain unchanged.

## Installation

Operations Server / Server Admin / Computer Setup: **0.75.1**. The all-in-one download includes DESK **1.27.0**, OFFICE **1.23.0** and STORE OPS **1.10.0**. Their native desktop versions are unchanged because the server supplies this display update.

Update the actual Operations server using its existing installation and data folders, then reopen STORE OPS. Computers already running the listed desktop versions do not need a separate desktop reinstall for this change.

Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipt allocations, employee records, permissions, PINs, terminal registrations and texting history are retained. No database migration is introduced. Onboarding remains separate and Clover card payments remain disabled. Publishing does not install or restart the live server.

## Verification

The existing dispatch browser check passed with simulated messages, including desktop/mobile previews. The release checks also verify a populated v0.75.0 upgrade, backup, repeated startup, rollback and Windows installation before publication. No live texts are sent by these checks.

This release continues the previously authorized unsigned release approach while Microsoft publisher signing is pending. The exception applies only to v0.75.1. Windows protection settings should remain enabled.
