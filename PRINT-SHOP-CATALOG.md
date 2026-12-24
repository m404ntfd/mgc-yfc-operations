# Print Shop catalog and ZIP guide

In OFFICE open Products → Print Shop website. Existing OFFICE and Manage POS access applies. Each record has an ID, display order and inclusion switch. Save draft keeps the current public version. Preview includes hidden drafts and disables request submission. Archive keeps records for restoration. The public snapshot changes only after Publish website and confirmation. Check the inclusion settings on linked categories, collections and modifier groups before publishing. The original retail shirt listings and checkout prices are separate and stay unchanged.

Use + New product to start a draft. Starter package and T-shirt pricing open their original catalog entries when available. Save the draft, reopen it and select Preview item to check the customer view. Back to editor returns to that record. Preview opens the full draft storefront.

## Prices and requests

The three contractor packages need their actual contents entered and verified. Component quantities must add up to the package quantity. Extra charges for substitutions apply per package. Each option charge applies per unit. Quantity tiers replace the base price at the matching threshold. Multiple sizes and designs for one catalog ID count together toward the tier and minimum. Different products have independent minimums. A blank price means quote only. A service price is per print. The default shirt prices come from the prior website's example picker. Verify them before publishing. Changes to a verified record or its modifier groups require another verification.

Customer requests go to the existing pickup board and to Customer requests in OFFICE. Save review records the internal response and status. Staff contact the customer separately. Artwork attached by a customer is available to authorized order managers through the existing board. Production artwork belongs to the OFFICE catalog and is never included in the public catalog or preview. No card payment, sale or shipping transaction is created by the website.

## ZIP interchange, version 1

Choose ZIP tools → Export draft ZIP for a complete example. Treat exports as confidential because they include production files. The sample ZIP supplied for review has no private files. ZIP tools → Validate & preview checks the file before import. Matching IDs require explicit replacement. Use a new unique ID and name to add a similar record. IDs must be lowercase letters, numbers, underscores or hyphens and start with a letter or number. Only same-kind replacements are supported. Replacing a record resets its inclusion switch. Unrelated records remain unchanged. Import never publishes.

Place catalog.json at the root, encoded in UTF-8. Use a JSON object with schema_version equal to 1 and a records array. Include referenced categories, collections, modifiers and targets in the same ZIP. Use whole cents for all money values and whole numbers for quantities. For example

```json
{
  "schema_version": 1,
  "records": [
    {"id":"example-tees","kind":"category","name":"Example tees","sort_order":1,"visible":false},
    {"id":"example-fit","kind":"modifier","name":"Fit","options":[{"label":"Regular","extra":0},{"label":"Tall","extra":200}]},
    {"id":"example-tee","kind":"product","name":"Sample tee","categories":["example-tees"],"groups":["example-fit"],"price":null,"upload":true,"description":"An example quote-only shirt","seo_title":"Sample tee","visible":false}
  ]
}
```

- Common fields include id, kind, name, description, sort_order, visible, archived, image, seo_title and seo_description. Record kinds are product, category, collection, package, service, modifier, banner and page. A banner can point to a record using target. The first visible banner is the hero.
- Products, packages and services can use categories (including collections), groups, price, minimum, color, upload, tiers, mockups and artwork. Each tier has qty and price. Each mockup has label matching a color option and image. Groups reference modifier records with options of label and extra. The original selector uses color, tee-size or size, and tee-placement or location. Keep these IDs for the original controls.
- Package quantity is the piece count. Each components row contains label, qty, optional substitution and extra. verification_required can protect additional proposed products. Verification is recorded in OFFICE and cannot be granted by ZIP.
- Store pictures under images/ and private production files under artwork/. Use simple filenames with letters, digits, hyphens, dots or underscores. Never reuse a path for changed bytes. Pictures must be still JPEG, PNG or WebP up to 16 megapixels. Production files may be PDF, SVG, AI, EPS, JPG, JPEG, PNG, PSD, TIF or TIFF.
- Use standard stored or deflated ZIP files. The working catalog is limited to 1,500 records, 3.5 MB of JSON, 500 files, 8 MB per file and 256 MB of combined media. ZIP uploads may be up to 256 MB both compressed and expanded. Allow room for the catalog manifest when planning a single ZIP round trip. OFFICE uploads in 3 MB parts and removes the temporary file after import or 15 minutes of inactivity. No encrypted archives, scripts or extra files. A preview error leaves the catalog unchanged.

## Preview and deployment

The server provides /print-shop and the authorized /print-shop?preview=1. The storefront files are static/print-shop.html, static/print-shop.js and static/print-shop.css. For future hosting on yfcprintshop.coastyfc.com, serve the HTML as the site entry point and the two companion files at the root. Preserve logo.png. On that hostname the site reads operations.coastyfc.com/api/print-shop/store and its images and submits to the existing pickup route. OFFICE previews run on the Operations origin. Confirm the public gateway allows the new store and images paths before switching the site. Keep the original website in place until approved. No deployment or data migration is part of this preview.
