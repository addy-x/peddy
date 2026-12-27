# Peddy를 이 사용자 계정에 설치하거나 지운다 (관리자 권한 필요 없음).
#   powershell -ExecutionPolicy Bypass -File packaging\install.ps1
#   powershell -ExecutionPolicy Bypass -File packaging\install.ps1 -Uninstall
# Source: 설치 파일이 앱을 풀어 둔 폴더. Update: 쓰던 것을 새 버전으로 바꿀 때. 로그인할 때 켜지게 할지는 쓰던 그대로 둔다
param([string]$Source, [switch]$Uninstall, [switch]$Update)
$ErrorActionPreference = 'Stop'

$name = 'Peddy'
$dir = Join-Path $env:LOCALAPPDATA "Programs\$name"
$exe = Join-Path $dir "$name.exe"
$link = Join-Path ([Environment]::GetFolderPath('Programs')) "$name.lnk"
$uninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$name"
$startup = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
           'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'

# 막 꺼진 앱이나 백신이 파일을 잠깐 잡고 있을 수 있어 몇 번 다시 해 본다.
function Retry([scriptblock]$do) {
    for ($i = 1; ; $i++) {
        try { & $do; return } catch { if ($i -ge 15) { throw }; Start-Sleep -Milliseconds 300 }
    }
}

function Remove-Tree([string]$path) {
    if (Test-Path -LiteralPath $path) { Retry { Remove-Item -LiteralPath $path -Recurse -Force } }
}

function Get-App { Get-Process -Name $name -ErrorAction SilentlyContinue | Where-Object Path -eq $exe }

# 켜져 있으면 스스로 끝내 달라고 알리고(0.13.0부터 알아듣는다, peddy\app.py), 5초가 지나면 끈다.
function Stop-App {
    if (-not (Get-App)) { return }
    $quit = $null
    if ([Threading.EventWaitHandle]::TryOpenExisting('Local\peddy-quit', [ref]$quit)) {
        $quit.Set() | Out-Null
        $quit.Dispose()
        for ($i = 0; $i -lt 25 -and (Get-App); $i++) { Start-Sleep -Milliseconds 200 }
    }
    Get-App | ForEach-Object {
        Stop-Process -InputObject $_ -Force
        $_.WaitForExit(5000) | Out-Null
    }
}

if ($Uninstall) {
    Set-Location $env:TEMP   # 지울 폴더 안에서 실행됐어도 지울 수 있게
    Stop-App
    foreach ($folder in $dir, "$dir.new", "$dir.old") { Remove-Tree $folder }
    foreach ($key in $startup) { Remove-ItemProperty -Path $key -Name $name -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }
    if (Test-Path $uninstallKey) { Remove-Item $uninstallKey }
    Write-Host "$name 을(를) 지웠어요. 설정, 기록, 내 그림(~\.peddy)은 남겨 뒀어요."
    return
}

$built = if ($Source) { $Source } else { Join-Path (Split-Path $PSScriptRoot) "dist\$name" }
if (-not (Test-Path -LiteralPath "$built\$name.exe")) { throw "먼저 packaging\build.py로 빌드하세요: $built" }

# 새 파일을 옆에 다 복사한 다음에 앱을 끄고 바꾼다. 실패하면 쓰던 것이 그대로 남는다.
$new, $old = "$dir.new", "$dir.old"
New-Item -ItemType Directory -Force (Split-Path $dir) | Out-Null
if ((Test-Path -LiteralPath $old) -and -not (Test-Path -LiteralPath $dir)) { Move-Item -LiteralPath $old -Destination $dir }   # 지난번에 바꾸다 끊겼다
try {
    Remove-Tree $new
    Copy-Item -LiteralPath $built -Destination $new -Recurse
    Copy-Item -LiteralPath $PSCommandPath -Destination "$new\install.ps1"
    Stop-App
    Remove-Tree $old
    $had = Test-Path -LiteralPath $dir
    if ($had) { Retry { Move-Item -LiteralPath $dir -Destination $old } }
    try { Retry { Move-Item -LiteralPath $new -Destination $dir } }
    catch { if ($had) { Move-Item -LiteralPath $old -Destination $dir }; throw }
} catch {
    try { Remove-Tree $new } catch { }
    throw
}
try { Remove-Tree $old } catch { }     # 남아도 다음에 설치할 때 지운다

$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = $exe
$s.WorkingDirectory = $dir
$s.Description = '작업 표시줄 위를 다니는 펫'
$s.Save()

# 로그인할 때 켜지게. peddy\autostart.py의 set(True)와 같은 값을 쓴다 (트레이 메뉴에서 끌 수 있다)
if (-not $Update) {
    $run, $approved = $startup
    Remove-ItemProperty -Path $approved -Name $name -ErrorAction SilentlyContinue   # 작업 관리자에서 꺼 둔 표시가 남으면 안 켜진다
    if (-not (Test-Path $run)) { New-Item $run -Force | Out-Null }
    Set-ItemProperty $run $name "`"$exe`" --autostart"
}

# Windows 설정 > 앱 > 설치된 앱에 나오고 거기서 지울 수 있게
New-Item $uninstallKey -Force | Out-Null
$version = (Get-Item -LiteralPath $exe).VersionInfo.ProductVersion
$size = [int]((Get-ChildItem -LiteralPath $dir -Recurse -File | Measure-Object Length -Sum).Sum / 1KB)
$ps = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
Set-ItemProperty $uninstallKey DisplayName $name
Set-ItemProperty $uninstallKey DisplayVersion $version
Set-ItemProperty $uninstallKey DisplayIcon $exe
Set-ItemProperty $uninstallKey InstallLocation $dir
Set-ItemProperty $uninstallKey UninstallString "`"$ps`" -NoProfile -ExecutionPolicy Bypass -File `"$dir\install.ps1`" -Uninstall"
Set-ItemProperty $uninstallKey EstimatedSize $size -Type DWord
Set-ItemProperty $uninstallKey NoModify 1 -Type DWord
Set-ItemProperty $uninstallKey NoRepair 1 -Type DWord

Write-Host "$name $version 설치 끝: $dir"
Write-Host '시작 메뉴에서 "Peddy"로 검색해 켜세요. 다음 로그인부터는 저절로 켜져요.'
