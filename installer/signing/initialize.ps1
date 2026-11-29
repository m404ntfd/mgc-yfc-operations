$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

foreach ($name in 'SIGNING_ENDPOINT','SIGNING_ACCOUNT','SIGNING_PROFILE','SIGNING_PUBLISHER') {
    if (-not [Environment]::GetEnvironmentVariable($name)) { throw "Configure $name in the release-signing environment first." }
}
$endpoint = [uri]$env:SIGNING_ENDPOINT
if ($endpoint.Scheme -ne 'https' -or $endpoint.Host -notmatch '^[a-z0-9]+\.codesigning\.azure\.net$' -or
    -not $endpoint.IsDefaultPort -or $endpoint.UserInfo -or $endpoint.Query -or $endpoint.Fragment -or
    $endpoint.AbsolutePath -ne '/') { throw 'Use the regional HTTPS endpoint shown by Microsoft Artifact Signing.' }

$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$tools = Join-Path $repo 'build/signing-tools'
New-Item -ItemType Directory -Path $tools -Force | Out-Null
& nuget install Microsoft.ArtifactSigning.Client -Version 1.0.151 -Source https://api.nuget.org/v3/index.json `
    -OutputDirectory $tools -NonInteractive
if ($LASTEXITCODE -ne 0) { throw 'Unable to install Microsoft signing tools.' }
$dlib = Join-Path $tools 'Microsoft.ArtifactSigning.Client.1.0.151/bin/x64/Azure.CodeSigning.Dlib.dll'
$sdkRoot = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits/10/bin'
$signTool = Get-ChildItem -LiteralPath $sdkRoot -Directory |
    Where-Object { $_.Name -match '^10\.0\.\d+\.\d+$' -and [version]$_.Name -ge [version]'10.0.22621.0' } |
    Sort-Object { [version]$_.Name } -Descending |
    ForEach-Object { Join-Path $_.FullName 'x64/signtool.exe' } |
    Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $signTool) { throw 'A current Windows SDK with x64 SignTool is required.' }
foreach ($tool in $signTool,$dlib) {
    $signature = Get-AuthenticodeSignature -LiteralPath $tool
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation(?:,|$)') {
        throw "Microsoft signing tool signature validation failed: $tool"
    }
}
$metadata = Join-Path $tools 'metadata.json'
@{
    Endpoint=$env:SIGNING_ENDPOINT
    CodeSigningAccountName=$env:SIGNING_ACCOUNT
    CertificateProfileName=$env:SIGNING_PROFILE
    # Only use the short-lived Azure CLI session supplied by azure/login OIDC.
    ExcludeCredentials=@('EnvironmentCredential','WorkloadIdentityCredential','ManagedIdentityCredential',
        'SharedTokenCacheCredential','VisualStudioCredential','VisualStudioCodeCredential',
        'AzurePowerShellCredential','AzureDeveloperCliCredential','InteractiveBrowserCredential')
} | ConvertTo-Json | Set-Content -LiteralPath $metadata -Encoding utf8
$env:SIGNING_SIGNTOOL = $signTool
$env:SIGNING_DLIB = $dlib
$env:SIGNING_METADATA = $metadata
if ($env:GITHUB_ENV) {
    "SIGNING_SIGNTOOL=$signTool","SIGNING_DLIB=$dlib","SIGNING_METADATA=$metadata" |
        Add-Content -LiteralPath $env:GITHUB_ENV -Encoding utf8
}
