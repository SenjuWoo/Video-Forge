@echo off
setlocal
set "VF_PY=%~dp0.venv\Scripts\python.exe"
if exist "%VF_PY%" (
  "%VF_PY%" -m videoforge %*
) else (
  python -m videoforge %*
)
exit /b %ERRORLEVEL%
