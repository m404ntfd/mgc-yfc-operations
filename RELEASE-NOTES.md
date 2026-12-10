# CoastYouth Retail Website Activity — v0.81.0

OFFICE now includes Website Activity for Coast YFC, Thrift Mart, and Binopoly. Authorized users can review visits by site and page, confirmed form-submission counts, and a submission list in the normal OFFICE theme.

## Website reporting

- Open **Global → Websites → Website reporting → Website Activity**.
- Filter by date, website, page, and form. Reporting dates use Central time.
- Review page counts, form counts, and a paginated list showing when and where a form was submitted, its form name, and a reference.
- Export page and form totals to CSV.
- Administrators have access. Other users need **View website page counts and form submission logs** in their permissions; this permission also allows OFFICE access without clocking in or needing POS access.
- The report uses OFFICE's current theme and adapts to mobile screens.
- OFFICE search results stay inside the available screen height when navigation wraps on smaller displays.

## Collection and privacy

- Website tracking is published on all three sites. Counts begin with this deployment; historical traffic is not imported.
- Confirmed submissions are counted after their existing save succeeds. Repeated processing of the same submission does not count it twice.
- Website Activity contains counts and submission metadata only. It does not copy submitted answers, customer contact details, raw IP addresses, or URL query strings into analytics.
- Forms handled entirely by external services are not included. A link from Thrift Mart or Binopoly to a Coast YFC form is reported under the Coast YFC page where the form is submitted.
- Report access requires a signed-in, authorized Operations account. Access is rechecked for each request, and report rows are cleared on sign-out.

## Installation and data preservation

Operations Server / Server Admin / Computer Setup: **0.81.0**. The all-in-one includes DESK **1.27.0**, OFFICE **1.23.0**, and STORE OPS **1.10.0**. Desktop launcher versions are unchanged because this update is supplied by the Operations server.

Update the actual Operations server in its existing installation and data folders, then fully close and reopen OFFICE. Clients already running the listed desktop versions do not need a separate launcher reinstall for Website Activity. Publishing does not install or restart the live server.

This update does not replace operational records. Existing sales, reports, timecards, open punches and breaks, reservations, attachments, receipts, allocations, employee identities, permissions, terminal registrations, texting credentials, and message history are retained. Website analytics use separate, additive website tables.

Release checks cover report permissions, filters, pagination, exports, themes, mobile layout, and populated upgrades with backup, repeated startup, and rollback. Testing uses synthetic records and sends no real customer texts or form submissions.

The customer survey remains an unpublished preview. Onboarding remains separate, and Clover card payments remain disabled.

This release continues the authorized unsigned approach while Microsoft publisher signing is pending. The version-specific exception is limited to v0.81.0; Windows protection settings remain enabled.
