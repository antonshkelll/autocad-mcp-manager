$cad="$env:ProgramFiles\Autodesk\AutoCAD 2021"
$d="$env:windir\Microsoft.NET\Framework64\v4.0.30319"
& "$d\csc.exe" /nologo /target:library /platform:x64 /out:native\Tests.dll /r:Microsoft.CSharp.dll /r:System.Drawing.dll "/r:$cad\acmgd.dll" /r:System.Web.Extensions.dll "/r:$cad\acdbmgd.dll" "/r:$cad\accoremgd.dll" "/r:$cad\acdbmgdbrep.dll" native\Native.cs native\Batch.cs native\Extra.cs native\Tests.cs
if($LASTEXITCODE){throw 'compile'}
$path=(Resolve-Path native\Tests.dll).Path.Replace('\','/')
"_.NETLOAD`r`n$path`r`nMCP5VERIFY`r`n_.QUIT`r`n_N`r`n"|Set-Content native\check.scr -Encoding ascii
$proc=Start-Process "$cad\accoreconsole.exe" -WindowStyle Hidden -ArgumentList "/s `"$pwd\native\check.scr`" /l en-US" -RedirectStandardOutput "$pwd\native\out.txt" -RedirectStandardError "$pwd\native\err.txt" -PassThru
$proc.Id

