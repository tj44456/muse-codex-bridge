@echo off
setlocal
cd /d "%~dp0"
if not "%~1"=="" goto withargs
python "%~dp0truevr.py" --validate --open
set "TRUEVR_EXIT=%ERRORLEVEL%"
pause
exit /b %TRUEVR_EXIT%
:withargs
python "%~dp0truevr.py" %*
exit /b %ERRORLEVEL%
