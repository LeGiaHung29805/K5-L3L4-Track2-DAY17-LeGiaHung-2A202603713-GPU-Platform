$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$taskRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$taskEvidence = Join-Path $taskRoot 'results\bonus\driver_setup'
$taskReceiptPath = Join-Path $taskEvidence 'installation.json'
$taskPrincipal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Windows UAC/Administrator required.' }
if (Test-Path -LiteralPath $taskReceiptPath) { throw 'Refusing to overwrite an installation receipt.' }
$taskPrepared = Get-Content -LiteralPath (Join-Path $taskEvidence 'preparation.json') -Raw | ConvertFrom-Json
$taskExtraction = Get-Content -LiteralPath (Join-Path $taskEvidence 'extraction.json') -Raw | ConvertFrom-Json
$taskInf = Join-Path $taskRoot 'data\driver57270\extracted\Display.Driver\nvaci.inf'
$taskExpected = $taskExtraction.files | Where-Object { $_.path -eq 'data/driver57270/extracted/Display.Driver/nvaci.inf' }
$taskHash = (Get-FileHash -LiteralPath $taskInf -Algorithm SHA256).Hash.ToLowerInvariant()
if ($taskHash -ne $taskExpected.sha256) { throw 'INF differs from the verified NVIDIA package.' }
$taskSignature = Get-AuthenticodeSignature -LiteralPath $taskInf
if ($taskSignature.Status -ne 'Valid') { throw 'Driver INF/catalog signature invalid.' }
$taskStarted = [DateTime]::UtcNow.ToString('o')
$taskBefore = (& nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | Out-String).Trim()
# Supported Windows driver installation; no /force, /delete-driver, /uninstall or /reboot.
$taskOutput = @(& pnputil.exe /add-driver $taskInf /install 2>&1 | ForEach-Object { [string]$_ })
$taskCode = $LASTEXITCODE
# Persist the native code immediately, before inspecting other files or logs.
$taskResult = [ordered]@{
    started_utc=$taskStarted
    completed_utc=[DateTime]::UtcNow.ToString('o')
    runner_sha256=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
    method='windows_pnputil'
    administrator=$true
    command=@('pnputil.exe','/add-driver','data/driver57270/extracted/Display.Driver/nvaci.inf','/install')
    official_installer_sha256=$taskPrepared.installer_sha256
    payload_inf_sha256=$taskHash
    driver_inf_signature=[string]$taskSignature.Status
    exit_code=$taskCode
    reboot_required=($taskCode -eq 3010)
    automatic_reboot_requested=$false
    before=$taskBefore
    native_output=$taskOutput
    after=$null
    prior_nvidia_wrapper_attempt='results/bonus/driver_setup/nvidia_attempt1.json'
}
[IO.File]::WriteAllText($taskReceiptPath, (($taskResult | ConvertTo-Json -Depth 8) + "`n"), [Text.UTF8Encoding]::new($false))
$taskResult.after = (& nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | Out-String).Trim()
$taskResult['installed_product_after'] = @(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -like 'NVIDIA Graphics*' } | ForEach-Object {
        [ordered]@{ DisplayName=$_.DisplayName; DisplayVersion=$_.DisplayVersion; InstallDate=$_.InstallDate }
    })
[IO.File]::WriteAllText($taskReceiptPath, (($taskResult | ConvertTo-Json -Depth 8) + "`n"), [Text.UTF8Encoding]::new($false))
if ($taskCode -ne 0) { throw ('PnPUtil returned ' + $taskCode) }
