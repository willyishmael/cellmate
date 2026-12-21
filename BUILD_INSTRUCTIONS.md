# Cellmate Build Instructions

Cellmate is shipped as a Windows installer (`Cellmate-Setup-<version>.exe`) and a macOS disk image (`Cellmate-<version>.dmg`). Both are built with PyInstaller, then wrapped by [Inno Setup](https://jrsoftware.org/isinfo.php) on Windows or `hdiutil` on macOS.

---

## Making a Release

Releases are built on GitHub by the **Release builds** workflow ([.github/workflows/release.yml](.github/workflows/release.yml)).

1. Change the version in [model/version.py](model/version.py) (e.g. `2.11.0`) and merge it into `master`.
2. Tag `master` with the same version and push the tag:
   ```bash
   git checkout master && git pull
   git tag 2.11.0
   git push origin 2.11.0
   ```
3. The workflow checks that the tag matches `model/version.py`, runs the tests, builds the installer and the disk image, and makes a **draft** release with both files.
4. On GitHub › Releases, open the draft, edit the notes, and click **Publish release**. Users and the app's update check only see it once it's published.

If the tag doesn't match the version, the workflow stops. Delete the tag, fix the version, and tag again:
```bash
git push --delete origin 2.11.0
git tag -d 2.11.0
```

To test the builds without a release, start the workflow by hand (Actions › Release builds › Run workflow), or push a branch that changes `installer/`. The files are on the run's page under **Artifacts**.

---

## Building on Your Own Computer

Build on the OS you're building for; you can't cross-compile. Use the project's virtual environment with `requirements.txt` installed. Outputs go to `dist/installer/`.

### Windows
1. Install [Inno Setup 6](https://jrsoftware.org/isdl.php).
2. Run:
   ```powershell
   .\installer\build_windows.ps1
   ```
3. Output: `dist\installer\Cellmate-Setup-<version>.exe`. The app on its own is in `dist\Cellmate\`.

The script holds the PyInstaller command. The installer itself is set up in [installer/cellmate.iss](installer/cellmate.iss): it installs for the current user, without admin rights, into `%LOCALAPPDATA%\Programs\Cellmate`. Never change its `AppId`: a newer installer uses it to find and replace the installed copy.

### macOS
1. Run:
   ```bash
   ./installer/build_macos.sh
   ```
2. Output: `dist/installer/Cellmate-<version>.dmg`, holding `Cellmate.app` and an Applications shortcut. The app on its own is in `dist/Cellmate.app`.

The script holds the PyInstaller command. A build on an Apple silicon Mac (and on GitHub) runs on Apple silicon Macs only.

### First Run
On first launch, the app copies the bundled `templates.json` to the user's folder, where it stays through updates and uninstalls:
- **Windows:** `C:\Users\<username>\AppData\Roaming\Cellmate\templates.json`
- **macOS:** `~/Library/Application Support/Cellmate/templates.json`

---

## Troubleshooting

### Missing Modules at Runtime
If the app crashes with "No module named X", add `--hidden-import=X` to the PyInstaller command in the build scripts.

**Example:** Add `--hidden-import=et_xmlfile` if openpyxl dependencies are missing.

### Size Optimization Notes
- **`--collect-all PySide6`** pulls in 500+ MB of unused Qt modules (3D, multimedia, web engine, etc.); don't use it.
- **Targeted imports** only include QtCore, QtGui, QtWidgets (~100 MB).
- **Exclude modules** prevent PyInstaller from bundling large unused libraries.
- If you need additional PySide6 modules, add them individually: `--hidden-import=PySide6.QtNetwork`

### Build Artifacts
- `build/`: intermediate build files (safe to delete)
- `dist/`: the app, the installer and the disk image
- `Cellmate.spec`: PyInstaller spec file (safe to delete)

To clean up and rebuild:
```bash
rm -rf build dist Cellmate.spec  # macOS/Linux
rmdir /s /q build dist  # Windows
```

---

## Code Signing

Neither file is signed, so Windows and macOS warn on first open; README.md tells users what to click. Removing the warnings needs a code-signing certificate on Windows, and an Apple Developer account (signing and notarization) on macOS. Both are paid every year.

---

## Notes

- **Data embedding**: `--add-data` bundles `data/templates.json` into the app so it can copy it to the user's writable location on first run. `data/arrow_light.svg` and `data/arrow_dark.svg` are the dropdown arrows in the settings form.
- **Qt modules**: only QtCore, QtGui and QtWidgets are bundled (see Size Optimization Notes); don't use `--collect-all PySide6`.
- **No console**: `--windowed` hides the console window (recommended for GUI apps).
- **Confirm**: `--noconfirm` skips the build confirmation prompt.
