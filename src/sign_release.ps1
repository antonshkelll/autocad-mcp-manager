param([string]$Executable=(Join-Path $PSScriptRoot 'AutoCAD-MCP-Manager-V6.exe'),[string]$Output=(Join-Path $PSScriptRoot 'update-v6.txt'))
$ErrorActionPreference='Stop'
$key=Join-Path $env:LOCALAPPDATA 'CAD6 Release Signing\release.dpapi'
$exe=Get-Item -LiteralPath $Executable
$v=[version]$exe.VersionInfo.FileVersion
if($v.Major -ne 6 -or $v.Minor -ne 0 -or $v.Build -lt 1 -or $v.Build -gt 9999 -or $v.Revision -ne 0){throw 'Expected 6.0.N.0'}
$rsa=[Security.Cryptography.RSACryptoServiceProvider]::new()
$rsa.PersistKeyInCsp=$false
try {
 $rsa.ImportCspBlob([Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($key),$null,'CurrentUser'))
 if($rsa.ToXmlString($false) -cne (Get-Content (Join-Path $PSScriptRoot 'release-public.xml') -Raw).Trim()){throw 'Signing key mismatch'}
 $text="CAD6|$($v.ToString(3))|$((Get-FileHash -LiteralPath $exe.FullName).Hash)|$($exe.Length)"
 $data=[Text.Encoding]::ASCII.GetBytes($text)
 $sig=$rsa.SignData($data,'SHA256')
 if(!$rsa.VerifyData($data,'SHA256',$sig)){throw 'Invalid signature'}
 [IO.File]::WriteAllText($Output,"$text|$([Convert]::ToBase64String($sig))",[Text.Encoding]::ASCII)
 $text
} finally {$rsa.Dispose()}
