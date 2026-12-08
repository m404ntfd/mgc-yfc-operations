# Native OFFICE employee and role settings — v0.75.0 release candidate

Requested December 2, 2026. Scope confirmed: the remaining Employee profiles & access and Roles & permissions pages should match OFFICE. The existing native Store Ops Settings pages were audited. Full timekeeping, receipt workspaces and separate onboarding work remain outside this redesign.

## Implementation

- OFFICE navigation routes `roles` and `user-setup` through the native settings renderer, without an Operations iframe. Legacy `/office#retail-roles` entry and the user directory's Edit user buttons reach the same native screens.
- Roles: searchable directory, role name, assignment count, grouped/searchable permissions, enable/disable shown, Save/Discard and dirty-work protection. Filtering never changes stored access. Locked permissions remain intact for delegated role managers.
- Employee profiles: searchable shared directory, Profile, Access, Work assignments and Password & PIN sections according to existing permissions. Login/legal names, contact details and display name have independent Save/Discard controls.
- Role assignments and individual permissions continue using the existing shared APIs; changing to a role retains the prior individual permission record. Administrators retain full access. Personal fields and PIN controls remain restricted by their existing permissions.
- Work assignments retain jobs, sites, primary choices and location checks. Password/PIN fields are cleared after saving and never retrieve an existing secret. Profile ID, timecard and reservation relationships are unchanged.
- All settings use the current OFFICE theme, responsive fields, clear action bars and existing navigation. No migrations or authorization rule changes were introduced.

## Validation

- `test_office_roles_ui.py`: opening/filtering does not write roles; Save/Discard and navigation guards; preserving permissions outside the active filter; new role creation; assignment preservation; limited-role manager controls; stale-load cleanup; 20 theme/mode combinations and mobile layout.
- `test_office_employee_ui.py`: contact and identity persistence, discarded edits, role assignment/removal, individual access, work assignments, PIN set/clear, password reset, display-name changes retaining profile ID, permission-limited views, native directory links and 20 theme/mode combinations. Synthetic open punches/breaks and operational history remain intact.
- Existing OFFICE security/report, user-editor/report/PIN, native Store Ops Settings and role API/asset tests cover integration regressions. All tests use isolated data. No live employee records or credentials are accessed.
- Previews: `output/preview/native-office-security/` (ignored by Git).

The owner authorized publication with the preset-only dispatch refinement in v0.75.0. The populated v0.74.0 upgrade, backup, repeated startup and rollback checks passed locally, including existing PINs, role assignments and employee details. The release workflow must pass before publication. Onboarding remains separate.

## Four-digit staff PIN follow-up

DESK, OFFICE PIN management and the shared Time Clock now accept exactly four or six ASCII digits. Existing PIN hashes and account relationships are untouched; leading zeros are retained. Duplicate PIN prevention, reset permissions, secure-connection checks and the shared failed-attempt limit remain in place. Backend tests verify both lengths, matching-prefix PINs, malformed values, duplicates, lockout and unchanged open timecards/breaks. Browser checks cover saving a four-digit PIN in OFFICE and DESK keypad sign-in, with six-digit sign-in retained.


## STORE OPS sign-in and navigation — December 8, 2026 (v0.77.0)

- STORE OPS opens on staff PIN sign-in with a touch keypad; username/password is an explicit alternative. First-account setup and OFFICE sign-in retain their existing flows. Existing four- and six-digit PINs, HTTPS checks, failed-attempt protection and account permissions are reused.
- A shared bottom Sign out action is available on every signed-in STORE OPS page and the starting-page chooser. Unsaved edits require confirmation; an active save/upload must finish. Signing out never clocks an employee out or changes saved operational records.
- OFFICE > Staff > Users & permissions > Employee profiles & access > STORE OPS start sets an employee's default screen and whether they may choose. Their choice lasts for the server's calendar day. Settings use the stable employee profile ID, revision checks and audit entries.
- Native Roles & permissions includes STORE OPS page checkboxes for Dispatch, Paging, Receipts & Accounting, Dashboard, Employee Home, Communications Hub and Settings. Existing action permissions remain enforced by their APIs; page choices control STORE OPS navigation and do not remove access in OFFICE. Administrators retain all pages. Legacy roles keep their previous page availability until edited; older clients cannot erase page choices when saving action grants.
- Additive `ops_role_pages` and `ops_start_settings` tables preserve existing data. A removed default falls back to an available page; a role with no available pages shows a clear message and Sign out.
- Validation: isolated API tests, PIN/password browser flows, unavailable-page and direct-link guards, desktop/mobile layouts, per-page sign-out, native OFFICE Save/Discard, day rollover, role delegation, username changes and repeated startup. Populated migration checks retain open timecards/breaks, reservation IDs/statuses/attachments and audit records. Existing native role theme checks and STORE OPS management/update checks passed. Packaged assets were verified. No production data was used or changed; onboarding remains separate.
