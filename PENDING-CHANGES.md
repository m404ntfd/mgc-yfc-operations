# Pending changes since v0.89.0

Published v0.89.0 from 3ee65f1. See RELEASE-NOTES.md for the OFFICE Print Shop catalog, DESK and dialog fixes. All GitHub checks passed, including the populated v0.88.0 upgrade, backup and rollback.

## Print Shop website

Website version 7 is live on yfcprintshop.coastyfc.com. The public storefront offers shirt customization and quote inquiries while the catalog is empty. Desktop and phone checks passed with simulated catalog responses and submissions blocked.

## Follow-up

Verify the upgraded Operations server exposes the public store endpoint, then confirm prices and contents in OFFICE before publishing any products. No live listings were available for price verification at launch.

## OFFICE scheduling

- New and existing shifts show the hour, 00/15/30/45 minutes and AM/PM selectors by default for Start and End. Type time allows exact minutes. Switching back preserves the time until a different choice is selected. Verified desktop and mobile layouts, autosave, exact minutes, noon and midnight, and unchanged dispatch appointment controls using isolated browser tests.

## STORE OPS scheduling and dispatch

- Employee shifts and pickup and delivery appointments open with Start and End selectors for hour, quarter hour and AM/PM. Type time allows exact minutes. Switching back keeps those minutes. Checked STORE OPS workforce, appointment and OFFICE scheduling flows on isolated data, including narrow phone layouts and saved exact times.

- Pickup and delivery photo previews and review thumbnails now use the same signed-in STORE OPS connection as dispatch. Retry photo and specific error messages replace the broken preview. Verified with synthetic attachments on desktop, mobile and native Windows WebView2, including access restrictions, retry, unchanged records and unsaved notes. The reported POS terminal still needs verification after release.

## Timecard approvals

- My timecards now lets admins and team approvers approve their own completed cards. OFFICE roles and individual permissions include Approve own time cards under Scheduling & Time Clock. This narrower grant alone cannot list team cards, approve other employees or reopen approvals. Existing approval history, correction acknowledgments and team permissions remain in place.
- Eleven isolated tests passed for roles, timecards and scheduling. Verified the administrator approval button and matching team status in a browser with sample data.

## Multi-day scheduling

- OFFICE and STORE OPS let schedulers select extra dates in the same Sunday through Saturday week. The original shift autosaves. Save & close or Done adds separate shifts with the same employee, hours, job, location, break and notes. Approved absences still prompt for review. An overlap blocks the entire set of extra days.
- Checked the December 28 example across New Year on a temporary schedule, including mobile layout, overlap handling, out-of-week rejection and duplicate submission protection.
