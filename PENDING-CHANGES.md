# Pending changes since v0.88.0

See RELEASE-NOTES.md for the published alerts, order station, employee scheduling, update and data preservation changes.

## STORE OPS

- Centered Exit STORE OPS and Keep working with equal padding and stacked buttons on narrow screens. Balanced shared glass-theme dialog buttons across STORE OPS, OFFICE and DESK. Checked popup button rows across all ten themes, light and dark modes, and desktop and phone sizes.

## DESK

- Removed text shadows from group and item buttons and the OFFICE layout preview. Labels, counts and prices use contrasting text for the button color.

- Fixed the MORE menu appearing behind register notices in glass themes. Added browser checks for header controls and MORE, Credit/Advances and Thrift Store Tools across all DESK themes in light and dark modes at three desktop sizes.

## Operations Server

- Print Shop drafts, published snapshots, private assets and request reviews use additive tables. Existing shirt listings remain unchanged. Server validates options and totals, combines quantities per product, and sends new requests through the existing pickup board.

## OFFICE

- Products → Print Shop website adds catalog editing, duplication, archive/restore, visibility and ordering, reusable choices, price tiers, package contents and substitutions, pictures, color mockups, private production files, draft preview, verification and ZIP interchange. Customer requests can be reviewed and annotated separately from production.
- Initial hidden drafts include nine categories, six YFC merchandise concepts, three unverified contractor packages and the proposed bring-your-own service. The custom tee picker uses unverified sample pricing from the original website.

- Products still opens Items & pricing first. Print Shop website is the adjacent tab. Verified full OFFICE navigation and connected preview after restoring the default.
- OFFICE catalog shortcuts open a new product, the Starter package or custom shirt pricing. Preview item opens the saved customer view and returns to the editor. Tested product creation, package edits and private preview against an isolated server.

## Print Shop website

- Shirt and print placement prices now follow the same quantity tiers as the cart. Verified 12 youth and adult shirts with a sample tier and size surcharge, and confirmed the public catalog stayed unchanged. Four targeted server tests and the OFFICE and storefront browser check passed.

- Prepared an unpublished storefront with the official logo, navy, aqua, gold and YFC red. Kept the original shirt layout with color preview, placement prices, repeatable size rows, uploads and cart. Added search, collections, quotes and price matches. No website switch or payments.

## Release review

- Print Shop checks passed for ZIP validation, drafts, privacy, price verification, multi-size totals, existing pickup, retail checkout, order manager and web asset limits. Verified the isolated OFFICE editor, desktop and mobile preview, upload and cart with sample data. Before launch confirm actual prices, contents, artwork and public hosting. See PRINT-SHOP-CATALOG.md.

v0.89.0 release authorized. The populated v0.88.0 upgrade, backup, restart and rollback test passed. Keep the current customer website until the new server is installed and live pricing can be verified. The existing catalog returned no listed products during preflight.
