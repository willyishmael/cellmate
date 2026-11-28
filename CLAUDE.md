# CLAUDE.md

Cellmate is a PySide6 desktop app (Python 3.11) for HR staff. It reads attendance and overtime Excel workbooks with openpyxl, splits the rows into one output workbook per company code (PM, PTM, TMP), and compares them against HRIS exports. UI strings and output headers are partly in Indonesian (for example `Tanggal`, `Hadir`, `Keterangan`).

## Commands

```bash
source .venv/bin/activate        # .venv/ and venv/ both exist (Python 3.11, PySide6 6.9, openpyxl 3.1, PyInstaller 6.17)
python main.py                   # run the app
APP_VERSION=1.2.3 python main.py # override the version shown in the title and used by the update check
```

- There is no `requirements.txt`, even though README.md mentions one. Install with `pip install PySide6 openpyxl pyinstaller`.
- There are no tests, linter or formatter configured. To verify a change, run the app and process a sample workbook.
- Builds use PyInstaller and must run on the target OS. The current commands are in BUILD_INSTRUCTIONS.md and use targeted `--hidden-import`s plus `--exclude-module`. README.md and `.github/copilot-instructions.md` still show the older `--collect-all PySide6` form. `*.spec`, `build/` and `dist/` are gitignored.

## Architecture (MVVM, three parallel "tracks")

The tracks are `attendance`, `overtime` and `overtime_optdrv`, and each one is wired the same way:

```
ui/page/{track}_page.py  ->  view_model/{track}_view_model.py  ->  model/{track}/{track}_extractor.py
                                                                    model/{track}/{track}_comparator.py
```

- **[main.py](main.py)** calls `ensure_templates_json()`, sets the window icon and shows [ui/main_window.py](ui/main_window.py). The main window is a `QTabWidget` with the Attendance, Overtime, Overtime OPTDRV, Templates and App Info tabs. One `TemplateViewModel` instance is shared by every page.
- **Pages** build their UI from the widgets in [ui/widget/](ui/widget/): `DropArea`, `TemplateBar`, `PeriodDateWidget`, `CompanyCodeCheckbox`, `FormFieldGroup` and `MultiTextFieldGroup`. Each page collects the form into a `settings` dict and passes it to its ViewModel along with the `yyyy-MM-dd` date strings and the file paths. The Extract and Compare buttons sit at the bottom of the left panel, under the drop areas.
- **ViewModels** wrap the extractor and comparator calls in try/except and return `Result(success, data, message)` from [model/data_class/result.py](model/data_class/result.py).
- **Extractors and comparators** inherit from [model/base_processor.py](model/base_processor.py). Each `extract()` or `compare()` call first runs `apply_{track}_settings(dict)`, which turns the raw dict into a dataclass from [model/data_class/settings.py](model/data_class/settings.py). The processor then loads the workbooks with `data_only=True`, builds `targets = {code: Workbook}` through `ExportFileFormatter.prepare_workbook`, fills them, and writes them with `save_target_workbooks`.
- **Output** files are saved next to the source file as `"{start} to {end} {template} {code} {type} .xlsx"`, or `"{date} ..."` when the start and end dates are the same. [model/helper/save_utils.py](model/helper/save_utils.py) retries a failed save after clearing `externalReferences`, then falls back to copying values only.

## Templates

- Each template is a `{name, template_type, settings}` record. The pair (name, template_type) identifies it, so the same name can appear under different types. CRUD is handled by [model/template_model.py](model/template_model.py) and [view_model/template_view_model.py](view_model/template_view_model.py), which emits `templates_changed` so every page can reload its dropdown.
- The app reads and writes the user copy at `~/Library/Application Support/Cellmate/templates.json` (or `%APPDATA%` / `XDG_DATA_HOME`), not [data/templates.json](data/templates.json). The repo file only seeds the user copy when it does not exist yet. See [model/helper/app_data.py](model/helper/app_data.py): `resource_path()` resolves bundled files, including those under PyInstaller `_MEIPASS`, and `user_templates_path()` gives the writable copy.
- Settings keys come from the form labels: `FormFieldGroup` snake_cases each label, so "Employee ID Column" becomes `employee_id_column`. Renaming a label therefore renames the JSON key. A template change has to be made in four places: the JSON, the dataclass, `apply_*_settings`, and the page's `field_configs`.
- Settings values are stored as strings (`"2"`), and `apply_*_settings` casts them with `int(... or default)`. Sheet names and ignore lists are comma-separated strings that `_parse_comma_list` splits.

## Domain conventions and gotchas

- Column and row indices are 1-based, the same as Excel and openpyxl. Do not convert them to 0-based.
- Every date goes through `format_date()` in [model/helper/date_utils.py](model/helper/date_utils.py), which normalizes it to `YYYY-MM-DD` before comparison.
- **Attendance and OPTDRV** sheets have one row per employee and one column per date. The date columns start after `company_code_col` and the dates are read from `date_header_row`. The company code is read from a column. `map_status_by_code` maps codes such as H, HM, A, S, I, HC, DLK and OFF, and `time_off_only` skips H and HM.
- **Overtime** sheets have a fixed layout. Only `employee_id_column` is configured, and the other columns are derived from it in `apply_overtime_settings`. The company code comes from the sheet title (`_company_code_from_sheet_title`), which checks PTM and TMP before PM because "PM" is a substring of "PTM".
- The last data row is found by scanning `row_counter_column` from the bottom of the sheet upwards.
- When one company code's workbook fails to save, `save_target_workbooks` logs the error and moves on without raising. The UI can therefore report success even though a file is missing.
- Processing runs on the UI thread, so large files freeze the window. The only `QThread` is the GitHub update check in [ui/page/app_info_page.py](ui/page/app_info_page.py), which uses [model/helper/update_checker.py](model/helper/update_checker.py). That check uses the `GITHUB_REPO` env var or falls back to `willyishmael/cellmate`.
- The version lives in [model/version.py](model/version.py). Bump `__version__` there for a release.
- Processors log progress with `print()`, and `save_utils` uses `logging`.

## Adding a new track

1. Add a settings dataclass and an `apply_{track}_settings()` method on `BaseProcessor`.
2. Create `model/{track}/` with an extractor and a comparator that subclass `BaseProcessor`.
3. Add `view_model/{track}_view_model.py` returning `Result`.
4. Add `ui/page/{track}_page.py`, using an existing page as the model, with its own `template_type` string.
5. Register the tab in [ui/main_window.py](ui/main_window.py).
