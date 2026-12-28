@echo off
setlocal
cd /d "%~dp0"
if not exist engine\main.py echo [ERROR] engine\main.py is missing.& goto :fail

call :find_python
if defined PY goto :deps
echo Python 3.10+ with tkinter not found, installing...
call :winget Python.Python.3.13
call :find_python
if not defined PY echo [ERROR] Python not found. Close this window and run launch.bat again.& goto :fail

:deps
if /i "%~1"=="update" goto :pip
%PY% -c "import yt_dlp, yt_dlp_ejs, mutagen, PIL" >nul 2>&1
if not errorlevel 1 goto :tools

:pip
echo Installing / updating libraries...
%PY% -m pip install -U -r engine\requirements.txt
if errorlevel 1 echo [ERROR] pip failed.& goto :fail

:tools
where ffmpeg >nul 2>&1 && where ffprobe >nul 2>&1
if errorlevel 1 call :winget Gyan.FFmpeg
where ffmpeg >nul 2>&1 && where ffprobe >nul 2>&1
if errorlevel 1 echo [ERROR] FFmpeg not in PATH. Run launch.bat again.& goto :fail

where deno >nul 2>&1 || where node >nul 2>&1
if errorlevel 1 call :winget DenoLand.Deno
where deno >nul 2>&1 || where node >nul 2>&1
if errorlevel 1 echo [WARNING] Deno/Node missing, YouTube downloads may fail.& pause

echo Starting...
%PY% engine\main.py
if errorlevel 1 goto :fail
exit /b 0

:find_python
set "PY="
for %%C in ("py -3" "python") do call :try_python %%~C
exit /b

:try_python
if defined PY exit /b
%* -c "import sys, tkinter; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 set "PY=%*"
exit /b

:winget
where winget >nul 2>&1
if errorlevel 1 echo [ERROR] winget missing, install %1 manually.& exit /b 1
winget install -e --id %1 --accept-source-agreements --accept-package-agreements
rem Reload PATH without restarting
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH=%%P;%PATH%"
exit /b

:fail
pause
exit /b 1
