@echo off
setlocal
cd /d "%~dp0"
if not exist main.py echo [CHYBA] Vedle launch.bat chybi main.py.& goto :fail

call :find_python
if defined PY goto :deps
echo Python 3.10+ s tkinter nenalezen, instaluji...
call :winget Python.Python.3.13
call :find_python
if not defined PY echo [CHYBA] Python se nenasel. Zavri okno a spust launch.bat znovu.& goto :fail

:deps
if /i "%~1"=="update" goto :pip
%PY% -c "import yt_dlp, yt_dlp_ejs, mutagen, PIL" >nul 2>&1
if not errorlevel 1 goto :tools

:pip
echo Instaluji / aktualizuji knihovny...
%PY% -m pip install -U "yt-dlp[default]" mutagen pillow
if errorlevel 1 echo [CHYBA] pip selhal.& goto :fail

:tools
where ffmpeg >nul 2>&1 && where ffprobe >nul 2>&1
if errorlevel 1 call :winget Gyan.FFmpeg
where ffmpeg >nul 2>&1 && where ffprobe >nul 2>&1
if errorlevel 1 echo [CHYBA] FFmpeg neni v PATH. Spust launch.bat znovu.& goto :fail

where deno >nul 2>&1 || where node >nul 2>&1
if errorlevel 1 call :winget DenoLand.Deno
where deno >nul 2>&1 || where node >nul 2>&1
if errorlevel 1 echo [VAROVANI] Chybi Deno/Node, stahovani z YouTube nemusi fungovat.& pause

echo Spoustim main.py...
%PY% main.py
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
if errorlevel 1 echo [CHYBA] Chybi winget, nainstaluj %1 rucne.& exit /b 1
winget install -e --id %1 --accept-source-agreements --accept-package-agreements
rem Nacti novou PATH bez restartu okna
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH=%%P;%PATH%"
exit /b

:fail
pause
exit /b 1
