@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
echo [1/4] Installing a private copy of uv and Python 3.12...
if not exist ".tools" mkdir ".tools"
if not exist ".tools\uv-0.14.0\uv.exe" (
  curl.exe -fLSs --retry 2 -o ".tools\uv.zip" "https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip" || goto fail
  powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if ((Get-FileHash -LiteralPath '.tools\uv.zip' -Algorithm SHA256).Hash -ne '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f') { throw 'uv checksum mismatch' }; Expand-Archive -LiteralPath '.tools\uv.zip' -DestinationPath '.tools\uv-0.14.0' -Force" || goto fail
)
".tools\uv-0.14.0\uv.exe" sync --locked --python 3.12 || goto fail
echo [2/4] Installing offline voice models...
".venv\Scripts\python.exe" -m sense.models || goto fail
echo [3/4] Installing the local vision and chat model...
".venv\Scripts\python.exe" -m scripts.install_ai || goto fail
echo [4/4] Testing the local command engine...
".venv\Scripts\python.exe" -m unittest || goto fail
echo Ready. Double-click Start.cmd to open Sense or Test.cmd to check Windows and GPU.
pause
exit /b 0
:fail
echo Setup incomplete. See the error above. Run Setup.cmd again after resolving it.
pause
exit /b 1
