$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .\.venv\Scripts\python.exe)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -q -r requirements.txt -r requirements-desktop.txt
if ($LASTEXITCODE -ne 0) { throw "pip install falló" }
$addData = @("--add-data", "static;static")
if (Test-Path app\static) { $addData += @("--add-data", "app/static;app/static") }
if (Test-Path app\templates) { $addData += @("--add-data", "app/templates;app/templates") }
.\.venv\Scripts\pyinstaller --noconfirm --onedir --windowed --name WorkspaceHub @addData --hidden-import aiosqlite --hidden-import passlib.handlers.bcrypt desktop.py
if ($LASTEXITCODE -ne 0) { throw "pyinstaller falló" }
Write-Host "OK: dist\WorkspaceHub\WorkspaceHub.exe"
