param([Parameter(Mandatory=$true)][string]$Runtime)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dir=Join-Path $env:TEMP ('cad6-updates-'+[guid]::NewGuid())
$base=Join-Path $dir 'AutoCAD MCP Manager 6'
$bin='AutoCAD-MCP-Manager-V6.exe'
$old=Join-Path $base 'versions\6.0.3'
$next=Join-Path $base 'versions\6.0.4'
$state=Join-Path $base 'versions\active.txt'
foreach($folder in $old,$next){[void][IO.Directory]::CreateDirectory($folder)}
Copy-Item $bin $old
$dst=Join-Path $base 'runtime'
[void][IO.Directory]::CreateDirectory($dst)
$Runtime=(Resolve-Path $Runtime).Path
foreach($file in [IO.Directory]::EnumerateFiles($Runtime,'*','AllDirectories')){
 $to=Join-Path $dst $file.Substring($Runtime.Length+1)
 [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))
 [IO.File]::Copy($file,$to)
}
"Folder $dir"
$sign=[Security.Cryptography.RSACryptoServiceProvider]::new(2048)
$sign.PersistKeyInCsp=$false
$pub=Join-Path $dir 'test.xml'
[IO.File]::WriteAllText($pub,$sign.ToXmlString($false))
$code=(Get-Content App.cs -Raw).Replace('6.0.3.0','6.0.4.0')
$code=$code.Replace('Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)','@"'+$dir+'"')
[IO.File]::WriteAllText((Join-Path $dir 'TestApp.cs'),$code)
$out=Join-Path $next $bin
$d="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
$command=(Get-Content build.ps1|Where-Object {$_ -match 'csc.exe'}) -replace '/out:AutoCAD-MCP-Manager-V6.exe','"/out:$out"'
$command=$command.Replace(' /resource:release-public.xml App.cs ',' "/resource:$pub,release-public.xml" "$dir\TestApp.cs" ')
& ([scriptblock]::Create($command))
if($LASTEXITCODE){throw 'test compile'}
Add-Type -AssemblyName PresentationFramework
$t=[Reflection.Assembly]::Load([IO.File]::ReadAllBytes($out)).GetType('Manager',$true)
$flags=[Reflection.BindingFlags]'Static,NonPublic'
function Invoke-UpdateMethod([string]$Method,[object[]]$Values){
 for($i=0;$i -lt $Values.Length;$i++){ $Values[$i]=$Values[$i].PSObject.BaseObject }
 $t.GetMethod($Method,$flags).Invoke($null,$Values)
}
function Assert-Refused([scriptblock]$Run){
 $refused=$false
 try{& $Run}catch{$refused=$true}
 if(!$refused){throw 'Expected failure'}
}
function Check-Child([string]$Action){
 $p=Start-Process -FilePath $out -ArgumentList $Action -WindowStyle Hidden -PassThru
 if(!$p.WaitForExit(600000) -or $p.ExitCode){throw "Failed $Action"}
}
$stamp=Join-Path $base 'versions\checked'
foreach($case in @('check,359,False','check,361,True','retry,14,False','retry,16,True','check,-10,True')){
 $kind,$age,$expected=$case.Split(',')
 [IO.File]::WriteAllText($stamp,$kind)
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-[int]$age))
 if((Invoke-UpdateMethod Due @($stamp)) -ne [bool]::Parse($expected)){throw "Schedule $case"}
}
'PASS normal, retry and clock skew'
$initial='6.0.3|6.0.3|6.0.3|6.0.3|on'
[IO.File]::WriteAllText($state,$initial)
$header="CAD6|6.0.4|$((Get-FileHash $out).Hash)|$((Get-Item $out).Length)"
$sig=$sign.SignData([Text.Encoding]::ASCII.GetBytes($header),'SHA256')
$manifest="$header|$([Convert]::ToBase64String($sig))"
[IO.File]::WriteAllText((Join-Path $next 'manifest.txt'),$manifest)
$key=$sign.ToXmlString($false)
$sign.Dispose()
[string[]]$verified=Invoke-UpdateMethod Verify @($manifest,$key)
Invoke-UpdateMethod Match @($out,$verified)
Assert-Refused {Invoke-UpdateMethod Verify @($manifest.Replace('6.0.4','6.0.5'),$key)}
$bad=Join-Path $dir 'damaged.exe'
Copy-Item $out $bad
$f=[IO.File]::OpenWrite($bad)
$f.WriteByte(0)
$f.Dispose()
Assert-Refused {Invoke-UpdateMethod Match @($bad,$verified)}
if([IO.File]::ReadAllText($state) -ne $initial){throw 'damaged activated'}
'PASS tampered manifest and modified EXE'
Check-Child '--stage'
'PASS staging and MCP'
[string[]]$prev=$initial.Split('|')
$broken=Join-Path $next 'runtime\skills_host.py'
$bytes=[IO.File]::ReadAllBytes($broken)
[IO.File]::WriteAllText($broken,'raise RuntimeError("intentional smoke failure")')
Assert-Refused {Invoke-UpdateMethod Promote @($prev,'6.0.4',[Action]{Check-Child '--probe'})}
if([IO.File]::ReadAllText($state) -ne '6.0.3|6.0.3|6.0.3|6.0.4|off'){throw 'rollback failed'}
'PASS automatic rollback and hold'
[IO.File]::WriteAllBytes($broken,$bytes)
[IO.File]::WriteAllText($state,$initial)
Invoke-UpdateMethod Promote @($prev,'6.0.4',[Action]{Check-Child '--probe'})
[string[]]$cur=Invoke-UpdateMethod State @()
if($cur[0] -ne '6.0.4'){throw 'promotion failed'}
Invoke-UpdateMethod Rollback (,$cur)
if([IO.File]::ReadAllText($state) -ne '6.0.3|6.0.4|6.0.3|6.0.4|off'){throw 'manual rollback failed'}
'PASS promotion and manual rollback'
