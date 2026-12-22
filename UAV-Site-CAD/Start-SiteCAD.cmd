@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\sitecad-gui.exe" goto startgui
echo Setting up SiteCAD in .venv. Internet access is needed for the first installation.
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3.11 -m venv .venv
)
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto fail
:startgui
".venv\Scripts\python.exe" -m sitecad gui
if errorlevel 1 goto fail
exit /b 0
:fail
echo SiteCAD could not start. Check the Python 3.11 installation and the error above.
pause
exit /b 1
