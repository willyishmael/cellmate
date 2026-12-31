# Plan

Approved by William on 2026-11-30. Sections follow the PR order. Steps are tracked in [PROGRESS.md](PROGRESS.md).


## PR 1: Tests
- pytest suite on small sample workbooks (William will provide samples).
- `requirements.txt` and a CI workflow that runs the tests.

## PR 2: Wrong-number bugs
- **Missing dates:** before processing, check that the selected start and end dates exist in the manual report and the HRIS export. If not, cancel and tell the user which file to fix. Today the app silently processes every column instead. The overtime manual report is not checked: it has one row per overtime entry, so the period's first and last days may have no row.
- **Overtime employee blocks:** in the overtime report, each employee is a block of rows. The ID and name are only in the block's first row. The report is edited by hand: the NO column may be empty or out of order, and merges may be missing.
  - Today the app carries the last ID it saw down to the rows below, but only from rows with an overtime entry. A block whose first row has no entry is credited to the previous employee.
  - Fix: the ID is the checkpoint. Every row with an ID starts a new employee, and rows without an ID belong to the employee above. The NO column and merged cells are not used.
  - Stop before saving, saying which sheet, row and column to fix, only when:
    - the first data row has no ID (the report, or the template's Data Start Row or Employee ID Column, is wrong). A sheet with no data at all is skipped.
    - a row has a different employee's name but no ID (the ID was forgotten).
- **Overtime Keterangan carried to the next employee:** the Keterangan is carried down to rows without one, but isn't cleared when a new employee starts, so a note can show on another employee's row. Fix: clear it at each new ID, like the ID and name. Within one employee's rows it is still carried down.
- **Blank name in the attendance report:** a row with an ID but no name crashes Extract with an unclear error. Stop instead, and say which sheet and row to fix.
- **HRIS dates without a year:** the HRIS export writes dates as "26/11", and the app fills in today's year. Take the year from the selected period instead: a month before the start month belongs to the next year. Dates that already have a year are unchanged.
- **Days with HRIS data but no manual data (attendance, overtime and OPTDRV compares):**
  - Why: William checks the manual reports against HRIS every day. Every day where the two differ must be in the output, including a day where only one side has data.
  - Today: a day with manual data and no HRIS data is listed. A day with HRIS data and no manual data is not listed. Fix: list it too.
  - Add a row when all three are true:
    1. The employee is in the manual report. Employees missing from the manual report are not listed here (PR 7 covers them).
    2. HRIS has a value for that day.
    3. The manual report has no value for that day:
       - Attendance: the cell is blank. (cek, SKORS and other unknown codes are already listed today, with Manual empty.)
       - Overtime: the employee has no overtime row for that day, or the row's hours can't be read (e.g. "3" without a multiplier).
       - OPTDRV: the cell is blank.
  - No row when both sides are empty. Exception: an attendance cek or SKORS cell with HRIS empty stays listed, as today (the timesheet still needs checking).
  - The new row:
    - Manual: empty.
    - HRIS: the HRIS value.
    - Difference: attendance FALSE, as for other days that don't match. Overtime and OPTDRV: 0 − HRIS (HRIS 6 gives -6). Never empty.
    - Tanggal, Employee ID, Nama Karyawan: from the manual report.
    - Status, Overtime, Time In, Time Out, Keterangan: empty. Except OPTDRV, which keeps its fixed Status "Hadir (H)", Time In 07:00 and Time Out 19:00.
    - Position: next to the same employee's rows, in date order. Overtime: after the employee's existing rows, or where the employee's block is in the report if they have none.
  - Rows the compares output today stay exactly the same, in the same order.
  - Examples from the test files: KARYAWAN 03 on 11/12 (attendance, HRIS "Cuti (C)"), KARYAWAN 12 on 05/12 and KARYAWAN 17 on 09/12 (overtime, HRIS 6), DRIVER 04 on 05/12 (OPTDRV, HRIS 7.5).

## PR 3: Shared page
- Move the code duplicated across the three track pages into one shared base page.
- **Compact file slots:** replace the large stacked drop boxes with one slim row per required file: label, filename (or "Drop or browse"), a tick when loaded, and a clear button. Each row accepts a drop or a click to browse, so a procedure needing 4 files stays tidy.
- Slots per page (a note shows under the slot label). There are two HRIS exports: HRIS Attendance (Kehadiran) and HRIS Overtime (Rekap Lembur).
  - Attendance: Attendance, HRIS Attendance (note "Compare only").
  - Overtime: Overtime, HRIS Overtime (note "Compare only").
  - OPTDRV Overtime: OPTDRV Overtime, HRIS Overtime (note "Compare only").
  - Department check (PR 7): Attendance, Overtime and OPTDRV Overtime (both noted "optional"), HRIS Overtime.
- **Save template bug:** Save stores empty settings when the form check fails, wiping the template. Stop instead, like New Template does.
- Keep the Period dropdown in the shared date widget (on every page; not connected to the dates yet). Remove the OPTDRV Overtime page's duplicate copy.
- Delete the old drop area widget once no page uses it.
- **Dark mode:** file slots and the App Info update status use colours that suit light and dark mode, and switch when macOS does.

## PR 4: Log panel
- A log panel at the bottom of every page showing processing logs and errors, also written to a log file.
- The settings form scrolls, so the pages still fit a small screen with the log panel (issue #5).
- **Rows outside the period:**
  - Why: a date typed with the wrong month or year in the manual report is skipped without a word today.
  - Overtime report: list every filled-in row (shift or overtime typed) whose date is outside the selected period (sheet, row, employee, date).
  - Attendance and OPTDRV Overtime reports: list date header cells that aren't a date, or don't follow on from the previous date (e.g. a wrong year in the middle of the period).
  - Warn only; the run still goes ahead.
  - Shown as warnings in the log panel, and so also in the log file.

## PR 5: Page layout
- Why: the settings form takes most of the page, and long filenames are cut short in the file slots.
- Where: the shared base page and the file slot, so Attendance, Overtime and OPTDRV Overtime change together.
- When: before PR 6 and PR 7, so the HRIS template picker and the department check page are built into the new layout.
- Mockup approved by William on 2026-12-17.
- Changes:
  - **File slots:** the label (and its note) on the first line, the filename on its own full-width line below. The tick and ✕ stay at the right of the first line. A long filename wraps onto a second line; only a name too long for two lines is shortened in the middle. The file slots scroll if the window is too short; Extract and Compare stay fixed below them.
  - **Width:** file side and settings side half and half (now 2:3).
  - **Labels above their boxes,** so the full labels fit two boxes per line.
  - **Dates:** Period on its own line, then Start Date and End Date side by side.
  - **Number fields:** two per line, columns first, then rows (e.g. Employee ID Column, Employee Name Column, Company Code Column, Row Counter Column, Data Start Row, Date Header Row). Placeholders "e.g. 5".
  - **One height (34 px)** for the template dropdown, Save, New, Period, the dates and the number boxes. macOS ignores the height of its own dropdowns and date pickers, so these controls are drawn by the app: rounded border, a simple arrow, colours from the light or dark palette. The rest of the app keeps the native look.
- Stays the same:
  - Field labels, template settings and their saved names (a saved name comes from its field label).
  - What Extract and Compare do, and the log panel.
- Before merging: open the built app on Windows and check the page.

## PR 6: HRIS export templates
- Why: the HRIS export layout is hardcoded in the comparators. If HRIS moves a column, the compare reads the wrong cells until the code is changed. The layout rarely changes, so this only makes it editable.
- Where: the three comparators and the template settings. The pages don't change.
- When: before PR 7, which reads the HRIS overtime export too.
- Approved by William on 2026-12-18.
- Two new template types:
  - `hris_attendance`, used by the Attendance compare.
  - `hris_overtime`, used by the Overtime and OPTDRV Overtime compares (they read the same export).
- Settings (saved names come from the labels, as for the other templates):

  | Label | Saved name | Attendance today | Overtime today |
  |---|---|---|---|
  | Employee ID Column | `employee_id_column` | 1 | 3 |
  | Date Header Row | `date_header_row` | 1 | 1 |
  | Data Start Row | `data_start_row` | 2 | 2 |
  | First Date Column | `first_date_column` | 5 | 8 |

  - Every sheet of the HRIS export is read, as today.
  - The name column is not used by the compares today, so it is not a setting.
- One template named "HRIS" for each type, with today's values. The compares always use it.
  - They are added to `data/templates.json` for new installs.
  - On start, if a type has no "HRIS" template (an existing copy, or one deleted in the Templates tab), the app adds it with today's values and saves. Other templates are left as they are.
- Editing: in the Templates tab, as for the other templates (Edit opens the settings as text).
- A bad value (empty, or not a number) stops the compare with a message naming the HRIS template and the field.
- Stays the same: compare results with today's values, the pages, the manual templates, and Extract.
- Tests:
  - With today's values, the compares match the expected outputs as today.
  - An HRIS export with its columns moved gives the same result once its template is changed to match.
  - The start check adds a missing HRIS template and leaves existing templates as they are.

## PR 7: Department overtime check (new procedure)
- Why: the overtime compares only look at employees in the overtime report. An employee whose overtime is in HRIS but who was left out of the report, or removed after upload, is never shown. Neither is an employee missing from HRIS altogether.
- Where: a new "Department Check" tab after OPTDRV Overtime. The existing compares stay as they are.
- Approved by William on 2026-12-19.
- Files (4 slots):
  - Attendance: required. Its employee IDs define the department.
  - Overtime and OPTDRV Overtime: noted "optional", but at least one is needed. A report left out counts as empty.
  - HRIS Overtime: required. Read with the `hris_overtime` "HRIS" template (PR 6).
- Settings:
  - Three template dropdowns: Attendance, Overtime, OPTDRV Overtime. Each lists the existing templates of that type, and the reports are read with them, the same way as Extract and Compare read them. No new template type, and nothing to save.
  - The period (Period, Start Date, End Date), as on the other tabs.
  - The attendance template's ignore list applies to all three reports.
- Match on employee ID plus date, the same key the current compares use.
- Output: one workbook, `"{start} to {end} {attendance template} Department Check .xlsx"`, saved next to the attendance report, with two sheets:
  - **Overtime not in reports:** a day in the period where HRIS has overtime (not 0) for a department employee, and neither the overtime nor the OPTDRV Overtime report has an entry for that employee on that day. Columns: Tanggal, Employee ID, Nama Karyawan, HRIS Overtime. The name comes from the attendance report.
  - **Not in HRIS:** an employee ID in any of the three reports with no row in the HRIS export. Columns: Employee ID, Nama Karyawan, Found In (e.g. "Attendance, Overtime").
  - Sorted by employee ID, then date. A sheet with nothing to report says so in its first row.
- Reading the reports follows the current rules: last row from the row counter, overtime employee blocks, the missing-date check, and the period warnings. The same stops and warnings apply.
- Same page parts as the other tabs: file slots, settings form look, log panel, Extract-style button ("Check Department").
- Stays the same: the other tabs, their outputs, and the templates.
- Tests: sample department files with each case planted:
  - an HRIS-only overtime day
  - an employee missing from the overtime report
  - an employee missing from HRIS
  - an ignored ID
  - only one of the two overtime reports given

## PR 8: Overtime check and save location

Approved by William on 2026-12-20, as one PR.

### Overtime check
- Why: the overtime report is typed by hand. A wrong finish time, total or date goes into the output and HRIS unnoticed. Each run should check the whole report, not only the selected days.
- Where: the overtime report, checked whenever it is read: Overtime Extract and Compare, and the Department Check.
- Columns (from the template's Employee ID Column, as today): Mulai (H), Selesai (I), the hours with their multiplier (J, e.g. `4(X2)`), and the total (K).
- **Payroll period:** 26th to 25th, the one holding the selected dates (selected 2026-12-10 gives 2026-11-26 to 2026-12-25). Dates spanning two payroll periods give both.
- Checked on every filled-in row of the report, whatever dates are selected (only the selected dates are still extracted or compared):
  1. **Date inside the payroll period.** A row dated outside it is reported (e.g. a wrong month or year). A filled-in row with no date, or a date that can't be read, is reported too.
     - This replaces today's warning, which compares rows with the selected dates. On a one-day run it flagged every other day of the report.
  2. **Hours = finish − start.** 19:00 to 23:00 is 4 hours. A finish earlier than the start runs past midnight (22:00 to 02:00 is 4 hours). Minutes count (18:00 to 21:30 is 3.5).
  3. **Total = hours × multiplier.** `4(X2)` is 4 × 2, `4(X1)` and `4` are 4 × 1. Spaces, a small x, and 3,5 or 3.5 are accepted.
  - A check is skipped when its cells are empty. J text that can't be read (e.g. "4 jam") is reported.
  - Weekdays and holidays are not checked.
- Warn only, in the log panel and the log file, naming the sheet, row, employee, date and what doesn't match. For example: `Overtime report (sheet "PTM"), row 25, OBI-9100223 KARYAWAN 10, 2026-12-04: total in column K is 4, but 3(X2) makes 6.` The run still goes ahead.
- Outputs don't change: rows outside the selected dates are still skipped. For example, a row whose K is 0 because J has no multiplier is still left out, as today. Now it is also warned about.
- Sample file: the MSC overtime report already has a wrong finish time (KARYAWAN 09), a wrong total (KARYAWAN 10), an hours value with no multiplier (KARYAWAN 12), and a row dated 26/12, outside the payroll period (KARYAWAN 13).

### Save location
- Why: output files always go next to the manual report. Some users want them in one folder.
- Setting on the App Info tab, with three choices:
  - **Next to the manual report:** the default, as today.
  - **Ask each time:** a folder dialog opens when Extract, Compare or Check Department is clicked. It starts in the last folder used. Cancel stops the run.
  - **A fixed folder:** chosen with Browse.
- Used by every output: Extract and Compare on the three work tabs, and the Department Check.
- If the fixed folder no longer exists (e.g. a drive is unplugged), the run stops before starting and says to change it on the App Info tab.
- Stored in `settings.json`, next to `templates.json` in the app data folder. It is not part of the templates.
- File names don't change.

- Tests:
  - Overtime check: each case in the sample file, a past-midnight shift, minutes, the J forms, a row outside the payroll period, a one-day run (no warning for the period's other days), and the outputs unchanged.
  - Save location: outputs saved in the chosen folder; the default is unchanged; a missing fixed folder stops the run; the setting is saved and read back.

### Period years
- Added at William's request on 2026-12-21.
- The Period dropdown shows the year: "November to December 2026", and across a year change "December 2026 to January 2027". It still only labels the period; the dates are set separately, as today.

### CI fix
- Added at William's request on 2026-12-21.
- The GitHub Tests check fails on Linux because the Qt widget tests need graphics libraries the runner doesn't have (libEGL). The workflow installs them and runs Qt offscreen. No app or test changes.

## PR 9: Housekeeping

Approved by William on 2026-12-21.

- Why: the quick build commands in README.md and `.github/copilot-instructions.md` are out of date. They use `--collect-all PySide6` (about 500 MB of unused Qt) and leave out the icon and the dropdown arrow images the settings form uses. Some other lines in these two files are also wrong. Docs only; the app doesn't change.

### Build commands
- README.md and `copilot-instructions.md`: replace the quick commands with a link to BUILD_INSTRUCTIONS.md, so there is only one copy of the commands to keep up to date.
- BUILD_INSTRUCTIONS.md: the Code Signing example and the Notes still use `--collect-all PySide6`. Change them to match the main commands.

### Wrong or missing facts (README.md and `copilot-instructions.md`)
- OPTDRV is Operator & Driver overtime, not "optional drive".
- Add the Department Check: features, the tab, and the project tree.
- Requirements: list what `requirements.txt` holds (PySide6, openpyxl, PyInstaller, pytest). Drop pandas, which isn't used.
- Add how to run the tests: `pytest`, and `pytest --update-expected` after an intended output change.
- README project tree: add `department_check/` and the other view models.

### Version
- Added at William's request on 2026-12-21: the version goes from 1.0.4 to 2.10.0 in `model/version.py`.

### Not changed
- The build commands themselves, the app (apart from the version), and the tests.

### Checks
- Every command, file and link in the three docs matches the repo.

## PR 10: Templates and Settings tabs

Approved by William on 2026-12-21.

- Why: both tabs hold the right information but look flat: one grey background, raw JSON, buttons away from what they act on. The app is often used on half the screen (about 840 px wide).
- Look: content in rounded cards, like the file slots on the work tabs, in light and dark mode. Shared pieces (card, section heading, chip, badge) go in one widget file.
- Both tabs fit half the screen: two columns when wide, one when narrow, switching as the window is resized.

### Templates tab
- Header: "Templates" and the number of templates. Import and Export all on the right (they act on every template).
- Left card: a search box (filters by name as you type) and the list grouped by type: Attendance, Overtime, OPTDRV Overtime, HRIS, each with its count.
- Two templates with the same name and type are marked "⚠ duplicate" in orange. Today "LOG kws" (overtime) is in the file twice; the copies differ only in sheet name order, so either can be deleted.
- Right card for the selected template:
  - Name, a coloured type badge, Edit, and a red Delete.
  - **Layout:** each column and row setting with the work tabs' label (e.g. "Employee ID Column 2").
  - **Company codes:** the ticked codes as chips. **Sheet names** and **Ignore list:** one chip per entry. **Options:** Yes/No.
  - Any other setting is listed under Layout with its label, so nothing is hidden.
  - With nothing selected: "Select a template to see its settings."
- Edit, Delete, Import and Export work as today. Edit still opens the JSON editor.

### Settings tab (renamed from App Info)
- Header: "Settings" and one line on what's there.
- **Output files** card: the save location, with a short hint under each choice.
- **Templates file** card: the path, Open folder, and Copy path.
- **Cellmate** card: version with the update status as a badge (checking, up to date, update available with a link, ahead, check failed), a one-line description, author, contact, and View releases.
- The Key features and Tips lists are removed; the one-line description replaces them.
- "App Info" becomes "Settings" in messages (e.g. a missing save folder) and in README.md.

### Stored template name
- Added at William's request on 2026-12-21.
- Saving a template also stored a hidden `template_name` setting: the template selected when Save was clicked, so some are wrong (e.g. PROD kws overtime holds "PLANT kws"). It is never used: each run replaces it with the selected template's name, which goes into the output file names.
- Save no longer stores it. Copies already in a templates file (the user's, an imported one, or the bundled one) are dropped when it is loaded, and leave the file the next time it is saved.
- Output file names don't change.

### Not changed
- How templates are used, and the work tabs (apart from Save above).
- Editing a template in a form instead of JSON: possible later PR.

### Tests
- The list grouping, duplicate marking, search, and setting labels.
- Edit, Delete, Import and Export still work, driven offscreen on a copy of the templates file.
- Both tabs rendered on macOS in light and dark, at full and half width.

## PR 11: Work tabs in cards

Approved by William on 2026-12-21.

- Why: the Templates and Settings tabs now use cards; the four work tabs (Attendance, Overtime, OPTDRV Overtime, Department Check) should match. Their left pane has empty space under the file slots.
- Same card look as PR 10, in light and dark mode. Nothing in the form or the runs changes.

### Left pane
- **Title** at the top: the tab's name and one line on what it does:
  - Attendance: "Split the attendance report by company, or compare it with HRIS."
  - Overtime: "Split the overtime report by company, or compare it with HRIS. Every row is checked."
  - OPTDRV Overtime: "Split the OPTDRV Overtime report by company, or compare it with HRIS."
  - Department Check: "Find overtime missing from the reports or from HRIS."
- **Files** card: the file slots, with "Drop a file on a box, or click it to browse."
- **Drop boxes:** a solid line instead of the dotted one, in the same grey as the input fields, empty or loaded. A loaded box still shows the tick and the file name, and the line still turns the accent colour while a file is dragged over it. Also on the Department Check.
- **Buttons** stay at the bottom of the pane, side by side. Extract (or Check Department) is filled with the accent colour; Compare is a plain button.

### Right pane and log
- **Settings** card: the template bar and the form, as today. The form still scrolls inside the card when the window is short.
- **Log** card under both panes. The divider between the panes and the log can still be dragged.

### Margins
- Smaller space around the cards: about 16 px from the window's left, right and bottom edges, down from about 40. The main window's margin around the tabs shrinks too.
- The same margins on the Templates and Settings tabs, so all six tabs line up.
- Added at William's request on 2026-12-21: the gap above the Log card is 16 px, the same as the gap between the two panes.

### Small fixes
- Added at William's request on 2026-12-21:
  - Templates tab: with no template selected, the empty card no longer shows its divider line.
  - Department Check: the empty log says "Logs from Check Department show here." instead of naming Extract and Compare.

### Not changed
- The fields, their order, templates, Save and New, and Extract, Compare and Check Department.
- Two panes at every width: at half the screen both still fit, as today.

### Tests
- The work tab and Department Check tests still pass unchanged.
- The four tabs rendered on macOS in light and dark, at full and half width, and Extract and Compare run from the new buttons on a sample file.

## PR 12: Installer and release builds

Approved by William on 2026-12-21.

- Why: today users download a zip from GitHub, extract it, and replace the old folder by hand. HR users are on Windows only, but the macOS install should be clear too.

### Windows installer
- An Inno Setup script (free) turns the PyInstaller folder into one `Cellmate-Setup-<version>.exe` with a normal Next › Install wizard.
- Installs for the current user, no admin rights needed, in `%LOCALAPPDATA%\Programs\Cellmate`.
- Start Menu shortcut, optional desktop shortcut, and an uninstaller in "Apps & features".
- Updating = running a newer installer: it closes Cellmate if it's open and replaces the app in place.
- Templates and settings stay in `%APPDATA%\Cellmate`, so installing, updating and uninstalling never touch them.
- The installer isn't code-signed, so Windows shows "Windows protected your PC" the first time; users click More info › Run anyway. A certificate is a possible later step (yearly cost).

### macOS
- A `Cellmate-<version>.dmg` with the app and an Applications shortcut: open it, drag Cellmate onto Applications.
- The app isn't signed by Apple, so the first open is blocked. README gives the steps: System Settings › Privacy & Security › Open Anyway (macOS 15 and later), or right-click › Open (earlier versions). Updating = the same drag, replacing the old app.

### Release builds on GitHub
- A new workflow runs when a version tag (e.g. `2.11.0`) is pushed:
  1. Stops if the tag doesn't match the version in `model/version.py`.
  2. Runs the tests.
  3. Builds the Windows installer on Windows and the DMG on macOS, with the commands in BUILD_INSTRUCTIONS.md.
  4. Creates a **draft** release with both files. William writes the notes and publishes it; users and the update check only see it then.
- It can also be started by hand to build both files without making a release, for testing.
- The zip is no longer made.

### Docs
- README.md: an "Installing and updating" section for users, step by step:
  - Windows: download `Cellmate-Setup-<version>.exe` from the latest release, run it (More info › Run anyway on the first warning), open Cellmate from the Start Menu; update by running a newer installer; uninstall from "Apps & features". Moving from an old unzipped copy: install, then delete the old folder (templates are kept).
  - macOS: download the DMG, drag Cellmate to Applications, the first-open steps, and how to update.
- BUILD_INSTRUCTIONS.md: how to make a release (change the version, tag, publish the draft) and how to build the installer locally.

### Checks
- The workflow builds both files from a test run.
- On a Windows PC (William): install, open, update over it with a newer build, uninstall; templates kept throughout. Also install over an old unzipped copy.
- On macOS: open the DMG, drag to Applications, first-open steps as written.

## PR 13: Update now

Approved by William on 2026-12-21. Needs PR 12.

- Why: with the installer, an update can be one click from inside Cellmate.
- Settings tab, Windows only: when an update is available, an **Update now** button next to the badge.
  1. Asks first: "Update to 2.11.0? Cellmate will close and reopen."
  2. Downloads the release's setup file with a progress bar; Cancel stops it.
  3. Checks the download is complete (size, and the file's checksum when GitHub gives one).
  4. Starts the installer with progress only, no questions, and closes Cellmate. The installer reopens it when done.
- Not while Extract, Compare or the Department Check is running: it says to wait.
- If anything fails (no internet, no setup file in the release, bad download), it says why and keeps the "Get it on GitHub" link.
- macOS keeps "Get it on GitHub" only.

### Version
- Added at William's request on 2026-12-21: 2.10.0 is a pre-release, which the update check ignores. This PR sets the version to 2.10.1, the first full release with the installer and Update now.

### Tests
- Picking the setup file from a release, the size and checksum check, and the failure messages, on fake release data (no internet).
- On a Windows PC (William), after this PR is merged and 2.10.1 is published: install 2.10.1, start it with `APP_VERSION=2.10.0`, click Update now, and check it updates and reopens with templates kept. A problem is fixed in 2.10.2.

## PR 14: Overtime report checks

Approved by William on 2026-12-22. From William's notes after using the app.

- Why: the overtime report is typed by hand, and some mistakes pass without a word: a second block for the same employee in one sheet (hours counted twice), a block with another employee's ID or name, rows that are only partly filled (Extract skips them), and overtime typed inside the employee's own shift. It's also hard to tell which rows Cellmate read.
- All warnings are in the log only, like the overtime row check. Extract, Compare and the Department Check still run, and the outputs don't change.

### Rows read
- Overtime and OPTDRV Overtime log the rows they read for each sheet, like Attendance: e.g. `Sheet "TMP": data rows 9 to 40 (32 rows, last row from column K), 12 employees`.
- Added at William's request on 2026-12-22: Attendance's line (Extract and Compare) also gives the number of rows and employees, e.g. `Sheet "MSC": data rows 5 to 30 (26 rows, last row from column A), 24 employees, columns 7 to 36`. Employees = rows with an ID; those on the ignore list are counted separately ("2 ignored").

### Repeated employees, inside one sheet
Each warning names the sheet, both rows, the ID and the name:
- **The same employee twice** (same ID and name in two blocks): e.g. `Overtime report (sheet "TMP"), rows 9 and 40: OBI-90040326 KARYAWAN 04 has two blocks. Their hours on the same day are added together.`
- **Same ID, different name:** e.g. `rows 9 and 40: OBI-90040326 is KARYAWAN 04 in one and KARYAWAN 05 in the other.`
- **Same name, different ID:** e.g. `rows 9 and 40: KARYAWAN 04 has ID OBI-90040326 in one and OBI-90040327 in the other.`

### Repeated employees, across sheets
- The same employee in two sheets: no warning (expected; some need a separate sheet).
- Same ID with a different name, or same name with a different ID, in another sheet: the same kind of warning, naming both sheets.
- Names are compared ignoring capitals and extra spaces. Each pair is warned once per run.

### Rows not filled completely
- A row counts as started when its shift, start, finish, hours (J) or total (K) is filled in.
- A started row with any of date, shift, start, finish, hours or total empty gets one warning listing what's missing, e.g. `row 15, OBI-90040326 KARYAWAN 04, 2026-12-02: start and total (K) are empty, so the row was skipped`.
- "Skipped" is said when Extract and Compare leave the row out, which they do today when the shift, hours or total is empty. Keterangan may be empty.
- This replaces today's separate "no date" warning, so a row gets one message.

### Overtime inside the shift
- Added at William's request on 2026-12-22.
- Shift hours: SIANG (and PAGI) 07:00 to 18:00, MALAM 19:00 to 06:00. These are the hours Cellmate already uses for Time In and Time Out, kept in one place.
- When a row's overtime start to finish overlaps its shift's hours, a warning says which part, e.g. `row 15, OBI-90040326 KARYAWAN 04, 2026-12-02: overtime 16:00 to 20:00 overlaps the SIANG shift (07:00 to 18:00) from 16:00 to 18:00`.
- Starting or finishing exactly at the shift's edge is fine (e.g. SIANG overtime from 18:00, MALAM overtime until 19:00).
- No check when the start or finish is empty or can't be read (those are warned already).
- A shift name Cellmate doesn't know gets its own warning, e.g. `row 15, OBI-90040326 KARYAWAN 04, 2026-12-02: shift "SORE" isn't one Cellmate knows (SIANG, PAGI, MALAM), so its hours weren't checked and Time In and Time Out are empty`. Capitals and extra spaces don't matter ("Siang " = "SIANG").

### Not changed
- How hours are added up, which rows are skipped, and the output files.

### Tests
- On copies of the sample report: the rows-read line for Attendance, Overtime and OPTDRV Overtime; each repeated-employee case warned once; the same employee in two sheets not warned; partly filled rows listing what's missing, and whether skipped.
- Shift overlap: SIANG and MALAM overtime inside the shift warned with the overlapping part; overtime touching the shift's edge and past midnight (MALAM) not warned.
- An unknown shift name warned once per row; "Siang " not warned.
- The saved outputs in `tests/expected/` unchanged.

## PR 15: Overtime notes and template options

Approved by William on 2026-12-22. From William's notes after using the app.

- Why: two things Cellmate assumes about the overtime report aren't always true.
- Three checkboxes on the Overtime tab, saved in the template. All are ticked for existing templates, so nothing changes until they're unticked. The Templates tab shows them under Options.

### "Empty notes use the row above"
- Ticked (today): an empty Keterangan takes the note from the row above in the same employee's block, as if the cell were merged.
- Unticked: an empty Keterangan stays empty.
- Affects the Keterangan column in Extract and Compare.

### Notes of a day with more than one overtime
- Added at William's request on 2026-12-22.
- Today, when an employee has more than one overtime row on the same day, Extract and Compare add the hours into one row but keep only the first row's Keterangan.
- Instead, the Keterangan joins the day's notes in report order, separated by "; ", each note once: e.g. "GANTI KRAN; LAS PIPA". Empty notes are left out.
- The same for a day split across two sheets of the same company.
- In the sample report the one such day (KARYAWAN 07, 2026-11-30) has the same note twice, so its output doesn't change.

### "Check hours against start and finish"
- Ticked (today): the overtime check warns when the start and finish don't match the hours in column J (e.g. "18:00 to 19:00 is 1 hours, but column J says 2(X2)").
- Unticked: that check is skipped, for reports where the times include a break (e.g. 11:00 to 18:00 written as 6(X2)). The other checks stay: date, readable hours, and total = hours × multiplier.
- Also used by the Department Check, which reads the same template.

### "Check overtime against shift hours"
- Added at William's request on 2026-12-22.
- Ticked: the shift check from PR 14 warns when overtime overlaps the shift's hours.
- Unticked: that check is skipped. An unknown shift name is still warned, because its Time In and Time Out are left empty.
- Also used by the Department Check.

### Tests
- Each option ticked and unticked on a copy of the sample report; existing templates without the options behave as today; Save stores them.
- A day with two rows and different notes gets both, joined; the same note twice appears once; an empty note is left out.

## PR 16: No empty output files

Approved by William on 2026-12-22. From William's notes after using the app.

- Why: a company with no data in the selected dates still gets a file with only the header row.
- Extract and Compare on Attendance, Overtime and OPTDRV Overtime: a company with no rows isn't saved. The log says so, e.g. `PM: no data from 2026-11-26 to 2026-12-25, so no file was saved.`
- When no company has data, nothing is saved and the message at the end says so instead of "completed successfully".
- Not changed: the Department Check, which saves one file whose empty lists mean nothing is missing.

### Overtime Extract with a company unticked
- Added at William's request on 2026-12-23.
- Today Overtime Extract stops with "'NoneType' object has no attribute 'items'" when the report has a sheet whose company isn't ticked (e.g. only PTM ticked, with TMP and PTM sheets), or a sheet with no company code in its name. Nothing is saved.
- Fix: skip that sheet, as Compare already does.
- Also added at William's request on 2026-12-23: Overtime Extract and Compare warn about a ticked company that none of the sheets read is for, e.g. `Overtime report: PM is ticked, but none of the sheets read (TMP, PTM) is a PM sheet. The company comes from the sheet name.` (The company's "no data, so no file was saved" line follows at the end.)

### Tests
- Overtime Extract with only one company ticked saves that company's file. A ticked company with no sheet is warned, in Extract and Compare.
- The sample runs no longer save the empty PM files; the saved outputs in `tests/expected/` lose them (reviewed with `pytest --update-expected`). The log line, and the message when nothing is saved.

## PR 17: Department Check without "Not in HRIS"

Approved by William on 2026-12-22.

- Why: the HRIS overtime export lists only employees whose overtime was uploaded, so an employee with no overtime in the period shows as "Not in HRIS" when nothing is wrong.
- The Department Check saves one sheet, "Overtime not in reports". The "Not in HRIS" sheet is removed.
- The log's result line becomes `Overtime not in reports: 5 day(s).`
- The tab's subtitle and the README say "Find HRIS overtime missing from the reports." instead of "...missing from the reports or from HRIS."
- Not changed: how the reports and HRIS are read, the warnings, and the "Overtime not in reports" sheet.

### Tests
- The "Not in HRIS" tests are removed. The saved output in `tests/expected/` loses that sheet (reviewed with `pytest --update-expected`).

## PR 18: Log look

Approved by William on 2026-12-22. After PR 16, so its new log lines get the new look too.

- Why: today each log line is a long sentence that repeats the sheet, row and employee, so the warnings are hard to scan.
- Only the Log panel changes. The log file (`cellmate.log`) keeps one full sentence per line, with the time, so it can still be searched and sent as it is.

### Layout
Indented, in columns, without lines:
- Each run starts with a heading: the job and the time (e.g. `Overtime · Extract 17:40:21`). Below it: the files, the period and the template. The time shows only here.
- Each sheet read gets a heading (`Sheet PTM · company PTM`, `HRIS export · sheet Rekap Lembur`), with its lines indented below it.
- Rows read: `Rows read  9 to 35 · 27 rows · last row from column K · 11 employee blocks`.
- A warning about a row is one line of columns: row, employee ID, name, date, then what's wrong. A second warning on the same row goes below it with those columns left empty. Long text wraps inside its column.
- Saved files: the folder once, then each file name. PR 16's "no file was saved" lines go here too.
- A last line: `Done · 3 files saved · 8 warnings to check`, or `Stopped · nothing saved`.
- Lines without a column layout (e.g. the save fallbacks) show as text, indented under the current heading.

### Colours
The same meaning in light and dark mode:
- Blue: a run's heading.
- Grey: labels and details.
- Amber ▲: a warning. The run still finished. The amber is on the row marker; the warning text is in the normal colour (today the whole line is orange).
- Red ✕: the run stopped.
- Green ✓: a saved file.
- The last line is green with no warnings, amber with warnings, red when stopped.

### Also, from the PR 14 run
- Overtime's rows-read line says "employee blocks", since a repeated employee counts twice.
- The HRIS export logs its rows read like the reports do (today `Data rows: 2 to 20, Columns: 8 to 37`).
- The Department Check logs the attendance rows read, as Extract does.

### Not changed
- What is checked and warned, the message at the end of a run, and the outputs.

### Tests
- The panel on the sample runs: the headings, indentation, columns and colours; a warning's text unchanged in the log file; a run that stops.

## Release 2.15.0

Approved by William on 2026-12-23. Releases PRs 14 to 18 (#31 to #35), as in [BUILD_INSTRUCTIONS.md](../BUILD_INSTRUCTIONS.md).

- The version 2.15.0 in `model/version.py`, in a small PR of its own. The tag must match it, and the release workflow only starts from a three-part tag such as `2.15.0`.
- Once that is merged: tag master `2.15.0` and push the tag. The workflow runs the tests, builds the Windows installer and the macOS disk image, and makes a draft release.
- The draft's notes: a short "What's new" for HR staff above GitHub's list of PRs. The Settings tab's update check links to the release page, so users may read it.
- William tries the installer and the update from 2.10.1, then publishes the draft.

## PR 19: Department Check company warning, repeated rows and a shorter rows-read line

Approved by William on 2026-12-23.

### The Department Check warns about a ticked company with no sheet
- Why: only Overtime Extract and Compare say `Overtime report: PM is ticked, but none of the sheets read (TMP, PTM) is a PM sheet.` The Department Check reads the same report but says nothing. So if a PM sheet is misnamed, PM's HRIS overtime shows up as "not in reports" with no hint why.
- The Department Check logs the same warning, using the Overtime template's ticked companies.
- Not changed: the Department Check still reads every company's sheet, ticked or not.

### Repeated rows in the Attendance and OPTDRV reports
- Why: these reports have one row per employee. A second row for the same employee is usually a copy-paste mistake, and today nothing says so:
  - Attendance Extract copies both rows. Attendance Compare uses the first row's code on a day both rows fill, and drops the other.
  - OPTDRV Extract copies both rows. OPTDRV Compare adds their hours on the same day.
- The same check as the Overtime report's repeated blocks (PR 14), as warnings only:
  - Inside one sheet, the same employee on two rows: `Attendance report (sheet "MSC"), rows 9 and 14: OBI-90040326 KARYAWAN 04 has two rows. Extract copies both; Compare uses the first on a day both fill.` For OPTDRV: `… Extract copies both; Compare adds their hours on the same day.`
  - The same ID with a different name, or the same name with a different ID: warned inside a sheet and across sheets, worded as for the Overtime report.
  - The same employee in two sheets isn't warned, as for the Overtime report (e.g. the Operator and Driver sheets).
  - Rows without an ID, and IDs on the ignore list, are left out.
- It runs in Extract and Compare, and in the Department Check for the attendance and OPTDRV reports it reads.
- In the Log panel, each warning is one line of columns, like the Overtime report's.
- Not changed: what Extract and Compare do with the rows, and the outputs.

### A shorter rows-read line
Added at William's request on 2026-12-23.
- The rows-read line drops "last row from column K", in the Log panel and in the log file:
  - Panel: `Rows read  9 to 35 · 27 rows · 11 employee blocks`
  - Log file: `Sheet "PTM": data rows 9 to 35 (27 rows), 11 employee blocks`
- Not changed: how the last data row is found (from the template's Row Counter Column).

### Report-wide warnings in the Log panel
Added at William's request on 2026-12-23.
- A warning about a whole report rather than one of its sheets (today: a ticked company with no sheet) shows in line with the sheet headings, not under the sheet above it. In the Department Check it showed under the attendance report's heading.
- The log file is unchanged.

### Also
- The two Release 2.15.0 boxes in PROGRESS are ticked in this PR's first commit.

### Tests
- The Department Check on the sample warns once that PM is ticked with no PM sheet, and doesn't warn when PM isn't ticked.
- Repeated rows planted in copies of the sample: each warning in Attendance and OPTDRV Extract and Compare, and in the Department Check. No warning for the same employee in two sheets, an ignored ID, or the unchanged sample.
- The rows-read tests expect the shorter line.
- The saved outputs in `tests/expected/` are unchanged.
- Real templates: master and this branch give the same outputs. The log gains only the new warnings, and the rows-read lines lose "last row from column".

## PR 20: Shift breaks

Approved by William on 2026-12-23. After PR 19.

- Why: each shift has a break, and overtime during the break is valid. Today the shift check (PR 14) warns about it as overtime inside the shift.
- The breaks: SIANG 12:00 to 13:00 and MALAM 00:00 to 01:00. PAGI is sometimes written for SIANG, so it's treated as SIANG and gets the same break.
- Overtime inside the break isn't warned. Overtime that runs past the break is still warned:
  - SIANG 12:00 to 13:00: no warning.
  - SIANG 11:00 to 14:00: `overtime 11:00 to 14:00 overlaps the SIANG shift`
  - MALAM 00:00 to 01:00: no warning. MALAM 23:00 to 02:00: warned.
- Starting or finishing exactly at the break's edge is fine, as at the shift's edge.
- Not changed: the hours check (start to finish against column J), Status, Time In and Time Out, and the "Check overtime against shift hours" option, which still turns the whole shift check off.

### Tests
- The examples above, for SIANG, PAGI and MALAM, and with the option off.
- The sample has no shift warnings before or after, so its saved outputs and logs are unchanged.

### A shorter shift warning
Added at William's request on 2026-12-23.
- The shift warning says only the overtime hours and the shift: `overtime 11:00 to 14:00 overlaps the SIANG shift`. It no longer lists the shift's hours, its break or the overlapping part.

### Version 2.17.0
Added at William's request on 2026-12-23.
- The version 2.17.0 in `model/version.py`, in this PR, ready to tag once it is merged.

## PR 21: Empty overtime rows

Approved by William on 2026-12-30.

- Why: reports come prefilled with `0(X2)` in hours (J), and formulas in finish (I) and total (K). Cellmate takes these unused rows as started and warns about each one. William's December MSC report gives 72 false warnings.
- Where: the overtime row check, used by Overtime Extract and Compare and the Department Check.

### The rule
- **Empty row, no warning:** date (F), shift (G) and start (H) are empty, and hours (J) and total (K) are each empty or zero by value (`0`, `0(X2)`, `0(X1)`). Finish (I) doesn't count: some unused rows have a typed time.
- **Date, shift and start empty, but hours or total not zero** (e.g. `5(X2)`): warned, as today.
- **Date, shift or start filled:** every other empty column is warned, including finish (I) and total (K). New: a row with only a date is warned too.
- **Zero hours on a started row:** new warning, `hours (J) is 0, so the row was skipped`. Nobody has 0 hours of overtime, so the hours were forgotten. Today Extract leaves such a row out without a word when the finish equals the start.
- What's missing and the zero hours share one line, e.g. `shift (G) and start (H) are empty and hours (J) is 0, so the row was skipped`.

### Not changed
- The other checks, which rows are extracted or compared, and the output files.

### Tests
- On copies of the sample report (dummy data): each case above, and unused rows with a typed finish time.
- The saved outputs in `tests/expected/` unchanged.
- William's December report: no empty-row warnings, and the same output.

## PR 22: Block totals against the HRIS totals

Approved by William on 2026-12-31.

- Why: Compare checks the selected days one by one. A difference on any other day, or a row Compare skips (e.g. dated outside the payroll period), goes unnoticed. Comparing each employee's total catches both.
- Where: Overtime Compare. Warnings only; the comparison files don't change.

### The check
- HRIS total: the export's last column (`TOTAL JAM LEMBUR`). No new template setting.
- Report total, matched to the days the export covers, as it doesn't always hold the full payroll period:
  - **Full payroll period:** the block's total in column L (`=SUM(K9:K10)`), on the row with the ID.
  - **Part of it:** column K added up for the rows dated on the export's days. The warning says so: `column K adds up to 10 from 2026-11-26 to 2026-12-10, but the HRIS total is 12`
  - The export's extra date column, with nothing in it, isn't counted as a day.
- An employee with more than one block gets them added together.
- The selected dates don't matter, only the payroll period they are in.
- A difference is one warning per employee: `Overtime report (sheet "PTM"), row 15, OBI-9060423 KARYAWAN 06: total in column L is 16, but the HRIS total is 18`
- An employee who isn't in the export: warned only when the report total isn't 0, as the export has only employees with uploaded overtime.
- An empty or unreadable total in column L is warned, and that employee isn't compared.
- The check is skipped, with one line in the log, when the export's last column is a date (no total), or when it has overtime outside the payroll period.

### Not changed
- The day-by-day compare and Extract.
- Employees in HRIS but not in the report: the Department Check lists those.
- OPTDRV Overtime: its report has no employee blocks.

### Tests
- The sample's planted differences, two blocks for one employee, an employee missing from HRIS, an empty total, an export without a total column, and one that covers part of the period.
- The saved outputs in `tests/expected/` unchanged.

## PR 23: Cancel a run

Approved by William on 2026-12-31.

- Why: a run started with the wrong file or dates can't be stopped. Pressing Esc or closing the "Processing" window only hides it; the run goes on and still saves its files.
- Where: Extract and Compare on the three work tabs, and the Department Check.

### How it works
- The "Processing" window gets a Cancel button. Esc and closing the window do the same.
- It shows "Cancelling..." until the run has stopped, so a second run can't start on top of it.
- The run stops at the next row, sheet or file. A workbook being opened finishes opening first.
- Nothing is saved. Once saving starts, Cancel is turned off, so there is never only part of the files.
- The Log panel and the log file end the run with `Cancelled. No file was saved.` No error message is shown.

### Not changed
- Runs that aren't cancelled, and the update download in App Info.

### Tests
- Cancel while reading, for each kind of run: no files saved, and the next run works as usual.
- Cancel, Esc and closing the window all cancel. Cancel is off while saving.

## PR 24: Sheet names not in the workbook

Approved by William on 2026-12-31.

- Why: a name in the template's Sheet Names that isn't in the workbook is skipped without a word. When none match, Extract says no company has data, and the Department Check reports "Nothing to report", as if all is well.
- Where: every manual report: Attendance, Overtime and OPTDRV Overtime, in Extract, Compare and the Department Check.

### The rule
- **Some names not found:** one warning per report, and the run goes on with the others: `Overtime report: sheet "PM" from Sheet Names isn't in the workbook. Its sheets: "PTM", "TMP".`
- **None found:** the run stops, nothing is saved, and the message names both lists.
- The workbook's sheets are shown in quotes, so a stray space or a renamed sheet is easy to spot.

### Not changed
- How names are matched (exactly), the HRIS export (every sheet is read), and the warning about a ticked company with no sheet.

### Tests
- One name missing, and all missing, in each kind of run. No warning when every name is found.
- The saved outputs in `tests/expected/` unchanged.

## Release 2.18.0

Approved by William on 2026-12-31. Releases PRs 21 to 24 (#39 to #42), in the same way as 2.15.0.

- The version 2.18.0 in `model/version.py`, in a small PR of its own.
- Once that is merged: tag master `2.18.0` and push the tag. The workflow runs the tests, builds both installers and makes a draft release.
- The draft's notes, above GitHub's list of PRs, with the same "Install or update" part as 2.17.0:
  - **Cancel.** A run can be stopped with the new Cancel button. Nothing is saved.
  - **Totals against HRIS.** Overtime Compare warns when an employee's total in the report differs from their total in the HRIS export.
  - **Fewer false warnings.** Unused rows in the overtime report, prefilled with `0(X2)`, are no longer warned. A row where the hours were forgotten is.
  - **Sheet names.** The log warns when a sheet in Sheet Names isn't in the file. When none of them are, the run stops.
- Before publishing, William tries on Windows:
  - the update from 2.17.0
  - Overtime Compare with a real HRIS export, checking a few totals warnings against its last column
  - cancelling a run with a large file
- William publishes the draft.

## Dropped
- #6 sort exported data.
- Open folder button.
- #7 calculated time out (deferred). Keep the fixed time out for now: 18:00 day shift, 06:00 night shift.
- One drop area that auto-detects file types.
- A separate department file or drop area.
