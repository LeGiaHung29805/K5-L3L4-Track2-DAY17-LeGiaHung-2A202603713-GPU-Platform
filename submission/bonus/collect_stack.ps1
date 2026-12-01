$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$taskOutput = Join-Path $taskRoot 'results\bonus\driver_setup\windows_stack.json'
if (Test-Path -LiteralPath $taskOutput) { throw 'Refusing to overwrite a previous evidence record.' }
$taskGpu = @(Get-CimInstance Win32_PnPSignedDriver -Filter "DeviceName LIKE '%NVIDIA GeForce%'" | ForEach-Object {
    [ordered]@{
        DeviceName = $_.DeviceName
        DriverVersion = $_.DriverVersion
        DriverDateUtc = $_.DriverDate.ToUniversalTime().ToString('o')
        InfName = $_.InfName
        IsSigned = $_.IsSigned
        Signer = $_.Signer
    }
})
$taskInstalled = @(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -like 'NVIDIA Graphics*' } | ForEach-Object {
        [ordered]@{ DisplayName=$_.DisplayName; DisplayVersion=$_.DisplayVersion; InstallDate=$_.InstallDate }
    })
$taskDriverDirectory = 'C:\Windows\System32\DriverStore\FileRepository\nvaci.inf_amd64_ae989a4c83be7ee1'
$taskFiles = @(
    'C:\Windows\INF\oem24.inf',
    (Join-Path $taskDriverDirectory 'nvaci.inf'),
    'C:\Windows\System32\nvcuda.dll',
    'C:\Windows\System32\nvidia-smi.exe',
    (Join-Path $taskDriverDirectory 'nvlddmkm.sys')
)
$taskSignatures = @(foreach ($taskFile in $taskFiles) {
    $taskItem = Get-Item -LiteralPath $taskFile
    $taskSignature = Get-AuthenticodeSignature -LiteralPath $taskFile
    [ordered]@{
        name = $taskItem.Name
        file_version = $taskItem.VersionInfo.FileVersion
        bytes = $taskItem.Length
        sha256 = (Get-FileHash -LiteralPath $taskFile -Algorithm SHA256).Hash.ToLowerInvariant()
        signature_status = [string]$taskSignature.Status
        signer = if ($taskSignature.SignerCertificate) { $taskSignature.SignerCertificate.Subject } else { $null }
    }
})
$taskPrincipal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
$taskResult = [ordered]@{
    collected_utc = [DateTime]::UtcNow.ToString('o')
    collector_sha256 = (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
    is_administrator = $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    gpu_signed_driver = $taskGpu
    installed_product = $taskInstalled
    files = $taskSignatures
    scope = 'Read-only CIM, installed product and selected driver files; no device instance or account name collected.'
}
[IO.Directory]::CreateDirectory((Split-Path -Parent $taskOutput)) | Out-Null
[IO.File]::WriteAllText($taskOutput, (($taskResult | ConvertTo-Json -Depth 8) + "`n"), [Text.UTF8Encoding]::new($false))
$taskResult | ConvertTo-Json -Depth 8
