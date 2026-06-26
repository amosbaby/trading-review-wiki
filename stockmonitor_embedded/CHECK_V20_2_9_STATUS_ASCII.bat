@echo off
setlocal EnableExtensions
powershell -NoProfile -ExecutionPolicy Bypass -Command "Write-Host 'health'; Invoke-RestMethod -Uri 'http://127.0.0.1:8186/api/health' -TimeoutSec 5 | ConvertTo-Json -Depth 8; Write-Host 'lite'; Invoke-RestMethod -Uri 'http://127.0.0.1:8186/api/workbench-lite?limit=40' -TimeoutSec 8 | ConvertTo-Json -Depth 8; Write-Host 'concept-flow-replay'; Invoke-RestMethod -Uri 'http://127.0.0.1:8186/api/concept-flow-replay' -TimeoutSec 8 | ConvertTo-Json -Depth 8; Write-Host 'ai-review-center'; Invoke-RestMethod -Uri 'http://127.0.0.1:8186/api/ai-review-center' -TimeoutSec 8 | ConvertTo-Json -Depth 8; Write-Host 'closed-loop'; Invoke-RestMethod -Uri 'http://127.0.0.1:8186/api/closed-loop-suite' -TimeoutSec 8 | ConvertTo-Json -Depth 8"
pause
