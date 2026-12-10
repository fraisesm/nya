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
    $workers = @()
    try {
        $workers += Start-Process @workerOptions
        $workerOptions.ArgumentList = '-u', 'manage.py', 'send_applicant_campaigns', '--watch'
        $workerOptions.RedirectStandardOutput = Join-Path $logs 'mail.stdout.log'
        $workerOptions.RedirectStandardError = Join-Path $logs 'mail.stderr.log'
        $workers += Start-Process @workerOptions
        & $python manage.py runserver $Bind
        exit $LASTEXITCODE
    } finally {
        foreach ($worker in $workers) {
            if (-not $worker.HasExited) {
                $worker.Kill()
                $worker.WaitForExit()
            }
            $worker.Dispose()
        }
    }
} finally {
    Pop-Location
}
