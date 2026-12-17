# CoastYouth Retail Staff, Dispatch and Print Shop — v0.87.1

Update the Operations server first, then update the Windows applications and reopen mobile STORE OPS. Microsoft Artifact Signing is pending. This version is authorized for unsigned distribution. Windows may block unsigned installers. Keep Windows protection enabled.

## Staff and timekeeping

- Staff PINs now require four digits. Before typing an old six-digit PIN, choose **Change six-digit PIN**, verify it, then enter the new PIN twice. The new PIN works in DESK, STORE OPS and Time Clock. Staff without a PIN can request a temporary verification code by text if their profile has a matching unique mobile number.
- OFFICE can archive and restore employees while preserving their records. New employees default to Thrift Mart and, when available to the person assigning it, the Driver role. Both choices can be changed.
- Administrators can assign the protected Administrator role. It cannot be edited or deleted. No account is automatically promoted.
- Timekeeping adds a weekly schedule, a daily timeline and published schedule comparisons. Managers can review missing punches, approve timecards and reopen them. Changes clear approval.
- Staff must accept or reject manual timecard changes at clock-in. Accounting can review their responses. Removing a closed card requires separate permission and a reason. Its original history is retained.

## STORE OPS

- Requests now appears above Pending Requests. Mobile dispatch buttons stack vertically. Reservation field labels are bold. Tap the text summary for accepted and delivered message details and timestamps. Problems stay visible.
- In My profile, choose Text notifications for Thrift Mart pickup requests, in-store shirts or website shirts. Alerts use the OFFICE mobile number, existing permissions and verified Mobiz service. Each is off by default. Website alerts include new local pickup orders submitted for review, without waiting for payment.

## Print Shop

- OFFICE adds shirt colors, sizes, print placement prices and optional online listings with photos. Confirm Print Shop taxes before selling.
- DESK can ring up shirts with Thrift Mart items on one receipt. Register cash stays together while merchandise and tax are attributed to each store. STORE OPS adds a permission-controlled order board with progress, elapsed time, returns and optional sound.
- The Print Shop website can submit local pickup requests for staff review. Open STORE OPS → Print Shop orders with Print Shop order access. The board checks every five seconds. Choose a chime, use Test sound, and enable sound when opening the display.
- Open Order details for customer contact and artwork. Confirm the design and price with the customer before approving. Declined orders can be reopened from Completed.
- Web requests do not post sales or collect payment. Take payment separately in DESK at pickup. Match the resulting register ticket to the web request so staff do not print the same shirts twice. Mark the web request picked up after collecting payment. Shipping and Clover card payments remain disabled.
- The core update uses lossless LZMA packing for embedded web assets to stay within the existing updater size limit.

## Data preservation

Existing sales, receipts, reports, employee records, timecards, reservations and attachments are retained. The prior employee import and work site changes are not replayed. The populated v0.86.0 upgrade check verified preservation, backup, repeated startup and rollback in isolation.
