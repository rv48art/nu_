@echo off
setlocal
python -ISB -X utf8 "%~dp0tools\nu.py" %*
exit /b %errorlevel%
