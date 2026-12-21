# Cellmate

**Cellmate** is a desktop application for processing and comparing HR data (attendance, overtime, and OPTDRV overtime) from Excel workbooks. It extracts data by company code, applies templates, and generates comparison reports.

---

## Features

- **Attendance Processing**: Extract and compare employee attendance records by company code (PM, PTM, TMP).
- **Overtime Tracking**: Extract overtime hours and compare against HRIS data.
- **OPTDRV Overtime**: Extract and compare Operator & Driver overtime against HRIS data.
- **Department Check**: Find overtime missing from the reports or from HRIS.
- **Template Management**: Save, load, and manage reusable extraction templates.
- **Multi-Sheet Support**: Automatically detect company codes from worksheet titles.
- **Robust Date Parsing**: Supports multiple date formats (ISO, DD/MM, month names, datetime strings).
- **Safe Excel Saving**: Fallback mechanism for handling problematic Excel external references.

---

## Project Structure

```
cellmate/
├── main.py                      # Entry point
├── data/
│   └── templates.json           # Default templates (bundled with app)
├── model/
│   ├── base_processor.py        # Shared processing logic
│   ├── template_model.py        # Template CRUD
│   ├── version.py               # Centralized version management
│   ├── attendance/              # Attendance extraction/comparison
│   ├── overtime/                # Overtime extraction/comparison
│   ├── overtime_optdrv/         # OPTDRV (Operator & Driver) overtime extraction/comparison
│   ├── department_check/        # Department Check
│   ├── helper/
│   │   ├── app_data.py          # Platform-specific app-data paths
│   │   ├── date_utils.py        # Date parsing & formatting
│   │   ├── export_file_formatter.py  # Workbook header creation
│   │   ├── save_utils.py        # Safe workbook saving
│   │   └── update_checker.py    # Check for application updates
│   └── data_class/
│       └── settings.py          # Settings dataclasses
├── ui/
│   ├── main_window.py           # Main window UI
│   ├── page/                    # Tab pages (Attendance, Overtime, etc.)
│   └── widget/                  # Reusable UI widgets
├── view_model/                  # One ViewModel per tab, plus templates
│   ├── attendance_view_model.py
│   ├── overtime_view_model.py
│   ├── overtime_optdrv_view_model.py
│   ├── department_check_view_model.py
│   ├── template_view_model.py
│   └── template_list.py         # Templates tab list and labels
├── tests/                       # pytest, on the sample workbooks in tests/fixtures/
├── venv/                        # Python virtual environment
├── BUILD_INSTRUCTIONS.md        # PyInstaller build commands
└── README.md                    # This file
```

---

## Requirements

- **Python**: 3.11 or higher
- **OS**: macOS, Windows, or Linux
- **Dependencies** (installed via `requirements.txt`):
  - `PySide6` — GUI framework
  - `openpyxl` — Excel file reading/writing
  - `pyinstaller` — building the app
  - `pytest` — tests

---

## First-Time Setup

### 1. Clone the Repository
```bash
git clone <repository-url>
cd cellmate
```

### 2. Create Virtual Environment
```bash
# macOS / Linux
python3 -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Verify Installation
```bash
python main.py
```

A window titled "Cellmate" should appear with tabs for Attendance, Overtime, Overtime OPTDRV, Department Check, Templates, and Settings.

---

## Running the App

### Development Mode
```bash
# macOS / Linux
source venv/bin/activate
python main.py

# Windows
venv\Scripts\activate
python main.py
```

### First Launch
- On first run, the app automatically creates `templates.json` in:
  - **macOS**: `~/Library/Application Support/Cellmate/templates.json`
  - **Windows**: `C:\Users\<username>\AppData\Roaming\Cellmate\templates.json`
  - **Linux**: `~/.local/share/Cellmate/templates.json`
- The bundled default templates are copied to this location if it doesn't exist.

---

## Running the Tests

```bash
pytest
```

The tests run Extract, Compare and the Department Check on the workbooks in `tests/fixtures/` and check the output against `tests/expected/`. After an intended output change, run `pytest --update-expected` and review the diff of `tests/expected/`.

---

## Building Executables

Build on the OS you are building for: the `.app` (or a `.dmg`) on macOS, the `.exe` on Windows. The PyInstaller commands are in [BUILD_INSTRUCTIONS.md](BUILD_INSTRUCTIONS.md).

---

## Usage

### 1. **Attendance Tab**
   - Upload Excel workbook with attendance records
   - Select a template or configure manually (employee ID column, date format, etc.)
   - Extract: generates a new workbook with attendance by company code
   - Compare: compares extracted data against HRIS export

### 2. **Overtime Tab**
   - Upload overtime data workbook
   - Select/configure template
   - Extract and compare overtime hours

### 3. **Overtime OPTDRV Tab**
   - Upload the OPTDRV (Operator & Driver) overtime report
   - Extract and compare against HRIS

### 4. **Department Check Tab**
   - Upload the attendance report, the overtime and/or OPTDRV overtime report, and the HRIS overtime export
   - Lists overtime missing from the reports or from HRIS

### 5. **Templates Tab**
   - View, create, edit, delete templates
   - Export/import templates from JSON files

### 6. **Settings Tab**
   - Choose where output files are saved
   - See where templates are stored, and the app version

---

## Troubleshooting

### "No module named X" error
Ensure all dependencies are installed:
```bash
pip install -r requirements.txt
```

Or install individually:
```bash
pip install openpyxl PySide6
```

### Virtual environment not activated
Verify activation:
```bash
which python  # macOS/Linux — should show .../venv/bin/python
where python  # Windows — should show ...\venv\Scripts\python.exe
```

### App won't start on first run
Check that `data/templates.json` exists in the project root (it should be in the repo).

### Excel file errors
- Ensure files are in `.xlsx` format (not `.xls` or `.xlsb`).
- For `.xlsb` files, convert to `.xlsx` first using Excel or another tool.

---

## Development Notes

### Adding a New Processor
1. Create a new folder under `model/` (e.g., `model/newfeature/`)
2. Inherit from `BaseProcessor` for shared logic
3. Implement extractor and comparator classes
4. Add corresponding ViewModel and UI page
5. Wire into `MainWindow`

### Date Parsing
The app supports multiple date formats via `model/helper/date_utils.py`:
- ISO: `2025-10-08`, `2025/10/08`
- European: `08/10/2025`, `08-10-2025`, `08/10`
- Month names: `26-Oct-2025`, `26 October 2025`
- Datetime: `2025-11-26 00:00:00`

### Templates Location
Templates are stored in a user-writable platform-specific location (see **First Launch** above) via `model/helper/app_data.py`.

---

## License

[Add license info if applicable]

---

## Support

For issues or questions, contact the development team or open an issue in the repository.
