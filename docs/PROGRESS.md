# Progress

Approved steps from [PLAN.md](PLAN.md), grouped by PR in the order they will be done. Each checkbox is one commit. Tick it when the commit is made.

## PR 1: Tests and setup
- [x] Add `requirements.txt` (PySide6, openpyxl, pyinstaller, pytest)
- [x] Add small sample workbooks under `tests/fixtures/` from William's files
  - [x] MSC attendance (`attendance_msc.xlsx`, built by `build_msc_attendance.py`)
  - [x] HRIS attendance export (`hris_attendance.xlsx`, built by `build_hris_attendance.py`)
  - [x] PROD attendance with OPTDRV sheets (`attendance_prod.xlsx`, built by `build_prod_attendance.py`)
  - [x] MSC overtime (`overtime_msc.xlsx`, built by `build_msc_overtime.py`)
  - [x] HRIS overtime export (`hris_overtime.xlsx`, built by `build_hris_overtime.py`)
  - [x] OPTDRV overtime (`overtime_optdrv.xlsx`, built by `build_optdrv_overtime.py`)
  - [x] HRIS overtime export for OPTDRV (`hris_overtime_optdrv.xlsx`, built by `build_hris_overtime_optdrv.py`)
- [x] Add pytest tests for the current extract and compare outputs
- [x] Add a CI workflow that runs the tests

## PR 2: Wrong-number bugs
- [x] Check that the selected dates exist in the report, and cancel with a clear message if not
- [x] Overtime: start a new employee at every row with an ID, and stop when the first data row has no ID
- [x] Attendance: stop with a clear message when a row has an ID but no name
- [x] Take the year of HRIS "DD/MM" dates from the selected period
- [x] Attendance compare: also list days where HRIS has data and the manual report has none
- [x] Overtime and OPTDRV compares: also list days where HRIS has data and the manual report has none
- [x] Add tests for each fix
- [x] Overtime: clear the Keterangan at each new ID, and add a test

## PR 3: Shared page and compact file slots
- [x] Add a compact file slot widget (label, filename, tick, clear, drop or browse)
- [x] Add a shared base page with the common page code
- [x] Move the Attendance, Overtime and OPTDRV pages onto the base page and file slots, and delete the old drop area

## PR 4: Log panel
- [x] Replace `print()` in the processors with `logging`
- [x] Add a log file in the app data folder
- [x] Add a log panel to the bottom of the base page, and make the settings form scroll
- [x] Log rows and date headers outside the period as warnings

## PR 5: Page layout
- [x] File slots: the filename on its own line under the label
- [x] Settings form: half-and-half width, labels above boxes, two number fields per line (columns, then rows), Period on its own line with the dates side by side; the file slots scroll above fixed Extract and Compare buttons
- [x] Draw the settings form controls at one height, in light and dark mode

## PR 6: HRIS export templates
- [x] HRIS template types and settings, with an "HRIS" template for each, added on start when missing
- [x] The comparators read the HRIS layout from the "HRIS" template
- [x] Tests: today's values match today's outputs, a moved-column export, the start check

## PR 7: Department overtime check
- [x] The department check: read the reports and HRIS, list overtime not in the reports and employees not in HRIS
- [x] The Department Check tab: 4 file slots, three template dropdowns, the period, the log panel
- [x] Tests with planted cases

## PR 8: Overtime check and save location
- [x] Overtime check on every row: date inside the payroll period (26th to 25th), hours against finish − start, total against hours × multiplier, warned in the log
- [x] Save location setting on the App Info tab, stored in settings.json
- [x] Use the save location for every output (Extract, Compare, Department Check)
- [x] Tests
- [x] Period dropdown shows the year ("November to December 2026")
- [x] CI: install the Qt libraries on the Linux runner so the Tests check passes

## PR 9: Housekeeping
- [x] Build commands: README.md and `copilot-instructions.md` link to BUILD_INSTRUCTIONS.md; its old `--collect-all PySide6` lines match the main commands
- [x] Wrong or missing facts in README.md and `copilot-instructions.md`: OPTDRV, Department Check, requirements, tests, project tree
- [x] Checks: every command, file and link in the three docs matches the repo
- [x] Version 2.10.0

## PR 10: Templates and Settings tabs
- [x] Shared card pieces and the Settings tab (renamed from App Info)
- [x] Templates tab: grouped list, search, duplicate marks, readable detail card; Save no longer stores template_name
- [x] Tests, and light/dark checks at full and half width

