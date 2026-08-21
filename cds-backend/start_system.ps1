# ======================================================================
# PROJECT ZENITH / CDS EMERGENCY RESPONSE SYSTEM LAUNCHER
# ======================================================================
Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  PROJECT ZENITH -- EMERGENCY OPERATIONS & ROUTE SUITE  " -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Cyan

# 1. Open Hospital Dashboard in Default Web Browser
Write-Host "[1/2] Launching Hospital Emergency Dashboard..." -ForegroundColor Yellow
Start-Process "d:\CDS\cds-emergency-system\dashboard\index.html"

# 2. Start Operations Backend (Port 4000)
Write-Host "[2/2] Starting CDS Emergency Backend on Port 4000..." -ForegroundColor Yellow
Set-Location "d:\CDS\cds-backend"
& "C:\Users\Achuta\AppData\Roaming\Antigravity\bin\agy-node.cmd" "dist\index.js"
