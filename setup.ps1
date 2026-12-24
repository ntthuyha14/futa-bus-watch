# Cai dat FutaBusWatch tren may Windows moi.
# Chay: chuot phai setup.ps1 > Run with PowerShell
#   hoac: powershell -ExecutionPolicy Bypass -File setup.ps1
param([int]$Minutes = 5)
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Host "Chua co Python. Cai Python 3 tu https://www.python.org/downloads/ (tick 'Add python.exe to PATH') roi chay lai." -ForegroundColor Red
    exit 1
}

Write-Host "1/4 Cai thu vien playwright..."
python -m pip install --upgrade playwright
Write-Host "2/4 Tai trinh duyet Chromium..."
python -m playwright install chromium

Write-Host "3/4 Kiem tra thu..."
Remove-Item "$dir\state.json" -ErrorAction SilentlyContinue
python "$dir\futa_watch.py"
python "$dir\futa_watch.py" --test

Write-Host "4/4 Dang ky Task Scheduler ($Minutes phut/lan)..."
$pyw = Join-Path (Split-Path -Parent (Get-Command python).Source) "pythonw.exe"
$action = New-ScheduledTaskAction -Execute $pyw -Argument "`"$dir\futa_watch.py`"" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $Minutes)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "FutaBusWatch" -Action $action -Trigger $trigger -Settings $settings -Description "Bao khi futabus.vn mo ban ve" -Force | Out-Null

Write-Host "XONG. Neu vua thay thong bao 'FUTA: TEST' la moi thu hoat dong." -ForegroundColor Green
Write-Host "Go bo: Unregister-ScheduledTask -TaskName FutaBusWatch -Confirm:`$false"
