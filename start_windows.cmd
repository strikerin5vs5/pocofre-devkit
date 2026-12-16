@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || goto fail
py -3 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  py -3 -I -B -X utf8 start.py %*
  goto done
)
python -c "import sys" >nul 2>&1
if errorlevel 1 (
  echo Python 3 をインストールしてから起動してください。https://www.python.org/downloads/
  goto fail
)
python -I -B -X utf8 start.py %*
:done
if errorlevel 1 goto fail
popd
exit /b 0
:fail
pause
exit /b 1
