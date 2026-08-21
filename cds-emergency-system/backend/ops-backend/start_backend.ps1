param (
    [bool]$InstallDeps = $true
)

Write-Host "=== CDS Backend Environment Setup ===" -ForegroundColor Cyan

# 1. Check and Install Node.js
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Host "[!] Node.js not found. Installing via winget..." -ForegroundColor Yellow
    winget install OpenJS.NodeJS -e --accept-source-agreements --accept-package-agreements
    Write-Host "[*] Please restart your terminal after Node.js is installed." -ForegroundColor Red
    exit
} else {
    Write-Host "[OK] Node.js is installed." -ForegroundColor Green
}

# 2. Check and Install MongoDB
$mongoService = Get-Service -Name "MongoDB" -ErrorAction SilentlyContinue
if ($mongoService) {
    if ($mongoService.Status -ne 'Running') {
        Write-Host "[!] MongoDB service is stopped. Starting it..." -ForegroundColor Yellow
        Start-Service MongoDB -ErrorAction SilentlyContinue
    }
    Write-Host "[OK] MongoDB is running locally." -ForegroundColor Green
} else {
    Write-Host "[!] MongoDB not found. Installing MongoDB Server via winget..." -ForegroundColor Yellow
    winget install MongoDB.Server -e --accept-source-agreements --accept-package-agreements
    Start-Sleep -Seconds 10
    Start-Service MongoDB -ErrorAction SilentlyContinue
    Write-Host "[OK] MongoDB check completed." -ForegroundColor Green
}

# 3. Setup and Run Backend
Write-Host "=== Starting CDS Backend ===" -ForegroundColor Cyan
Set-Location -Path "d:\CDS\backend"

if ($InstallDeps) {
    Write-Host "[*] Installing NPM dependencies..." -ForegroundColor Yellow
    npm install
}

Write-Host "[OK] Launching Node.js Server..." -ForegroundColor Green
node server.js
