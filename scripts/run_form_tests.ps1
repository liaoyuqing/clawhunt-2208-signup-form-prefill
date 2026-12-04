# 一键跑通验收用例并落证据日志。
# 用法：pwsh -File scripts/run_form_tests.ps1
# 等价于 python scripts/run_checks.py，额外把结果追加到 docs/checks/unit.log。
$ErrorActionPreference = "Continue"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    $logDir = Join-Path $repoRoot "docs/checks"
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    $logFile = Join-Path $logDir "unit.log"

    Write-Output "== command: python scripts/run_checks.py"
    $output = & python scripts/run_checks.py 2>&1
    $exitCode = $LASTEXITCODE
    $output | Out-File -FilePath $logFile -Encoding utf8 -Append

    Write-Output "== command: alembic upgrade head"
    $alembicOutput = & alembic upgrade head 2>&1
    $alembicExit = $LASTEXITCODE
    $alembicOutput | Out-File -FilePath $logFile -Encoding utf8 -Append

    "EXIT pytest=$exitCode alembic=$alembicExit" | Out-File -FilePath $logFile -Encoding utf8 -Append
    Write-Output "pytest exit=$exitCode ; alembic exit=$alembicExit"
    Write-Output "log: $logFile"
    if ($exitCode -ne 0) { exit $exitCode }
    exit $alembicExit
} finally {
    Pop-Location
}