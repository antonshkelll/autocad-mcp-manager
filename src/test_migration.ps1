# Run against built EXEs only. Test in a unique temporary folder.
param([Parameter(Mandatory=$true)][string]$Previous)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName PresentationFramework
$testRoot=Join-Path ([IO.Path]::GetTempPath()) ("CAD-Upgrade-"+[guid]::NewGuid())
$target=Join-Path $testRoot 'runtime'
[IO.Directory]::CreateDirectory($target) | Out-Null
$flags=[Reflection.BindingFlags]'Static,NonPublic'
function Get-ManagerType([string]$exe) {
 return [Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Resolve-Path $exe).Path)).GetType('Manager',$true)
}
$old=Get-ManagerType $Previous
$new=Get-ManagerType (Join-Path $PSScriptRoot 'AutoCAD-MCP-Manager-V6.exe')
foreach($mgr in @($old,$new)){
 $mgr.GetField('mock',$flags).SetValue($null,$true)
 $mgr.GetField('home',$flags).SetValue($null,$testRoot)
}
$old.GetMethod('InstallSkill',$flags).Invoke($null,@([string]$target))
$prevArgs=if($old.GetMethod('Bundle',$flags).GetParameters().Length -eq 1){,$false}else{@($false,$false)}
$old.GetMethod('Bundle',$flags).Invoke($null,[object[]]$prevArgs)
$last=Join-Path $target 'native_bridge.py'
$first=Join-Path $target 'quantities.py'
$firstHash=(Get-FileHash $first).Hash
$saved=[IO.File]::ReadAllBytes($last)
[IO.File]::AppendAllText($last,'# test edit')
$refused=$false
try{$new.GetMethod('InstallSkill',$flags).Invoke($null,@([string]$target))}catch{$refused=$_.Exception.GetBaseException().Message.Contains('native_bridge.py')}
if(!$refused -or (Get-FileHash $first).Hash -ne $firstHash){throw 'Preflight failed'}
[IO.File]::WriteAllBytes($last,$saved)
foreach($iteration in 1,2){
 $new.GetMethod('Bundle',$flags).Invoke($null,@($false,$true))
 $new.GetMethod('InstallSkill',$flags).Invoke($null,@([string]$target))
 $new.GetMethod('Bundle',$flags).Invoke($null,@($false,$false))
 foreach($file in $new.Assembly.GetManifestResourceNames()){
  $path=Join-Path $target $file
  if($file -eq 'CadMcp6.dll'){$path=Join-Path $testRoot "CadMcp6.bundle\Contents\$file"}
  if($file -eq 'PackageContents.xml'){$path=Join-Path $testRoot "CadMcp6.bundle\$file"}
  if($file -in 'release-public.xml','manager.py','payload.zip','ui.xaml','hashes.txt'){continue}
  $stream=$new.Assembly.GetManifestResourceStream($file)
  try{if((Get-FileHash -InputStream $stream).Hash -ne (Get-FileHash $path).Hash){throw "Mismatch $file"}}finally{$stream.Dispose()}
 }
}
"UPGRADE PASS / preflight, module hashes, DLL, repeat install. $testRoot"
