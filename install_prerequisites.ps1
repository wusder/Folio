param(
  [Parameter(Mandatory=$true)][string]$AppDir,
  [Parameter(Mandatory=$true)][string]$PythonInstaller,
  [Parameter(Mandatory=$true)][string]$WebView2Installer,
  [Parameter(Mandatory=$true)][string]$VcRedistInstaller
)
$ErrorActionPreference = 'Stop'
$log = Join-Path $env:TEMP 'Folio-Prerequisite-Install.log'
try { Start-Transcript -Path $log -Append | Out-Null } catch {}

function Show-FolioError([string]$Message) {
  try {
    Add-Type -AssemblyName System.Windows.Forms -ErrorAction SilentlyContinue
    [System.Windows.Forms.MessageBox]::Show(
      "$Message`r`n`r`nЖурнал диагностики: $log",
      'Folio — не удалось подготовить Windows',
      [System.Windows.Forms.MessageBoxButtons]::OK,
      [System.Windows.Forms.MessageBoxIcon]::Error
    ) | Out-Null
  } catch { Write-Host $Message }
}

function Test-WebView2 {
  $id = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
  $paths = @(
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$id",
    "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$id",
    "HKCU:\Software\Microsoft\EdgeUpdate\Clients\$id"
  )
  foreach ($path in $paths) {
    try {
      $v = (Get-ItemProperty -LiteralPath $path -Name pv -ErrorAction Stop).pv
      if ($v -and $v -ne '0.0.0.0') { return $true }
    } catch {}
  }
  return $false
}

function Test-VcRuntime {
  $paths = @(
    'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64'
  )
  foreach ($path in $paths) {
    try {
      $x = Get-ItemProperty -LiteralPath $path -Name Installed -ErrorAction Stop
      if ([int]$x.Installed -eq 1) { return $true }
    } catch {}
  }
  return $false
}

function Test-PrivatePython([string]$Path) {
  if (-not (Test-Path -LiteralPath $Path)) { return $false }
  try {
    $v = (& $Path -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null | Out-String).Trim()
    return ($LASTEXITCODE -eq 0 -and $v -eq '3.13')
  } catch { return $false }
}

try {
  if (-not (Test-Path -LiteralPath $AppDir)) { throw "Папка приложения не найдена: $AppDir" }
  $python = Join-Path $AppDir 'runtime\python.exe'

  if (-not (Test-PrivatePython $python)) {
    Write-Host 'Устанавливаю приватный Python 3.13 в папку Folio…'
    if (-not (Test-Path -LiteralPath $PythonInstaller)) { throw 'В установщике отсутствует пакет Python 3.13.17.' }
    $runtimeDir = Join-Path $AppDir 'runtime'
    if (Test-Path -LiteralPath $runtimeDir) { Remove-Item -LiteralPath $runtimeDir -Recurse -Force }
    $argumentLine = '/quiet InstallAllUsers=0 TargetDir="' + $runtimeDir + '" PrependPath=0 Include_launcher=0 Include_test=0 Include_pip=1 Include_tcltk=0 Include_doc=0 Include_dev=0 Shortcuts=0'
    $p = Start-Process -FilePath $PythonInstaller -ArgumentList $argumentLine -Wait -PassThru
    if ($p.ExitCode -notin @(0, 3010)) { throw "Установщик Python вернул код $($p.ExitCode)." }
    if (-not (Test-PrivatePython $python)) { throw 'Python installer завершился, но runtime 3.13 не прошёл контрольную проверку.' }
  } else {
    Write-Host 'Приватный Python runtime уже исправен.'
  }

  if (-not (Test-WebView2)) {
    Write-Host 'WebView2 Runtime не найден — устанавливаю его…'
    if (-not (Test-Path -LiteralPath $WebView2Installer)) { throw 'В установщике отсутствует WebView2 Bootstrapper.' }
    $p = Start-Process -FilePath $WebView2Installer -ArgumentList '/silent /install' -Wait -PassThru
    if ($p.ExitCode -notin @(0, 1, 3)) { Write-Warning "WebView2 bootstrapper вернул код $($p.ExitCode), выполняю проверку наличия Runtime." }
    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline -and -not (Test-WebView2)) { Start-Sleep -Seconds 2 }
    if (-not (Test-WebView2)) { throw 'WebView2 Runtime не установился. Проверь интернет, затем повторно запусти Folio-Setup.exe.' }
  } else {
    Write-Host 'WebView2 Runtime уже установлен.'
  }

  if (-not (Test-VcRuntime)) {
    Write-Host 'Microsoft Visual C++ Runtime не найден — устанавливаю…'
    if (-not (Test-Path -LiteralPath $VcRedistInstaller)) { throw 'В установщике отсутствует пакет Microsoft Visual C++ Runtime.' }
    # VC++ is a machine-wide runtime. Ask Windows for elevation only when this
    # component is actually missing; cancelling UAC is reported as a clear error.
    $p = Start-Process -FilePath $VcRedistInstaller -ArgumentList '/install /quiet /norestart' -Verb RunAs -Wait -PassThru
    if ($p.ExitCode -notin @(0, 3010, 1638)) { throw "Microsoft Visual C++ Runtime вернул код $($p.ExitCode)." }
    if (-not (Test-VcRuntime)) { throw 'Visual C++ Runtime не прошёл проверку после установки.' }
  } else {
    Write-Host 'Microsoft Visual C++ Runtime уже установлен.'
  }

  Write-Host 'Все обязательные компоненты Folio проверены.'
  # The installers are no longer needed after a successful repair/install.
  foreach ($file in @($PythonInstaller, $WebView2Installer, $VcRedistInstaller, $PSCommandPath)) {
    try { Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue } catch {}
  }
  try { Stop-Transcript | Out-Null } catch {}
  exit 0
}
catch {
  $detail = $_.Exception.Message
  Write-Error $detail
  try { Stop-Transcript | Out-Null } catch {}
  Show-FolioError $detail
  exit 1
}
