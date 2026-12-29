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
$out="$base\versions\6.0.2\AutoCAD-MCP-Manager-V6.exe"
$code=(Get-Content App.cs -Raw).Replace('Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)','@"'+$dir+'"')
[IO.File]::WriteAllText("$dir\SlowApp.cs",$code)
$mock=(Get-Content Updates.cs -Raw).Replace('Download(feed+"latest/download/update-v6.txt",mem,4096);','File.AppendAllText(home+@"\hits","x");if(File.Exists(home+@"\slow"))Thread.Sleep(35000);throw new IOException("simulated offline");')
[IO.File]::WriteAllText("$dir\SlowUpdates.cs",$mock)
$d="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
$command=(Get-Content build.ps1|Where-Object {$_ -match 'csc.exe'}).Replace('/out:AutoCAD-MCP-Manager-V6.exe','"/out:$out"').Replace(' App.cs Updates.cs ',' "$dir\SlowApp.cs" "$dir\SlowUpdates.cs" ')
$initial='6.0.2|6.0.2|6.0.2|6.0.2|on'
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
 [IO.File]::WriteAllText($stamp,"check")
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-361))
 $code=(Get-Content manager.py -Raw).Replace("MCP_CLIENT='check'","MCP_CLIENT='desktop'").Replace('for ro in (True,False):','for ro in (True,):')
 [IO.File]::WriteAllText("$rt\slowcheck.py",$code)
 $timer=[Diagnostics.Stopwatch]::StartNew()
 & "$rt\python.exe" -X utf8 "$rt\slowcheck.py" smoke mock.json
 if($LASTEXITCODE -or (Get-RefreshHits) -ne 1 -or $timer.Elapsed.TotalSeconds -ge 35){throw 'blocked'}
 "PASS MCP while downloading $($timer.Elapsed.TotalSeconds)s"
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 1){throw 'concurrent download'}
 Start-Sleep -Seconds ([Math]::Max(1,39-[int]$timer.Elapsed.TotalSeconds))
 [IO.File]::Delete("$base\slow")
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-359))
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 1){throw 'early'}
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-361))
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 2 -or [IO.File]::ReadAllText($state) -ne $initial){throw 'retry'}
 [IO.File]::WriteAllText($state,$initial.Replace('|on','|off'))
 [IO.File]::SetLastWriteTimeUtc($stamp,[DateTime]::UtcNow.AddMinutes(-361))
 Invoke-RefreshTest
 if((Get-RefreshHits) -ne 2){throw 'disabled'}
 'PASS concurrent, 5h59, 6h01, offline, disabled'
 [IO.File]::WriteAllText($state,'6.0.3|6.0.2|6.0.2|6.0.3|off')
 & "$rt\python.exe" -X utf8 "$rt\slowcheck.py" smoke mock.json
 if($LASTEXITCODE -or [IO.File]::ReadAllText($state) -ne '6.0.3|6.0.2|6.0.2|6.0.3|off'){throw 'desktop pipe'}
 [IO.File]::WriteAllText($state,'6.0.4|6.0.2|6.0.2|6.0.4|off')
 & "$rt\python.exe" -X utf8 "$rt\slowcheck.py" smoke mock.json
 if($LASTEXITCODE -or [IO.File]::ReadAllText($state) -ne '6.0.2|6.0.4|6.0.2|6.0.4|off'){throw 'missing runtime fallback'}
 'PASS desktop pipe and missing runtime fallback'
}finally{
 [IO.File]::WriteAllText($state,$before)
 Copy-Item AutoCAD-MCP-Manager-V6.exe $out -Force
}
