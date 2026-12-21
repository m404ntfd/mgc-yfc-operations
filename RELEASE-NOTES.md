# CoastYouth Retail v0.90.0

Update the Operations Server first after checking the backup and that active work can be preserved. Then update OFFICE, DESK and STORE OPS. This version is authorized for unsigned distribution. Windows may block unsigned installers. Keep Windows protection enabled.

## OFFICE scheduling

- New and existing shifts show the hour, 00/15/30/45 minutes and AM/PM selectors by default for Start and End. Type time allows exact minutes. Switching back preserves the time until a different choice is selected. Verified desktop and mobile layouts, autosave, exact minutes, noon and midnight using isolated browser tests.

## STORE OPS scheduling and dispatch

- Employee shifts and pickup and delivery appointments open with Start and End selectors for hour, quarter hour and AM/PM. Type time allows exact minutes. Switching back keeps those minutes. Checked STORE OPS workforce, appointment and OFFICE scheduling flows on isolated data, including narrow phone layouts and saved exact times.

- Pickup and delivery photo previews and review thumbnails now use the same signed-in STORE OPS connection as dispatch. Retry photo and specific error messages replace the broken preview. Verified with synthetic attachments on desktop, mobile and native Windows WebView2, including access restrictions, retry, unchanged records and unsaved notes. The reported POS terminal still needs verification after release.

## Timecard approvals

- My timecards now lets admins and team approvers approve their own completed cards. OFFICE roles and individual permissions include Approve own time cards under Scheduling & Time Clock. This narrower grant alone cannot list team cards, approve other employees or reopen approvals. Existing approval history, correction acknowledgments and team permissions remain in place.
- Eleven isolated tests passed for roles, timecards and scheduling. Verified the administrator approval button and matching team status in a browser with sample data.

## Multi-day scheduling

- OFFICE and STORE OPS let schedulers select extra dates in the same Sunday through Saturday week. The original shift autosaves. Save & close or Done adds separate shifts with the same employee, hours, job, location, break and notes. Approved absences still prompt for review. An overlap blocks the entire set of extra days.
- Checked the December 28 example across New Year on a temporary schedule, including mobile layout, overlap handling, out-of-week rejection and duplicate submission protection.

---

# CoastYouth Retail v0.89.0

Update the Operations Server first after checking the backup and that active work can be preserved. Then update OFFICE, DESK and STORE OPS. This version is authorized for unsigned distribution. Windows may block unsigned installers. Keep Windows protection enabled.

## OFFICE and the Print Shop

Open Products → Print Shop website to edit products, packages, quantity pricing, options, mockups, banners and pages. Save drafts and preview individual items or the full storefront. Authorized staff can review customer requests, manage private artwork and import or export ZIP catalogs.

The new catalog starts with hidden drafts. Verify prices, options and package contents before publication. Existing retail listings and order history stay in place. Installing this release does not switch the public website, publish samples or enable card payments.

## DESK and STORE OPS

DESK menus stay above notices across themes. Product buttons use contrasting text without shadows. Exit and confirmation dialogs have balanced spacing on desktop and mobile.
