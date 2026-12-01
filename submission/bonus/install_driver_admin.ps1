param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$taskEvidence = Join-Path $taskRoot 'results\bonus\driver_setup'
$taskPrivateLog = Join-Path $taskRoot 'data\driver57270\installation-logs'
[IO.Directory]::CreateDirectory($taskPrivateLog) | Out-Null
$taskStatusPath = Join-Path $taskPrivateLog 'status.json'
$taskReceiptPath = Join-Path $taskEvidence 'installation.json'

function Write-TaskJson($taskPath, $taskObject) {
    [IO.File]::WriteAllText($taskPath, (($taskObject | ConvertTo-Json -Depth 10) + "`n"), [Text.UTF8Encoding]::new($false))
}

try {
    if ((Test-Path -LiteralPath $taskReceiptPath) -and -not $CheckOnly) { throw 'Installation receipt already exists; refusing to overwrite it.' }
    $taskPrepared = Get-Content -LiteralPath (Join-Path $taskEvidence 'preparation.json') -Raw | ConvertFrom-Json
    $taskExtracted = Get-Content -LiteralPath (Join-Path $taskEvidence 'extraction.json') -Raw | ConvertFrom-Json
    $taskSetup = Join-Path $taskRoot $taskExtracted.setup_path
    $taskSignature = Get-AuthenticodeSignature -LiteralPath $taskSetup
    if ($taskSignature.Status -ne 'Valid' -or $taskSignature.SignerCertificate.Subject -notlike '*NVIDIA Corporation*') {
        throw 'Extracted NVIDIA setup signature is not valid.'
    }
    foreach ($taskFile in $taskExtracted.files) {
        $taskFilePath = Join-Path $taskRoot $taskFile.path
        if ((Get-FileHash -LiteralPath $taskFilePath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $taskFile.sha256) {
            throw ('Extracted package changed: ' + $taskFile.path)
        }
    }
    $taskPrincipal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    $taskAdmin = $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if ($CheckOnly) {
        [ordered]@{ preflight='PASS'; administrator=$taskAdmin; driver='572.70'; setup=$taskExtracted.setup_path; files_verified=$taskExtracted.files.Count; system_modified=$false } | ConvertTo-Json
        exit 0
    }
    if (-not $taskAdmin) { throw 'Windows Administrator/UAC consent is required. This script does not bypass UAC.' }
    $taskBefore = (& nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | Out-String).Trim()
    if ($taskBefore -notmatch ', 572\.70$') { throw 'Current driver is no longer 572.70; review the package before installation.' }
    $taskArguments = @('-s', '-n', 'Display.Driver', ('-log:' + $taskPrivateLog), '-loglevel:6')
    $taskStarted = [DateTime]::UtcNow.ToString('o')
    Write-TaskJson $taskStatusPath ([ordered]@{ state='installing'; started_utc=$taskStarted; automatic_reboot=$false })
    # Install only Display.Driver. -n prevents an automatic reboot. No clean/uninstall option.
    $taskProcess = Start-Process -FilePath $taskSetup -ArgumentList $taskArguments -WorkingDirectory (Split-Path -Parent $taskSetup) -WindowStyle Hidden -Wait -PassThru
    $taskCode = $taskProcess.ExitCode
    Write-TaskJson (Join-Path $taskEvidence 'nvidia_native_exit.json') ([ordered]@{
        started_utc=$taskStarted; completed_utc=[DateTime]::UtcNow.ToString('o'); exit_code=$taskCode;
        administrator=$taskAdmin; runner_sha256=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
    })
    $taskAfter = (& nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | Out-String).Trim()
    $taskProduct = @(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -like 'NVIDIA Graphics*' } | ForEach-Object {
            [ordered]@{ DisplayName=$_.DisplayName; DisplayVersion=$_.DisplayVersion; InstallDate=$_.InstallDate }
        })
    $taskLogs = @(Get-ChildItem -LiteralPath $taskPrivateLog -File -Recurse | Where-Object { $_.Name -ne 'status.json' } | ForEach-Object {
        $taskLogHash = $null
        $taskHashStatus = 'complete'
        try { $taskLogHash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() }
        catch { $taskHashStatus = 'active_or_unreadable; hash omitted' }
        [ordered]@{ path=$_.FullName.Substring($taskRoot.Length + 1).Replace('\','/'); bytes=$_.Length; sha256=$taskLogHash; hash_status=$taskHashStatus }
    })
    $taskReceipt = [ordered]@{
        started_utc=$taskStarted
        completed_utc=[DateTime]::UtcNow.ToString('o')
        runner_sha256=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
        administrator=$taskAdmin
        setup_sha256=(Get-FileHash -LiteralPath $taskSetup -Algorithm SHA256).Hash.ToLowerInvariant()
        official_installer_sha256=$taskPrepared.installer_sha256
        component='Display.Driver'
        arguments=$taskArguments
        exit_code=$taskCode
        reboot_required=($taskCode -eq 1)
        automatic_reboot_requested=$false
        before=$taskBefore
        after=$taskAfter
        installed_product_after=$taskProduct
        private_log_files=$taskLogs
        raw_logs_published=$false
        provenance='Authorized project runner; Windows UAC elevation required; no account name or device instance collected.'
    }
    Write-TaskJson $taskReceiptPath $taskReceipt
    if ($taskCode -notin @(0,1)) { throw ('NVIDIA setup failed with exit code ' + $taskCode) }
    if ($taskAfter -notmatch ', 572\.70$') { throw 'Driver query after installation does not match 572.70.' }
    Write-TaskJson $taskStatusPath ([ordered]@{ state=if ($taskCode -eq 0) { 'installed' } else { 'reboot_required' }; exit_code=$taskCode; completed_utc=[DateTime]::UtcNow.ToString('o') })
} catch {
    if (-not $CheckOnly) { Write-TaskJson $taskStatusPath ([ordered]@{ state='failed'; completed_utc=[DateTime]::UtcNow.ToString('o'); message=$_.Exception.Message }) }
    throw
}
