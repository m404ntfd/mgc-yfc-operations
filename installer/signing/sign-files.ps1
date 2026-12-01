param(
    [string[]]$Files,
    [string]$FileList,
    [string]$Directory,
    [switch]$VerifyOnly,
    [switch]$FirstParty
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if ($FileList) { $Files += @(Get-Content -LiteralPath $FileList -Raw | ConvertFrom-Json) }
if ($Directory) {
    $Files += @(Get-ChildItem -LiteralPath $Directory -Recurse -File |
        Where-Object { $_.Extension -in '.exe','.dll','.pyd','.ocx','.sys','.ps1' } |
        Select-Object -ExpandProperty FullName)
}
$Files = @($Files | Where-Object { $_ } | Sort-Object -Unique)
if (-not $Files.Count) { throw 'No files were selected for signature validation.' }
if (-not $env:SIGNING_PUBLISHER) { throw 'SIGNING_PUBLISHER must be the verified certificate publisher name.' }
if (-not $VerifyOnly) {
    foreach ($name in 'SIGNING_SIGNTOOL','SIGNING_DLIB','SIGNING_METADATA') {
        $value = [Environment]::GetEnvironmentVariable($name)
        if (-not $value -or -not (Test-Path -LiteralPath $value -PathType Leaf)) {
            throw "Missing signing prerequisite: $name. Unsigned releases are not permitted."
        }
    }
}

foreach ($file in $Files) {
    $path = (Get-Item -LiteralPath $file -ErrorAction Stop).FullName
    $signature = Get-AuthenticodeSignature -LiteralPath $path
    $signedHere = $false
    if ($signature.Status -eq 'NotSigned' -and -not $VerifyOnly) {
        & $env:SIGNING_SIGNTOOL sign /fd SHA256 /tr http://timestamp.acs.microsoft.com /td SHA256 `
            /dlib $env:SIGNING_DLIB /dmdf $env:SIGNING_METADATA $path
        if ($LASTEXITCODE -ne 0) { throw "Signing failed: $path" }
        $signature = Get-AuthenticodeSignature -LiteralPath $path
        $signedHere = $true
    }
    # Never overwrite a broken signature or replace a valid third-party signature.
    if ($signature.Status -ne 'Valid' -or $signature.SignatureType -ne 'Authenticode') {
        throw "Untrusted or missing embedded signature ($($signature.Status)): $path"
    }
    if (-not $signature.TimeStamperCertificate) { throw "Missing trusted timestamp: $path" }
    $eku = @($signature.SignerCertificate.Extensions |
        Where-Object { $_.Oid.Value -eq '2.5.29.37' } |
        ForEach-Object { $_.EnhancedKeyUsages } | ForEach-Object { $_.Value })
    if ('1.3.6.1.4.1.311.10.3.13' -in $eku) { throw "A test/lifetime-only certificate cannot be used for a release: $path" }
    if ($FirstParty -or $signedHere) {
        $publisher = $signature.SignerCertificate.GetNameInfo(
            [System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false)
        if ($publisher -cne $env:SIGNING_PUBLISHER) { throw "Unexpected publisher on $path : $publisher" }
    }
    Write-Host "Verified: $([IO.Path]::GetFileName($path))"
}
