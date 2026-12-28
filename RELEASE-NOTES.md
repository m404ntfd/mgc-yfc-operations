# CoastYouth Retail v0.94.0

Verify a recoverable backup and coordinate active work before installing. Update Operations Server first, then POS 1 DESK. Unsigned distribution authorized for this version only. Keep Windows protection enabled. Live Clover payments and merchant authorization remain disabled.

## DESK - Clover connection pilot

- Administrators can run the existing no-charge physical Clover network check from the assigned register.
- Practice approved, declined, canceled and interrupted payment outcomes in a clearly labeled local-only simulation. No real card, reader command, payment API or sale record is involved.
- Simulated interruption blocks another attempt until the simulated status is checked. This is not real payment recovery or merchant authorization.

---

# CoastYouth Retail v0.93.0

Verify a recoverable backup and coordinate active work before installing. Update Operations Server first, then OFFICE. Windows protection must remain enabled. This version is authorized for unsigned distribution only after all required checks pass. Windows may block the unsigned installer.

## OFFICE - Application manuals

- Open System > Application manuals or search for Application manuals to access eight guides covering the suite.
- Download a one-page PDF or open an email draft containing the selected guide. Previously downloaded PDFs and sent emails remain snapshots.
- Guides include the current suite version and release highlights. No customer email is sent automatically.

- Hardened the checkout button editor and added regression coverage for saving a custom checkout choice.

---

# CoastYouth Retail v0.92.0

Verify a recoverable backup and make sure active work can be preserved before updating the Operations Server. Update OFFICE next. This version is authorized for unsigned distribution. Windows may block the installer. Keep Windows protection enabled.

## OFFICE and Operations Server

- In Products > Print Shop website > ZIP tools, upload catalog ZIPs up to 256 MB. OFFICE displays progress and transfers the file in 3 MB parts. Preview once and import without uploading the file again.
- The expanded archive and total catalog media can each be up to 256 MB. Each file can be up to 8 MB. Temporary uploads expire after 15 minutes of inactivity or are removed after import.
- Matching IDs still require confirmation. Imports remain hidden drafts until published separately.

---

# CoastYouth Retail v0.91.0

Update the Operations Server first after checking the backup and that active work can be preserved. Then update OFFICE, DESK and STORE OPS. This version is authorized for unsigned distribution. Windows may block unsigned installers. Keep Windows protection enabled.

## STORE OPS mobile sign-in

- Added a fallback for browsers missing AbortSignal.timeout. A simulated mobile browser reproduced the offline screen before sending a health check. With the fallback it reached sign-in and still enforced timeouts. Connection tests passed for STORE OPS, OFFICE and DESK. Confirm on the affected iPhone after deployment.

## OFFICE and STORE OPS scheduling

- Managers can open the original shift from its other-job listing. Published weeks explain draft saves and show Publish changes when edits are pending. Employee schedules continue to use the last published version.
- Verified editing and republishing on sample schedules in OFFICE and STORE OPS, including reopening an updated start time and editing through a second job row. Eight scheduling tests passed.
- STORE OPS team scheduling now includes a separate Edit shift button below weekly cards and a visible edit label on phone cards. Verified published shifts in the week, day and touch agenda views, including returning through the menus, and checked drag reassignment, conflicts and multi-day saves.

## Mobile web apps for OFFICE, DESK and Print Shop Order Manager

- Separate launch paths at /office/, /pos/ and /print-order-manager/ have distinct home-screen names, icons, installation guides and standalone windows. Original links remain available. Each app requires Operations for live work. Offline navigation offers retry without caching private records or replaying payments.
- OFFICE keeps the active store and connection visible with a collapsible menu. DESK adds shortcuts to items, receipts and payment controls. Print Shop links directly to the New, Printing and Ready queues. Desktop views retain their existing controls.
- Tested mobile sign-in screens, app identity and icons, authenticated sample workspaces, touch navigation, reconnects, and desktop resizing. OFFICE navigation and DESK checkout regression checks passed. Verified print permissions and the legacy updater size limit. Test installation on physical iOS and Android devices and verify checkout hardware before rollout.

### DESK mobile checkout

- Adapted the phone layout to the supplied recording with a top search field, keypad, category browsing, two-column product tiles, fixed View Cart total and bottom navigation. Open-price entries require a configured item and use the existing price confirmation and sale rules. Transactions opens receipt history.
- Tested a mixed cart on isolated data, search, navigation, price confirmation, retry and cancellation handling, desktop touch controls and update size compatibility. Physical checkout hardware and phone installation remain unverified.

---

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
