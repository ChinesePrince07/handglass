# Handglass installer for Windows 10/11.
#   irm https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.ps1 | iex
# Installs uv (if needed) and Handglass, then adds Start menu and desktop shortcuts.
# Nothing runs as administrator; everything lives in your user profile.

$ErrorActionPreference = 'Stop'
$repo = 'https://github.com/ChinesePrince07/handglass'

function Say($text, $color = 'Gray') { Write-Host $text -ForegroundColor $color }

Say "`n  Handglass  -  your iPhone, on your PC`n" 'White'

# 1. uv: a small, fast Python installer. It brings its own Python, so nothing else is needed.
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Say '  Installing uv (Python manager)...'
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" *> $null
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

# 2. Handglass itself (a uv "tool": its own private environment, on your PATH).
Say '  Installing Handglass...'
# Upgrading: a running Handglass locks its own files, so close it first.
# Close only the launchers. The device engine sees its stdin close and shuts down by itself,
# which releases the iPhone's camera; force-killing it would leave the camera blocked.
$launcher = '\\handglass(-app)?\.exe'
$engine = 'handglass\.engine_main'
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match $launcher -and $_.CommandLine -notmatch $engine } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
$deadline = (Get-Date).AddSeconds(15)
do {
    Start-Sleep -Milliseconds 500
    $left = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
              Where-Object { $_.CommandLine -match $engine })
} while ($left.Count -gt 0 -and (Get-Date) -lt $deadline)
# Anything still holding Handglass files after that is stuck: force it.
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match 'uv\\tools\\handglass\\|\\handglass(-app)?\.exe' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 500
# Windows PowerShell 5.1 turns a program's stderr into errors under 'Stop', so relax it here.
$ErrorActionPreference = 'Continue'
uv tool install --force --quiet --python 3.13 "git+$repo"
$ErrorActionPreference = 'Stop'
if ($LASTEXITCODE -ne 0) { Say "  Install failed. Try: uv tool install --python 3.13 git+$repo" 'Red'; return }
$bin = (uv tool dir --bin).Trim()
$app = Join-Path $bin 'handglass-app.exe'

# 3. Shortcuts (Start menu + desktop), with the Handglass icon.
$icon = Get-ChildItem -Path (uv tool dir).Trim() -Recurse -Filter icon.ico -ErrorAction SilentlyContinue |
        Where-Object FullName -like '*handglass*web*' | Select-Object -First 1
$shell = New-Object -ComObject WScript.Shell
foreach ($dir in @([Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('Desktop'))) {
    $lnk = $shell.CreateShortcut((Join-Path $dir 'Handglass.lnk'))
    $lnk.TargetPath = $app
    $lnk.WorkingDirectory = $env:USERPROFILE
    $lnk.Description = 'Mirror and control your iPhone'
    if ($icon) { $lnk.IconLocation = $icon.FullName }
    $lnk.Save()
}

# 4. Apple's USB driver comes with the Apple Devices app (or iTunes).
$apple = (Get-AppxPackage -Name 'AppleInc.AppleDevices' -ErrorAction SilentlyContinue) -or
         (Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -match 'Apple Mobile Device' })
if (-not $apple) {
    Say "`n  One more thing: install Apple Devices from the Microsoft Store so Windows can talk to your iPhone." 'Yellow'
    Say '  Opening the Store page...' 'Yellow'
    Start-Process 'ms-windows-store://pdp/?ProductId=9NP83LWLPZ9K'
}

Say "`n  Done. Next:" 'Green'
Say '   1. Plug your iPhone in with a cable, unlock it and tap Trust.'
Say '   2. Turn on Developer Mode (Settings > Privacy & Security > Developer Mode), restart the iPhone.'
Say '   3. Open Handglass from the Start menu.  Stuck? run:  handglass doctor'
Say ''
