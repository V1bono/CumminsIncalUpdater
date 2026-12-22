@echo off
setlocal
echo Building Cummins INSITE INCAL Updater (.exe)...

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python 3 is not installed or not in PATH.
    pause
    exit /b 1
)

python -m pip install --upgrade pip pyinstaller
if errorlevel 1 (
    echo ERROR: Failed to install PyInstaller.
    pause
    exit /b 1
)

python -m PyInstaller --noconfirm --onefile --windowed --name "INCALUpdater" main.py
if errorlevel 1 (
    echo ERROR: Build failed.
    pause
    exit /b 1
)

echo.
echo Build complete! Executable created at:
echo   dist\INCALUpdater.exe
pause
