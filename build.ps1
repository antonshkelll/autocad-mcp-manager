Set-Location $PSScriptRoot
& .\native\build.ps1
$d="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
& "$d\csc.exe" /nologo /target:winexe /platform:x64 /out:AutoCAD-MCP-Manager.exe /resource:payload.zip /resource:manager.py /resource:native_bridge.py /resource:native\CadMcp4.dll,CadMcp4.dll /resource:native\PackageContents.xml,PackageContents.xml /resource:spds_bridge.py /resource:spds-autocad.zip /resource:ui.xaml /resource:hashes.txt /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll "/r:$d\WPF\PresentationCore.dll" "/r:$d\WPF\WindowsBase.dll" "/r:$d\WPF\PresentationFramework.dll" /r:System.Xaml.dll /codepage:65001 App.cs
if ($LASTEXITCODE -ne 0) {throw 'Build failed'}
