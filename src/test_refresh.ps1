# Run against a temporary copy made by test_updates.ps1, never a user installation.
param([Parameter(Mandatory=$true)][string]$TestDir)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dir=(Resolve-Path $TestDir).Path
if((Split-Path $dir -Parent) -ne $env:TEMP -or (Split-Path $dir -Leaf) -notmatch '^cad6-updates-[0-9a-f-]{36}$'){throw 'Use isolated test directory'}
$base=Join-Path $dir 'AutoCAD MCP Manager 6'
$state="$base\versions\active.txt"
$stamp="$base\versions\checked"
$rt="$base\runtime"
$before=[IO.File]::ReadAllText($state)
$out="$base\versions\6.0.3\AutoCAD-MCP-Manager-V6.exe"
$code=(Get-Content App.cs -Raw).Replace('Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)','@"'+$dir+'"')
[IO.File]::WriteAllText("$dir\SlowApp.cs",$code)
$mock=(Get-Content Updates.cs -Raw).Replace('Download(feed+"latest/download/update-v6.txt",mem,4096);','File.AppendAllText(home+@"\hits","x");if(File.Exists(home+@"\slow"))Thread.Sleep(35000);throw new WebException("simulated offline");')
[IO.File]::WriteAllText("$dir\SlowUpdates.cs",$mock)
$d="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
$command=(Get-Content build.ps1|Where-Object {$_ -match 'csc.exe'}).Replace('/out:AutoCAD-MCP-Manager-V6.exe','"/out:$out"').Replace(' App.cs Updates.cs ',' "$dir\SlowApp.cs" "$dir\SlowUpdates.cs" ')
$initial='6.0.3|6.0.3|6.0.3|6.0.3|on'
function Get-RefreshHits { [IO.File]::ReadAllText("$base\hits").Length }
function Invoke-RefreshTest {
 $p=Start-Process $out -ArgumentList '--refresh' -WindowStyle Hidden -PassThru
 if(!$p.WaitForExit(6000)){throw 'timeout'}
}
try{
 & ([scriptblock]::Create($command))
 if($LASTEXITCODE){throw 'compile'}
 [IO.File]::WriteAllText($state,$initial)
 [IO.File]::WriteAllText("$base\hits","")
 [IO.File]::WriteAllText("$base\slow","")
 [IO.File]::WriteAllText($stamp,"retry")
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-16))
 $code=(Get-Content manager.py -Raw).Replace("MCP_CLIENT='check'","MCP_CLIENT='desktop'").Replace('for ro in (True,False):','for ro in (True,):')
 [IO.File]::WriteAllText("$rt\slowcheck.py",$code)
 # Keep the simulated network operation independent of the short-lived MCP client.
 $download=Start-Process $out -ArgumentList '--refresh' -WindowStyle Hidden -PassThru
 $ready=[Diagnostics.Stopwatch]::StartNew()
 while((Get-RefreshHits) -eq 0){
  if($download.HasExited -or $ready.Elapsed.TotalSeconds -gt 10){throw 'refresh did not start'}
  Start-Sleep -Milliseconds 100
 }
 $timer=[Diagnostics.Stopwatch]::StartNew()
 & "$rt\python.exe" -X utf8 "$rt\slowcheck.py" smoke mock.json
 if($LASTEXITCODE){throw "MCP failed: $LASTEXITCODE"}
 if((Get-RefreshHits) -ne 1){throw "Expected one refresh, got $(Get-RefreshHits)"}
 if($timer.Elapsed.TotalSeconds -ge 35){throw "MCP exceeded 35s: $($timer.Elapsed.TotalSeconds)s"}
 "PASS MCP while downloading $($timer.Elapsed.TotalSeconds)s"
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 1){throw 'concurrent download'}
 if(!$download.WaitForExit(45000)){throw 'offline test timed out'}
 if([IO.File]::ReadAllText($stamp) -ne 'retry'){throw 'missing retry stamp'}
 [IO.File]::Delete("$base\slow")
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-14))
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 1){throw 'early'}
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-16))
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 2 -or [IO.File]::ReadAllText($state) -ne $initial){throw 'retry'}
 [IO.File]::WriteAllText($state,$initial.Replace('|on','|off'))
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-16))
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 2){throw 'disabled'}
 'PASS concurrent, 14m, 16m, offline, disabled'
 [IO.File]::WriteAllText($state,$initial)
 [IO.File]::WriteAllText($stamp,'check')
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-359))
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 2){throw 'early six-hour refresh'}
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-361))
 & "$rt\python.exe" -X utf8 "$rt\slowcheck.py" smoke mock.json
 if($LASTEXITCODE -or (Get-RefreshHits) -ne 3){throw 'desktop six-hour refresh'}
 'PASS desktop 5h59 and 6h01'
 [IO.File]::WriteAllText($state,'6.0.4|6.0.3|6.0.3|6.0.4|off')
 & "$rt\python.exe" -X utf8 "$rt\slowcheck.py" smoke mock.json
 if($LASTEXITCODE -or [IO.File]::ReadAllText($state) -ne '6.0.4|6.0.3|6.0.3|6.0.4|off'){throw 'desktop pipe'}
 [IO.File]::WriteAllText($state,'6.0.5|6.0.3|6.0.3|6.0.5|off')
 & "$rt\python.exe" -X utf8 "$rt\slowcheck.py" smoke mock.json
 if($LASTEXITCODE -or [IO.File]::ReadAllText($state) -ne '6.0.3|6.0.5|6.0.3|6.0.5|off'){throw 'missing runtime fallback'}
 'PASS desktop pipe and missing runtime fallback'
}finally{
 [IO.File]::WriteAllText($state,$before)
 Copy-Item AutoCAD-MCP-Manager-V6.exe $out -Force
}
