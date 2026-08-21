@echo off
title Project Zenith Emergency System
echo ========================================================
echo   PROJECT ZENITH -- EMERGENCY OPERATIONS & ROUTE SUITE  
echo ========================================================
echo [1/2] Launching Hospital Emergency Dashboard...
start "" "d:\CDS\cds-emergency-system\dashboard\index.html"
echo [2/2] Starting CDS Emergency Backend on Port 4000...
cd /d "d:\CDS\cds-backend"
"C:\Users\Achuta\AppData\Roaming\Antigravity\bin\agy-node.cmd" "dist\index.js"
pause
