Set-Location $PSScriptRoot
python pack6.py
if ($LASTEXITCODE) {throw "Package failed"}
& .\native\build.ps1
Compress-Archive -Path licenses/debug23win -DestinationPath attribution.zip -Force
$d="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
& "$d\csc.exe" /nologo /target:winexe /win32icon:assets\manager.ico /platform:x64 /out:AutoCAD-MCP-Manager-V6.exe /resource:attribution.zip /resource:payload6.zip,payload.zip /resource:quantities.py /resource:lira_tools.zip /resource:lira_bridge.py /resource:review24.py /resource:nano24.py /resource:roof.py /resource:engineering_ru.py /resource:office_ru.py /resource:drawing_ru.py /resource:standards_ru.json /resource:skills_host.py /resource:integrations.py /resource:cad_skills.zip /resource:scene6.py /resource:Revit6.cs /resource:manager.py /resource:native_bridge.py /resource:native\CadMcp6.dll,CadMcp6.dll /resource:native\PackageContents.xml,PackageContents.xml /resource:spds_bridge.py /resource:spds-autocad.zip /resource:ui.xaml /resource:hashes.txt /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll "/r:$d\WPF\PresentationCore.dll" "/r:$d\WPF\WindowsBase.dll" "/r:$d\WPF\PresentationFramework.dll" /r:System.Xaml.dll /codepage:65001 /resource:release-public.xml App.cs Updates.cs UpdateMenu.cs
if ($LASTEXITCODE -ne 0) {throw 'Build failed'}
