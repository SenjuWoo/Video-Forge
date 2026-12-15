@echo off
setlocal
set "VF_PY=%~dp0.venv\Scripts\python.exe"
if exist "%VF_PY%" (
  "%VF_PY%" -P -m videoforge %*
) else (
  rem no .venv yet: run straight from the source tree (-P: the caller's folder never shadows it)
  set "PYTHONPATH=%~dp0src;%PYTHONPATH%"
  python -P -m videoforge %*
)
exit /b %ERRORLEVEL%
