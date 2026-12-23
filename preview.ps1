Add-Type -AssemblyName PresentationFramework
$a=[Reflection.Assembly]::LoadFile((Resolve-Path AutoCAD-MCP-Manager.exe).Path)
$w=[Windows.Markup.XamlReader]::Load($a.GetManifestResourceStream('ui.xaml'))
$g=$w.Content
$w.Content=$null
$b=New-Object Windows.Controls.Border
$b.Background=$w.Background
$b.Child=$g
[Windows.Documents.TextElement]::SetForeground($b,$w.Foreground)
[Windows.Documents.TextElement]::SetFontFamily($b,$w.FontFamily)
$b.Measure([Windows.Size]::new(490,350))
$b.Arrange([Windows.Rect]::new(0,0,490,350))
$b.UpdateLayout()
$r=[Windows.Media.Imaging.RenderTargetBitmap]::new(735,525,144,144,[Windows.Media.PixelFormats]::Pbgra32)
$r.Render($b)
$e=New-Object Windows.Media.Imaging.PngBitmapEncoder
$e.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($r))
$f=[IO.File]::Create("$pwd\assets/preview.png"); $e.Save($f);$f.Close()
