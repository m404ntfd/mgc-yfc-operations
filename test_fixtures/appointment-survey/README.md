These public survey assets match Thrift Mart website source commit
`2f0f0b25a9ec3457a37b14bc7a5c50f0e66d588e`, published as Site version 20.

The browser integration test intercepts every request and serves these files
against an isolated Operations database. SMTP is mocked. It never contacts a
customer, submits production feedback, or navigates to a live review service.

Keep this fixture aligned with the website when changing the public survey.
