# MGC YFC Operations

[Download the single Windows installer](https://github.com/m404ntfd/mgc-yfc-operations/releases/latest)

The installer offers **Server**, **Remote Manager**, or **Both**, with the required runtime bundled. Windows x64; no separate Python installation needed. It installs for the current Windows user.

## Store computer: Server

Choose **MGC YFC Operations Server**, then open its white-truck Start-menu shortcut. The server runs in a desktop window and can be minimized to the system tray. On that PC visit `http://localhost:8080` to create the first administrator. Add vehicles and employees in Settings. Phones use the staff-network address printed in the server window.

## Website Activity (prepared for the next application release)

In OFFICE, use **Global → Websites → Website reporting → Website Activity** for page-view counts and confirmed form submissions across Coast YFC, Thrift Mart and Binopoly. Administrators have access; other users need **View website page counts and form submission logs**. That permission also allows OFFICE access without a POS permission or a clock punch.

Filter by date (Central time, up to 366 days), website, page and form. Pages and Forms show totals; Submission list shows the submission time, site, page, form and reference, with 50 records per page. **Save counts (CSV)** exports the filtered page and form totals. This report contains no submitted answers or customer contact details. Counts begin with the new collection; historical Google Tag Manager data is not imported. Forms completed at outside services are not included. A donation form linked from a store site is attributed to the Coast YFC page where it is actually submitted.

Collection runs on the existing public Sites. The Coast YFC Site stores only anonymous page events and accepted form metadata in additive D1 tables. Retried events and form submissions are deduplicated. Existing Google Tag Manager remains in place. A failed analytics write never prevents a saved customer request from succeeding.

The Operations server checks `view_website_activity`, then exchanges a 45-second, single-use report grant with the fixed Coast YFC reporting endpoint. The website redeems it against the fixed Operations authorization endpoint; current permissions are checked again. Full login sessions and long-lived reporting keys are not shared. Report retrieval runs outside the server's global lock so the authorization callback cannot block other work. Collection needs no Operations update; viewing the report requires the next Operations server release and reopening OFFICE. No desktop installer change is required for this feature.

Website source revisions: Coast YFC version 59 (`4f805b0e9dca894c9c30e493a158d0deaded9683`), Thrift Mart version 19 (`f91399e8b174e0cc17d767127642f86aadcbc748`), and Binopoly version 11 (`7bf12fbea669a1c0378df4d85a4420bab14871c7`). Sites source project IDs are respectively `appgprj_6af0ae172db88191880aa2ca51b30df6`, `appgprj_6b00757235c08191bb0c72c3d48f1417`, and `appgprj_6b028f6aeb308191999e9a332507a354`. Use the Sites source workflow for future website changes; do not copy live credentials or databases into this repository.

Validation: `test_website_activity`, `test_website_activity_ui.py`, `test_web_assets`, and the Site's `lib/website-activity.test.mjs`. The OFFICE preview uses synthetic data. Existing Operations tables are unchanged.

## Communications Hub

After signing in, open **Communications Hub** in the section menu. Use **New message** to find someone on the team, or **Create group** to start a conversation with several people. Messages, saved items, and files stay on the store server. Only conversation members can view its messages and download its files (up to 3 MB per attachment).

New messages show an unread indicator and an alert inside the signed-in app. Mobile notifications are on by default. At first sign-in on a supported phone, tap **Allow notifications** to open the device permission prompt. You can turn mobile notifications off in **Communications Hub → Preferences** or use **Enable notifications on this device** there if you skipped setup. On desktop, enable notifications from the same Preferences screen. Keep **Show new message alerts** checked. Repeat on each computer or phone. Use the HTTPS staff address on remote devices. On iPhone or iPad (iOS/iPadOS 16.4 or later), add the site to the Home Screen and open it from its icon before enabling notifications. Supported desktop and Android browsers can also receive notifications after the app tab closes.

Use **Delete message** beside any message to remove it from your own conversation, saved messages, and files. Use **Delete** beside a conversation in the list, or **Delete conversation** at the top of an open conversation, to remove its current history from your own view. Confirmations explain what will be removed; canceling keeps your messages and drafts. Deletion follows your account across devices. Other participants keep their copies, and authorized administrators can still review all original messages and attachments. A new message brings a deleted conversation back without the old messages. Starting a new direct message to the same person also reopens the conversation without restoring its deleted history.

**Hide group** instead removes the group from your list and pauses its alerts without clearing your history. Restore it from **Hidden groups** to see the same history. Administrators can grant **Create and manage groups** in Roles. This permission lets a member rename a group and change its membership. Added members can see the group's existing messages. Deleting your own messages or conversations does not require this management permission and does not remove you from a group.

Upload a picture from **My profile** in the section menu. The submitted picture is visible to you and reviewers until approved, and your current approved picture stays in place while a replacement is pending. Administrators' own profile pictures are published immediately. Managers can manually approve their own submissions and those from staff below them from **Notifications**. Administrators can review all pending submissions.

Servers upgrading from an installation without Web Push need the full Windows installer. The server needs outbound HTTPS to the browser's push provider. Notifications contain a generic alert, and opening one takes staff to Communications Hub after sign-in. Signing out turns off push for that browser. For a source checkout, install the server dependency with `python -m pip install -r requirements-push.txt`.

Manage staff accounts and reusable permission sets in **Settings → Application Settings → Users**. Use the **Users** tab for accounts or the **Roles** tab for permission sets.

## Scheduling & Time Clock

**Employee Home** brings upcoming shifts, messages and requests together. Its Time clock card offers Clock in/out and Start/End break, with Open time clock at the bottom. Managers use the same layout with their permitted schedule and approval tools. Top menus and staff navigation adapt to desktop and mobile screens.

Open **Scheduling & Time Clock** from the section menu. Staff can view their own shifts and weekly hours in **My schedule**. The **Time clock** tab shows the current punch state, total time clocked in today and hours worked excluding recorded breaks. Use **Clock in**, **Start break**, **End break**, and **Clock out** to record time. Shifts, punches and weekly totals use the server's local calendar and time.

Administrators can assign **Create and edit staff shifts** or **Manage time clock work sites and geofencing** in Roles. Use **Manager schedule** to add, edit or remove shifts. In **Work sites**, save at least one approved site and its radius before staff punch in or out. Search for a U.S. work address, then check or adjust the center pin on the map. You can enter the radius in feet or meters. Address lookup uses the U.S. Census Geocoder, and the map uses OpenStreetMap. Set **Require location checks** per employee in **Settings → Users → Work assignments**. Employees without this setting enabled can punch without a location check. A previous global setting does not carry over. Staff must use the secure address and allow location access at the time of a geofenced shift punch. Breaks do not require location. The server stores the matched work-site name rather than the device coordinates.

Signed-in users have **Home** and **Time Clock** shortcuts below the connection status. DESK and **Time Clock** accept a shared four- or six-digit staff PIN without a username. Existing six-digit PINs remain unchanged, and leading zeros are supported. In **Employee profiles & access → Password & PIN**, an administrator or someone with password reset permission assigns a unique PIN. Time Clock PIN sessions are limited to one punch, and regular location rules still apply. Open the HTTPS staff address on remote devices.

The Sunday-first **Manager schedule** tab shows one row per employee with shifts, approved unavailability, time off, and weekly hours. Select a shift to edit it, or select the plus button in a day cell to add one. Managers can assign multiple jobs and work sites per employee in **Work assignments**. New shifts default to the employee’s primary job and work site. **My requests** lets employees submit recurring unavailable days and times or a date range for time off. An approved availability request replaces the previous weekly pattern. Administrators' own requests are applied immediately. Managers can manually approve or decline their own pending requests and requests from staff below them in **Review requests**. For approvals, a manager is anyone with **Create and edit staff shifts**. Requests from other managers go to administrators. Administrators receive all pending requests in **Notifications** and can review anyone's submission. Approved requests mark the grid and leave existing shifts in place for a manager to adjust.

In **Settings → Users → Employee Profile**, staff with **Edit user names** can set a unique sign-in username and legal first, middle, and last names, or use **Edit display name**. The employee can see their sign-in username and legal names in **My profile**.

Grant **Add time cards** to allow manual time cards for missed punches. Enter the employee, clock-in and clock-out times, any recorded breaks, and the reason. Manual entries appear in the administrator's read-only **Time card audit** and are included in payroll totals.

Grant **Edit time cards** in Roles to let managers correct clock-in, clock-out, and existing break times in **Time cards**. Each correction requires a reason. Administrators can review the actor, timestamp, and before-and-after values in **Time card audit**. Audit entries are read-only.

Grant **View and export payroll** through Roles to let a bookkeeper use **Scheduling & Time Clock → Payroll export** to preview a completed seven-day workweek and download a QuickBooks Online Payroll CSV. Choose the first day of your payroll workweek, your overtime threshold and how to count recorded breaks. Include staff on one pay schedule and choose overtime treatment for each. The preview flags scheduled shifts with no matching clock-in, missing clock-outs, open breaks, and worked shifts with no recorded break after the review threshold. Resolve incomplete punches before including those hours, and acknowledge scheduling or no-break flags after reviewing them. The payroll permission does not grant access to edit time cards. In QuickBooks, open **Payroll → Run payroll → Add from file**, upload the CSV, and review employee and pay-type matches before submitting payroll. This export covers weekly thresholds and recorded punches.

## Receipts & Accounting in OFFICE

Administrators and users granted **View all users' receipts** can open **Accounting → Receipts & Accounting** in OFFICE. This is the same workspace and data used by Operations, including reimbursement requests and receipt reports. Receipt images and PDFs open inside the signed-in application with **Save copy** and **Print receipt**. The PDF viewer is bundled locally; attachments are not sent to an external viewer. Receipt category changes remain administrator-only. Staff without the all-receipts permission continue to see only their own receipts in Operations.

If a desktop update cannot replace a program still held open by Windows, close other copies of that application or restart Windows before retrying. **Open installer log** is available after a recorded installer failure. The updater waits for the installed executable to be released, preserves its settings backup, and does not force-close other applications.

PDF previews require the PDF library included in the current full server installer. Update the server component through Computer Setup once to add it. A core web update without that library still supports image previews and PDF downloads; the PDF message explains how to enable preview and printing inside OFFICE.

## Other computer: Remote Manager

Run the same installer and select **MGC YFC Operations Remote Manager**. Enter the server IP/computer name and port (for example `192.168.1.50:8080`), test the connection, and sign in with a server administrator account. The native panel manages status, complete backups, restart and GitHub server updates. Schedule/account editing opens in the default browser and requires a separate browser sign-in.

## OneDrive backup

On the server, sign into OneDrive. In **Settings → OneDrive backups & recovery**, enter a folder inside that computer's OneDrive (a suggested path appears if Windows provides one), enable hourly backups, save, and click **Back up to OneDrive now**.

Each ZIP contains the schedule database (appointments, accounts, vehicles and audit history), GitHub updater settings and backup settings. The latest 90 archives are kept. Backups run hourly while the server is running. Failures and the last local save appear in Settings. A local save does not prove cloud sync: confirm OneDrive shows the file synced. Copying live database files into OneDrive is not used.

## Recovery on a replacement PC

1. Install the Server with the same installer and sign into OneDrive.
2. Download a complete backup ZIP locally from OneDrive.
3. Choose **Exit server** from the truck tray menu. Open **Restore MGC YFC Operations Server** in the Start menu.
4. Select the ZIP and confirm replacement. Current data is kept in a local safety folder first.
5. Start the server and sign in using an account from the backup. Reconnect and enable the new PC's OneDrive folder in Settings.

## Existing 0.2 users

Use **Exit server** (or close the old console) and keep a separate copy of `data/`. Install the Server into the existing program folder, or copy `data/` into the new installation folder while the server is stopped. This one-time installer upgrade adds the launcher, renamed shortcuts and restore tool. Later server code updates can use Settings or Remote Manager; updating the Remote Manager/installer requires rerunning the latest unified installer.

The legacy update asset remains named `Store-Dispatch-Update.zip` for compatibility. Program code updates do not overwrite customer data. The uninstaller leaves runtime-generated data and external backups in place.

## Operating limits

Use trusted staff networking only; local HTTP is unencrypted. Do not forward the port to the Internet. Remote Manager cannot turn on a PC or start a stopped server. Keep the server awake; optional automatic startup occurs after Windows sign-in, not before. The installer is unsigned. OneDrive must be running and signed in to sync the backup folder.

Run `python -m unittest test_server test_updater test_remote` for API, update, access-control and backup/restore tests. CI also builds the Windows executable/installer, checks GUI startup and tests an installed server with bundled Python.

## Administrator password changes and server updates

Server interface: **Settings → Employee accounts → Change password**. Remote Manager: **Change a user’s password**. Select the user and enter/confirm the new password. This signs the affected user out on all devices; administrators changing their own password sign in again too. Passwords are never shown in the activity log.

The server navigation includes **Update server**, which checks GitHub and offers installation when a newer release is available. The Server install also adds a **Manage or Update MGC YFC Operations Server** Start-menu shortcut with native update controls pointed at localhost. If using a custom port, edit the address before connecting.

Use the unified installer to update Remote Manager itself; the server-update action updates server code only.

## Server tray behavior (0.6)

The white box-truck icon identifies the server on the desktop/taskbar and in the tray. Minimize, X, or **Minimize to tray** hides its window without stopping scheduling. Double-click the tray icon to reopen; right-click for schedule, management/update controls, or **Exit server**. Exit asks before stopping the server. If the icon is hidden, expand the taskbar's hidden icons.

Install the full 0.6 installer once to add the tray executable. The code-only updater does not replace desktop executables. Logs are under `data/server-console.log`. Tray operation still requires the Windows user to remain signed in and the PC to stay awake.

## Command-window tray support (0.7)

Use **MGC YFC Operations Server Console** in the Start menu, or the existing startup batch file. This opens a dedicated command window with the white truck icon. Minimizing it sends it to the system tray without stopping the server; double-click the tray icon to restore it. The console X is disabled; use the tray's **Exit server** command for safe shutdown.

The graphical **MGC YFC Operations Server** shortcut remains an alternative. Only one server mode can run at a time. The Console shortcut uses classic Windows Console Host without changing the system-wide Windows Terminal preference. A raw developer command such as `python server.py` does not use the tray host.


PHONE / MOBILE SCHEDULE
After updating the running server to 0.8.0 or later, connect phones to the same staff Wi-Fi and open http://SERVER-IP:8080/mobile (use the network address shown in the server window). Sign in with an existing employee account. Create the first administrator locally on the server if needed, then add vehicles and employee accounts in Settings.
The phone view shares the same live schedule: add Pickup or Delivery, choose date/time and vehicle, enter customer/address/items, edit or remove appointments, search, and filter by vehicle/status. Call and map buttons open the phone's dialer/maps website. Maps require internet access. Updates refresh every 10 seconds and when returning to the browser. Unsaved form entries are not shared. If connection is lost, a warning appears; no offline saving is supported.
Bookmark /mobile or use the phone browser's Add to Home Screen option. No phone app or Remote Manager installation is required. The Windows server must stay awake and running. Use staff Wi-Fi with local device access (guest networks may block it). Allow the server's TCP port through Windows Firewall on the private store network if needed; do not expose it to the public internet. This is for local-network access; road access is not configured.

Version 0.8.1 appointment forms require a phone number and split addresses into street/city/state/ZIP. Select one or several employees from the checkbox dropdown. Existing free-text addresses and assignments remain intact; older addresses need their city/state/ZIP completed when edited. Remote Manager → Manage employees adds/removes employee accounts; removing an employee revokes their sessions but preserves appointment history. Install the 0.8.1 unified installer on Remote Manager PCs for that native feature; server update alone updates the browser and backend.


### Scheduling navigation and job sections

Application Settings → Jobs defines the job sections in Scheduling. Existing job names from employee work assignments and saved shifts are included automatically. Managers with Create and edit staff shifts permission can maintain this list; jobs still used by employees or saved shifts cannot be removed. Assign multiple jobs to employees in Users → Work assignments.

The manager Scheduling screen is available in desktop view (automatic layout at 1024px or wider, or the explicit Desktop layout preference). Employees can view My Schedule on mobile. Each assigned job lists the employee; a shift in another job appears as a lighter dashed reference, excluded from that section’s shift count and hours. Employee schedules show each actual shift once and include scheduled weekly hours, shift count, and actual clock totals.

Time Clock remains a standalone button. My Timekeeping contains My Schedule, My Requests, My Availability, and My Timecards. Manager Functions and Time Clock Setup show only permitted actions. The header Menu contains profile, starting-page, and settings utilities.

Copy week copies shifts starting in the source Sunday–Saturday week to a different Sunday–Saturday week. It preserves local times, jobs, work sites, and notes. An overlap or changed assignment cancels the entire copy; existing shifts are never overwritten. Availability and time-off requests are not copied. The manager grid shows approved and pending restrictions separately, including optional partial-day time off. Compact pickup/delivery bars use the dispatch colors and are shown only with dispatch schedule access.

Validation: `python -m unittest test_workforce test_schedule_redesign`, `python test_workforce_ui.py`, `python test_schedule_redesign_ui.py`, and `node --check static/app.js`. Set TEST_CHROMIUM to use an existing Chromium test executable and TEST_ARTIFACTS for optional browser screenshots.


### Connections before updating

Administrators can see signed-in connections on Application Settings → Updates. The panel refreshes every 15 seconds while open and shows the user, client type, recent activity, and last contact. Separate tabs and devices are counted separately; the administrator’s current connection is identified and excluded from the blocker count. Active Time Clock PIN sessions also block installation until the punch completes, the user exits, or the PIN session expires.

An idle or unconfirmed connection is not proof that work has been saved. Ask users to save their work and sign out or close all application tabs. Unconfirmed connections remain blockers until closed, signed out, or expired. Reconnecting with the same browser and signing out clears its session. The panel never offers a forced sign-out. Guest forms and disconnected/offline work cannot be assessed by this list and require a separate check by the administrator.

The server checks connections again inside its request lock before downloading an update, so a login after the displayed status was checked still blocks installation. Pending writes finish before the check; new writes are rejected once restart begins. The current administrator must save their own work before confirming installation. The browser disables Install if connection status cannot be refreshed. Connection names are administrator-only; all installation routes retain their existing permission checks and enforce the server-side blocker.

Presence is held in memory and reports status only, without form contents or session tokens. No timecard or reservation records or schemas are changed by this feature. Tests: `python -m unittest test_update_connections test_data_integrity test_updater` and `python test_update_connections_ui.py`.

## Users, roles, and settings navigation

Settings opens a responsive tile menu. Select a category and tile to open its controls, then use Back to settings to return. Tiles follow existing permissions and the app's light/dark appearance.

Edit user separates Properties, Role, Personal, and User view. Role assignment uses existing shared permission roles. User view previews available sections from the selected access; it does not sign in as that employee. Personal edits use the existing account-identity service and retain the account's links to historical records.

Roles has Properties and Permissions tabs. Search or filter permissions by category; Enable shown and Disable shown affect only visible permissions that the signed-in manager may change. Saving retains permissions hidden by a filter. Cancel changes reloads the saved role. Existing individual access remains intact and can be edited separately by an administrator; simply opening or saving an unchanged role selection does not rewrite individual permissions.

This redesign adds no database migrations or changes to timecard/reservation storage. Browser regression coverage includes preserved individual grants, shared-role filtering, restricted role managers, personal details, mobile/dark layouts, and unchanged sample reservations, attachments, and open timecards/breaks.

## Coordinated updates and automatic shift saves

Use **Notify users & update when ready** after checking for an available release. Confirm the requesting connection's work is saved. That connection is excluded; other browser tabs and devices are independent participants. A headerless login/bootstrap connection is adopted by its first identified browser connection so it is not counted twice.

The update downloads and verifies in the background. Other signed-in users receive a popup they can minimize to **Update pending** in the header while finishing their current task. Leaving the current page requires acknowledgement. Navigation is held while a form or save is unfinished; the user must save or explicitly finish/discard that task first. Once acknowledged, the connection is paused and the server rejects further writes from it. New sign-ins are held until the update finishes or is canceled. Active Time Clock PIN users can finish their punch/exit or acknowledge the notice.

The requester sees who is finishing, ready, or unconfirmed. Connections with no interaction for the configured timeout are inactive and no longer delay installation. The default is five minutes. Explicit sign-out/closing ends that connection's participation; other open tabs still count. The requester can cancel during the waiting phase. An authenticated administrator in the trusted local server program can override waiting users after an explicit warning; the override is recorded in the audit log. Guest activity is outside the signed-in list and must still be checked separately.

After every remaining connection is ready, the server uses its existing verified update, backup, restart, and rollback path. A private completion receipt lets the requester and waiting users see success or failure even after the restart signs them out. Keep the page open. Acknowledgement is an explicit confirmation that work is saved; the app cannot infer completion of tasks outside its forms.

Valid shift-form changes save automatically after a short typing pause. The form shows saving, saved, or unsaved status. Invalid/incomplete edits remain in the form and block acknowledgement. Save & close retries failures; Done also waits for saving. Discard unsaved edits does not undo already saved changes. A small additive `work_shift_save_receipts` table makes retries idempotent, so losing a response cannot duplicate a shift or apply the same revision twice. Existing shifts retain their revision/conflict checks; timecards, reservations, their identifiers, audit records, and attachments are not rewritten.


## Activity and the native server controller (0.39.3)

The server program's Administration tab shows active and inactive connections. Its trusted local administrator session is control traffic and is never counted as an active user. Browser and remote-controller interactions count as activity; automatic polling does not. A user becomes inactive after five minutes by default. Administrators can change this to 1–120 minutes under Application Settings → Connection Activity. The setting is stored in the database and included in backups.

The native **Notify users & update when ready** button uses the same popup/acknowledgement workflow as browsers. The local-only **Override waiting users & install anyway** action bypasses activity and acknowledgement gates, but never bypasses checksum verification, backup, data preservation, or rollback. It requires the native local administrator session and the server controller's secret on loopback; a browser administrator or remote controller cannot invoke it. Inactive users and overrides may interrupt unsaved work, so coordinate with staff when practical.

Use the full 0.39.3 Windows installer to replace both the server executable and its embedded controller. The in-app ZIP updates web/server code only. Exit the server through its tray menu, run the installer over the existing folder, and restart; do not uninstall or delete the data directory. The same installer also offers the standalone Remote Manager component.


## Separate Point of Sale 1.0.0

The separate Windows POS installer connects to Operations 0.39.4 or later at `/pos`. See [POS installation and features](POS-README.txt). It shares accounts and data with Operations, with links to Time Clock, Reservations and Paging. Credit cards will be added in future updates.

## Desktop window layout

Installed DESK, OFFICE and STORE OPS windows fill the available desktop from launch, including sign-in. Minimize and Close remain available; resizing and restoring to a smaller window are disabled. Reopening a minimized app returns it to full desktop size. DESK's administrator exit approval and all applications' unfinished-work protections still apply. This change requires updated desktop installers; a server-only update does not change existing desktop windows.

In installed DESK, **MORE → Minimize lock** lets an administrator or user with **Manage DESK minimize lock** turn off Minimize for that computer. The default is off. Saving takes effect immediately and remains in effect across sign-outs, restarts and updates. Close (X) continues through the same exit-passcode and unfinished-work checks as **Exit POS**. The dedicated permission can be assigned through OFFICE's user or role permissions; it does not grant permission to change the administrator exit passcode.

## Connection dialog (v0.67.0)

DESK, OFFICE and STORE OPS show the three-rings mark and a seven-segment bouncing indicator while checking startup, sign-in and desktop registration connections. The default timeout is 10 seconds. Administrators configure 1–120 seconds in **OFFICE → System → Computers & versions → Server connection**. The setting applies to all three applications. After the first successful password or staff PIN login, each application saves the server setting locally. Each new load with a valid session refreshes it, as does reconnection after an outage. Until the server responds, the last saved value remains in use. **Configure Server Connection** displays the saved timeout and provides the server address and existing administrator registration flow. The native startup window uses the last saved application colors; a new installation starts with the default colors.

On failure the logo remains above **Can Not Connect to Operations Server**, with **Retry Connection**, **Configure Server Connection**, and **Log Out**. Retrying only checks connectivity; it does not repeat a password submission, sale, payment or other business operation. An offline browser logout is completed on reconnection before restoring an authenticated screen. Existing work protections and DESK exit-passcode requirements remain in place. Client preferences are separate from computer identity and business data. The shared server policy uses one new settings table and records administrator changes in the audit log; existing operational records are not rewritten.
