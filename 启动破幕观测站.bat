@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 破幕观测站

set "PY_CMD="
where py >nul 2>nul
if errorlevel 1 goto try_python
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 goto try_python
set "PY_CMD=py -3"
goto run_app

:try_python
where python >nul 2>nul
if errorlevel 1 goto no_python
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 goto no_python
set "PY_CMD=python"
goto run_app

:no_python
echo.
echo Python 3.10 or newer was not found.
echo Install 64-bit Python 3.10+ and enable "Add Python to PATH", then try again.
echo.
pause
exit /b 1

:run_app
%PY_CMD% app.py %*
if errorlevel 1 goto app_error
exit /b 0

:app_error
echo.
echo 破幕观测站没有正常启动，请查看上方错误信息。
echo.
pause
exit /b 1
