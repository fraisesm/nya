param([string]$Bind = '127.0.0.1:8000')

$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$logs = Join-Path $PSScriptRoot '.venv'
Push-Location -LiteralPath $PSScriptRoot

try {
    & $python manage.py migrate
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    $workerOptions = @{
        FilePath = $python
        WorkingDirectory = $PSScriptRoot
        ArgumentList = '-u', 'manage.py', 'run_event_scheduler'
        RedirectStandardOutput = Join-Path $logs 'events.stdout.log'
        RedirectStandardError = Join-Path $logs 'events.stderr.log'
        WindowStyle = 'Hidden'
        PassThru = $true
    }
    $eventWorker = Start-Process @workerOptions
    try {
        & $python manage.py runserver $Bind
        exit $LASTEXITCODE
    } finally {
        if (-not $eventWorker.HasExited) {
            $eventWorker.Kill()
            $eventWorker.WaitForExit()
        }
        $eventWorker.Dispose()
    }
} finally {
    Pop-Location
}