## PR 11: Work tabs in cards
- [x] Attendance, Overtime and OPTDRV Overtime in cards, solid drop boxes, smaller margins on all tabs; Templates empty card fix
- [x] Department Check in cards; its own empty-log text
- [x] Checks: tests, light/dark renders at full and half width, Extract and Compare from the new buttons

## PR 12: Installer and release builds
- [x] Windows installer: Inno Setup script, a build script, and a workflow that builds it on GitHub
- [x] macOS DMG with an Applications shortcut, built on GitHub too
- [x] Version tags: check the tag matches the version, run the tests, make a draft release with both files
- [x] Docs: installing and updating in README.md, releasing and local builds in BUILD_INSTRUCTIONS.md
- [ ] Checks: a test build on GitHub; William's Windows install, update and uninstall; the macOS DMG

## PR 13: Update now
- [x] Update now on the Settings tab (Windows)
- [x] Tests on fake release data
- [x] Version 2.10.1
- [x] William's Windows update check, after 2.10.1 is published (ticked in a later PR)

## PR 14: Overtime report checks
- [x] Rows read: row and employee counts for Attendance, Overtime and OPTDRV Overtime
- [x] Repeated employees, inside one sheet and across sheets
- [x] Rows not filled completely
- [x] Overtime inside the shift, and unknown shift names
- [x] Checks: tests, saved outputs unchanged, a run on the sample report

## PR 15: Overtime notes and template options
- [x] Notes of a day with more than one overtime, joined
- [x] "Empty notes use the row above" option
- [x] "Check hours against start and finish" and "Check overtime against shift hours" options
- [x] Checks: tests, existing templates behave as today, a run on the sample report

## PR 16: No empty output files
- [x] A company with no rows isn't saved, with a line in the log; the message when nothing is saved
- [x] Overtime Extract skips a sheet whose company isn't ticked, instead of stopping; a ticked company with no sheet is warned
- [x] Checks: tests, and the changed saved outputs reviewed

## PR 17: Department Check without "Not in HRIS"
- [x] Remove the "Not in HRIS" sheet; the log line, the tab subtitle and the README
- [x] Checks: tests, and the changed saved output reviewed

## PR 18: Log look
- [x] Log lines carry their parts (sheet, row, employee, date, message); the log file unchanged
- [x] The Log panel: run and sheet headings, indented lines, warning columns, saved files and the last line
- [x] Colours in light and dark mode
- [x] From the PR 14 run: "employee blocks", the HRIS rows read, the Department Check's attendance rows read
- [x] Checks: tests, and a run in the app on the sample report

## Release 2.15.0
- [x] Version 2.15.0
- [x] Tag 2.15.0, and the notes in the draft release (ticked in a later PR)
- [x] William tries the installer and the update from 2.10.1, then publishes (ticked in a later PR)

## PR 19: Department Check company warning, repeated rows and a shorter rows-read line
- [x] The Department Check warns about a ticked company with no sheet
- [x] Repeated rows in the Attendance and OPTDRV reports: in Extract, Compare and the Department Check
- [x] A shorter rows-read line, without "last row from column"
- [x] Report-wide warnings in line with the sheet headings in the Log panel
- [x] Checks: tests, real templates on master and the branch, and a run in the app

## PR 20: Shift breaks
- [x] Shift breaks: SIANG (and PAGI) 12:00 to 13:00, MALAM 00:00 to 01:00
- [x] A shorter shift warning: the overtime hours and the shift
- [x] Checks: tests, and a run in the app on the sample report
- [x] Version 2.17.0

## PR 21: Empty overtime rows
- [x] The empty-row rule, and the warning for zero hours on a started row
- [x] Tests on copies of the sample report
- [x] Checks: all tests, and William's December report

## PR 24: Sheet names not in the workbook
Done before PR 22 and 23: a wrong sheet name makes the Department Check look fine.
- [x] A warning for each report with names not found; the run stops when none are found
- [x] Checks: tests, and the saved outputs unchanged

## PR 22: Block totals against the HRIS totals
- [x] The totals check in Overtime Compare, for a full and a partial export
- [x] Checks: tests, and the saved outputs unchanged

## PR 23: Cancel a run
- [x] The run stops at the next row, sheet or file, and saves nothing
- [ ] The Cancel button, Esc and closing the window; the "Cancelled" line in the log
- [ ] Checks: tests, and a cancelled run in the app
