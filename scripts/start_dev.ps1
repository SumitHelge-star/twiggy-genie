# Twiggy Genie — Local Development Launcher (Windows PowerShell)
Write-Host "Starting Twiggy Genie Backend + Remote MCP Server on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\..\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

Start-Sleep -Seconds 2

Write-Host "Starting Twiggy Genie Frontend on http://localhost:3000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\..\frontend'; npm run dev"

Write-Host ""
Write-Host "Endpoints:" -ForegroundColor Yellow
Write-Host "  Web App:      http://localhost:3000"
Write-Host "  API Docs:     http://localhost:8000/docs"
Write-Host "  MCP Server:   http://localhost:8000/mcp  (Streamable HTTP, Bearer Auth)"
Write-Host "  Demo Account: aarav@twiggygenie.ai / Twiggy@2026"
