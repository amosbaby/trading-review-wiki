param(
  [string]$Stage = "0927",
  [string]$Ai = "1"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$outDir = Join-Path $root "data\morning_validation"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$url = "http://127.0.0.1:8186/api/morning-validator/run?stage=$Stage&ai=$Ai&crawl=0"
try {
  $res = Invoke-RestMethod -Uri $url -TimeoutSec 180
  $res | ConvertTo-Json -Depth 20 | Out-File -Encoding UTF8 (Join-Path $outDir "task_$Stage.log")
  Write-Host "R9 morning validation done: $Stage"
} catch {
  $_ | Out-File -Encoding UTF8 (Join-Path $outDir "task_$Stage.err")
  Write-Host "R9 morning validation failed: $Stage"
  exit 1
}
