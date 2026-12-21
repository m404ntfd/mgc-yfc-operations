# Pending changes since v0.90.0

Published v0.90.0 from 320bbde. See RELEASE-NOTES.md. All release checks passed including the populated v0.89.0 upgrade, backup and rollback.

## Print Shop website

Website version 7 is live on yfcprintshop.coastyfc.com. The public storefront offers shirt customization and quote inquiries while the catalog is empty. Desktop and phone checks passed with simulated catalog responses and submissions blocked.

## Follow-up

Verify the upgraded Operations server exposes the public store endpoint, then confirm prices and contents in OFFICE before publishing any products. No live listings were available for price verification at launch.

## STORE OPS mobile sign-in (unpublished)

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
