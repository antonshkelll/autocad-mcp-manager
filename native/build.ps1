$d="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
$cad="$env:ProgramFiles\Autodesk\AutoCAD 2021"
& "$d\csc.exe" /nologo /target:library /platform:x64 /out:native\CadMcp6.dll /codepage:65001 /r:System.Drawing.dll "/r:$cad\acmgd.dll" /r:System.Web.Extensions.dll "/r:$cad\acdbmgd.dll" "/r:$cad\accoremgd.dll" "/r:$cad\acdbmgdbrep.dll" native\Native.cs native\Batch.cs native\Extra.cs
if ($LASTEXITCODE) {throw 'Native build failed'}
