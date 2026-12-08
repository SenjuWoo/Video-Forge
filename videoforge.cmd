@echo off
setlocal
set "VF_PY=%~dp0.venv\Scripts\python.exe"
if exist "%VF_PY%" (
  "%VF_PY%" -m videoforge %*
) else (
  rem no .venv yet: run straight from the source tree
  set "PYTHONPATH=%~dp0src;%PYTHONPATH%"
  python -m videoforge %*
)
exit /b %ERRORLEVEL%
