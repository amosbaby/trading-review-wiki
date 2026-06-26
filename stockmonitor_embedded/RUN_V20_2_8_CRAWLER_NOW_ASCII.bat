@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:8186/api/crawl-now?targets=all' -TimeoutSec 60 | ConvertTo-Json -Depth 8 } catch { Write-Host $_; exit 2 }"
pause
