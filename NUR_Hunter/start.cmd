@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto python
py -3 hunter.py %*
goto end
:python
python hunter.py %*
:end
if errorlevel 1 echo Check Python 3.10+ at https://www.python.org/downloads/windows/ or close other Hunter windows.
pause
