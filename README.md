# Cummins INSITE INCAL Updater (Windows)

A lightweight, zero-dependency Windows desktop utility for checking calibration status, backing up previous calibration files to `cal.backup`, and installing **CNH** or **Full INCAL DVD** `.zip` archives into your Cummins INSITE calibration workspace.

## Default Folders

- **Calibration folder:** `C:\Intelect\INSITE\CalibrationWorkspace\intelect` (editable in the app via **Browse…**)
- **Backup folder:** `C:\Intelect\INSITE\CalibrationWorkspace\cal.backup` (each update creates a timestamped subfolder; keeps the last 5 backups by default)

> **Note:** Fixed the default path spelling to standard `INSITE` (previously typed `INISTE`). If your installation uses a custom path, update it once in the app (settings are saved automatically to `%APPDATA%\INCALUpdater\config.json`).

## Features

1. **Check for Updates** — Reads your local calibration folder (including read-only `esdninfo.dat` Julian date lookup and install history), automatically discovers the latest published release directly from Cummins' public CDN (`https://insite.cummins.com/INCAL/...` — no login or browser check required!), and compares it against the bimonthly INCAL cycle (Feb, Apr, Jun, Aug, Oct, Dec; 7-month validity window).
2. **Download & Install (CNH or Full INCAL DVD)** —
   - **Auto-discovered direct download (default):** Click **Download & Install Latest** — automatically fetches the latest published **CNH** single `.zip` (~104 MB, e.g. `CNH/CNH_Oct2026INCAL.zip`) or **Full INCAL DVD** Disk 1–14 `.zip` (~7 GB each, e.g. `Dec_2026_INCAL_1.zip`) straight from `insite.cummins.com`. For multi-disk Full INCAL DVD installs, enable *Merge into folder* for Disk 2+.
   - **Custom direct `.zip` URL override:** Paste any custom `.zip` URL under *Optional Direct .zip URLs & Options* if needed.
   - **Browser-assisted fallback:** Use **Open INCAL Support Page** to browse `https://www.cummins.com/en-na/support/digital-products-and-services-support/incal-support`, then use **Watch Downloads**, **Find in Downloads**, or **Install from .zip…**.
3. **Safe Backup & Rollback** — Before replacing calibration files, existing contents are copied into `cal.backup\<YYYY-MM-DD_HH-MM-SS>\`. The `.zip` is validated (CRC integrity + zip-slip path safety) before extracting, and if extraction fails, the previous version is automatically restored from backup.

## Run on Windows

Requirements: Python 3.10+ (standard Windows installer includes `tkinter`).

```bat
python main.py
```

## Build a Standalone `.exe` on Windows

Double-click or run:

```bat
build_windows.bat
```

The standalone executable will be generated at `dist\INCALUpdater.exe`.

## Run Tests

```bash
python3 -m unittest discover -s tests -v
```
