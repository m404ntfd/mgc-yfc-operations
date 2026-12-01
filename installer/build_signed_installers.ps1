$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $repo
$compiler = 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
if (-not (Test-Path -LiteralPath $compiler)) { throw 'Install Inno Setup 6 before building installers.' }
$signScript = Join-Path $repo 'installer/signing/sign-files.ps1'
$pwsh = (Get-Command pwsh -ErrorAction Stop).Source
$signCommand = '$q' + $pwsh + '$q -NoProfile -NonInteractive -File $q' + $signScript + '$q -FirstParty -Files $f'
$version = (Get-Content -LiteralPath VERSION -Raw).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid release version.' }
$mode = & python installer/release_policy.py
if ($LASTEXITCODE -ne 0 -or $mode -notin @('signed','unsigned')) { throw 'Release authorization could not be checked.' }
& python installer/build_signed_app.py verify-all
if ($LASTEXITCODE -ne 0) { throw 'The application payload check failed.' }
if ($mode -eq 'signed') { & $signScript -Directory runtime -VerifyOnly }
foreach ($definition in 'setup','pos','office','store_ops','suite') {
    if ($mode -eq 'signed') {
        & $compiler "/DAppVersion=$version" ("/Scoastyouth=" + $signCommand) "installer/$definition.iss"
    } else {
        & $compiler "/DAppVersion=$version" '/DAuthorizedUnsignedRelease=1' "installer/$definition.iss"
    }
    if ($LASTEXITCODE -ne 0) { throw "$definition installer build failed." }
}
$installers = @(Get-ChildItem -LiteralPath dist -File -Filter '*-Setup-*.exe')
if ($installers.Count -ne 5) { throw 'Expected exactly five current installers in dist.' }
if ($mode -eq 'signed') { & $signScript -Files $installers.FullName -VerifyOnly -FirstParty }
