@echo off
setlocal

REM Move to the folder where this BAT file is located.
cd /d "%~dp0"

echo STEP 1 - Create virtual environment
py -m venv .venv
if errorlevel 1 (
    echo Python launcher py failed. Trying python command...
    python -m venv .venv
)
if errorlevel 1 (
    echo Failed to create virtual environment.
    pause
    exit /b 1
)

echo STEP 2 - Activate virtual environment
call ".venv\Scripts\activate.bat"
if errorlevel 1 (
    echo Failed to activate virtual environment.
    pause
    exit /b 1
)

echo STEP 3 - Install packages
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller
if errorlevel 1 (
    echo Failed to install packages.
    pause
    exit /b 1
)

echo STEP 4 - Clean previous build folders
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist MapleLedgerPro.spec del /q MapleLedgerPro.spec

echo STEP 5 - Build exe
python -m PyInstaller --noconfirm --windowed --clean --name "MapleLedgerPro" --add-data "assets;assets" main.py
if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Build complete: dist\MapleLedgerPro\MapleLedgerPro.exe
pause
