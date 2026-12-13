# CLAUDE.md

Cellmate is a PySide6 desktop app (Python 3.11) for HR staff. It reads attendance and overtime Excel workbooks with openpyxl, splits the rows into one output workbook per company code (PM, PTM, TMP), and compares them against HRIS exports. Some UI strings and output headers are in Indonesian.

## Working rules

These rules come first. Follow them every time.

1. **Plan first.** Write the proposed work in [docs/PLAN.md](docs/PLAN.md) and wait for William to approve it.
2. **Track approved work.** Once approved, turn the plan into step-by-step checkboxes in [docs/PROGRESS.md](docs/PROGRESS.md), and tick each one as it is done.
3. **Never commit or push** until William says so.
4. **Ask before going outside the plan.** If something comes up that needs a change the plan doesn't cover, stop and ask.
5. **Keep docs short.** Only document what matters. Leave out minor details.

## Commands

```bash
source venv/bin/activate         # use venv/ (.venv/ is missing PySide6)
python main.py                   # run the app
APP_VERSION=1.2.3 python main.py # override the version used by the title and update check
```

- Install dependencies with `pip install -r requirements.txt`.
- Run the tests with `pytest`. They run Extract and Compare on the workbooks in `tests/fixtures/` and check the output against `tests/expected/`. After an intended output change, run `pytest --update-expected` and review the diff. No linter.
- Build with PyInstaller on the target OS, using the commands in BUILD_INSTRUCTIONS.md.

## Architecture

MVVM with three parallel tracks, `attendance`, `overtime` and `overtime_optdrv`, each wired the same way:

```
ui/page/{track}_page.py -> view_model/{track}_view_model.py -> model/{track}/{track}_extractor.py
                                                               model/{track}/{track}_comparator.py
```

- [ui/main_window.py](ui/main_window.py) is a `QTabWidget`. One `TemplateViewModel` is shared by every page.
- Pages build a `settings` dict from the widgets in [ui/widget/](ui/widget/) and run Extract and Compare on a background `Worker` with a `LoadingDialog`.
- ViewModels catch exceptions and return `Result(success, data, message)` ([model/data_class/result.py](model/data_class/result.py)).
- Processors subclass [model/base_processor.py](model/base_processor.py). Each call first runs `apply_{track}_settings(dict)` to build a dataclass from [model/data_class/settings.py](model/data_class/settings.py), then writes outputs with `save_target_workbooks` in [model/helper/save_utils.py](model/helper/save_utils.py).
- Outputs are saved next to the source as `"{start} to {end} {template} {code} {type} .xlsx"`.

## Templates

- A template is a `{name, template_type, settings}` record, identified by (name, template_type).
- The app uses the user copy (`~/Library/Application Support/Cellmate/templates.json`, `%APPDATA%` or `XDG_DATA_HOME`). [data/templates.json](data/templates.json) only seeds it. See [model/helper/app_data.py](model/helper/app_data.py).
- Settings keys are snake_cased form labels ("Employee ID Column" becomes `employee_id_column`). A settings change touches four places: the JSON, the dataclass, `apply_*_settings`, and the page's `field_configs`.
- Values are stored as strings and cast in `apply_*_settings`. Lists are comma-separated strings.

## Gotchas

- Column and row indices are 1-based, as in Excel. Don't convert them.
- Every date goes through `format_date()` in [model/helper/date_utils.py](model/helper/date_utils.py) before comparison.
- Attendance and OPTDRV sheets have one row per employee and one column per date. Overtime sheets have a fixed layout derived from `employee_id_column`.
- The overtime company code comes from the sheet title, checking PTM and TMP before PM ("PM" is inside "PTM").
- The last data row is found by scanning `row_counter_column` upwards from the bottom.
- The version lives in [model/version.py](model/version.py).
