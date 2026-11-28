# Plan

What is left to do on Cellmate. Items marked with a GitHub number come from the repo's issues, and the rest came out of a code review. Last updated 2026-11-28.

## Open GitHub issues

### #7: Time out is not calculated (bug)

> Time out value should be end of shift time + overtime

- **Where:** `model/overtime/overtime_extractor.py` (`_process_source_sheet`, where the `overtime_index` record is built). The same pattern probably appears in `overtime_comparator.py` and the `overtime_optdrv/` processors, so check those too.
- **Current behaviour:** `timeout` comes straight from `BaseProcessor.map_status_by_shift()`, which returns a fixed end time: `18:00` for PAGI and SIANG, `06:00` for MALAM. Overtime is never added to it.
- **To do:**
  - [ ] Decide which source value counts as "overtime" here: `ovt_hour_col` (overtime hours) or `ovt_col` (the overtime value that gets summed per day).
  - [ ] Add a helper, for example in `model/helper/date_utils.py`, that adds hours to an `HH:MM` string and wraps past midnight (MALAM ends at 06:00).
  - [ ] Compute the timeout after the per-day overtime has been summed. Right now rows with the same `date_employee` key are summed, so the timeout has to be calculated when the output row is written (`_print_overtime_index`), not when the record is created.
  - [ ] Apply the same fix to the comparator and to OPTDRV if they produce a Time Out column.
  - [ ] Check the result manually against a real overtime workbook.

### #6: Sort data on exported file (enhancement)

> Automatically sort data based on shift column after the excel file exported

- **Where:** `model/helper/save_utils.py` `save_target_workbooks()`, or each processor just before it saves.
- **Note:** the exported sheet has no "Shift" column. The shift is turned into the **Status** column (`Hadir (H)` or `Hadir shift malam (HM)`). Decide whether to sort by Status, or to add a Shift column to the output headers in `ExportFileFormatter`.
- **To do:**
  - [ ] Agree on the sort key, and on a secondary sort (probably date, then employee ID).
  - [ ] Sort the rows before they are appended. That is simpler than re-sorting an openpyxl sheet afterwards.
  - [ ] Decide whether the sort applies to overtime only or to every track.

## Housekeeping

- [ ] **Local repo is behind GitHub.** PRs #14 and #15 are merged into `origin/master`, but this checkout is still on the old `8-move-extract-buttons-into-left-panel` branch. Run `git checkout master && git pull`, then delete the stale local branches.
- [ ] **Check that #5 (scrollable right panel) is really fixed.** The issue was closed on 2026-02-04, but neither branch uses `QScrollArea`. Test the app on a small screen.
- [ ] Add a `requirements.txt` (PySide6, openpyxl, pyinstaller), which README.md already refers to.
- [ ] Update the build commands in README.md and `.github/copilot-instructions.md` to match BUILD_INSTRUCTIONS.md, which no longer uses `--collect-all PySide6`.
- [ ] Update CLAUDE.md now that PR #15 runs processing on a `Worker` thread with a `LoadingDialog`.

## Possible improvements (not filed as issues)

- [ ] `save_target_workbooks` logs a failed save and carries on, so the UI can say "success" when an output file is missing. Report the failures back through `Result`.
- [ ] There are no automated tests. A few unit tests for `format_date`, `compare_versions`, `_company_code_from_sheet_title` and the overtime column derivation would be cheap to add.
- [ ] Replace the `print()` calls in the processors with `logging`.
- [ ] PR #15 added duplicate imports in `ui/page/overtime_page.py` (`LoadingDialog` twice, plus unused `QThread` and `Signal`). Tidy them up.
