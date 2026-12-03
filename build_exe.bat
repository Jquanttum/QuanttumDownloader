@echo off
rem Builds dist\QuanttumDownloader\QuanttumDownloader.exe (a folder you can zip and share)
rem and, if Inno Setup (version 7 or 6) is installed, dist\QuanttumDownloader-Setup-<version>.exe.
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    echo Python launcher not found. Install Python 3.13 from https://www.python.org/downloads/ first.
    pause
    exit /b 1
)
if not exist .venv ( py -3.13 -m venv .venv 2>nul || py -3 -m venv .venv )
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
pip install -r requirements.txt pyinstaller
if errorlevel 1 ( echo Installing dependencies failed. & pause & exit /b 1 )
pyinstaller --noconfirm --clean QuanttumDownloader.spec
if errorlevel 1 ( echo Build failed. See the messages above. & pause & exit /b 1 )

rem --- find Inno Setup's compiler: newest first, all-users and per-user installs, then PATH ---
set "ISCC="
for %%V in (7 6) do (
    if not defined ISCC if exist "%ProgramFiles%\Inno Setup %%V\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup %%V\ISCC.exe"
    if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup %%V\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup %%V\ISCC.exe"
    if not defined ISCC if exist "%LocalAppData%\Programs\Inno Setup %%V\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup %%V\ISCC.exe"
)
if not defined ISCC for /f "delims=" %%P in ('where ISCC 2^>nul') do if not defined ISCC set "ISCC=%%P"

for /f "delims=" %%A in ('python -c "import re;print(re.search(r'APP_VERSION\s*=\s*\"([\d.]+)\"',open('app/config.py',encoding='utf-8').read()).group(1))"') do set "APPVER=%%A"

if defined ISCC (
    echo Building the installer with "%ISCC%" ...
    "%ISCC%" "/DAppVersion=%APPVER%" installer\QuanttumDownloader.iss
    if errorlevel 1 ( echo The installer build failed. See the messages above. & pause & exit /b 1 )
) else (
    echo Inno Setup was not found - skipping the installer. Get it from https://jrsoftware.org/isdl.php
)
echo.
echo Done: dist\QuanttumDownloader\QuanttumDownloader.exe
if defined ISCC echo Installer: dist\QuanttumDownloader-Setup-%APPVER%.exe
echo Optional: copy ffmpeg.exe and ffprobe.exe into dist\QuanttumDownloader\ffmpeg\ to bundle FFmpeg.
pause
