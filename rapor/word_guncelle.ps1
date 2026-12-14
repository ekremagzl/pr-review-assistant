param([string]$Doc, [string]$Pdf, [string]$OutDir)
$word = New-Object -ComObject Word.Application
$word.Visible = $false; $word.DisplayAlerts = 0
try {
  $d = $word.Documents.Open($Doc, $false, $false)
  foreach ($t in $d.TablesOfContents) { $t.Update() }
  $d.Fields.Update() | Out-Null
  foreach ($t in $d.TablesOfContents) { $t.Update() }
  $d.Save(); $d.ExportAsFixedFormat($Pdf, 17)
  "sayfa: " + $d.ComputeStatistics(2) + ", kelime: " + $d.ComputeStatistics(0)
  $d.Close($false)
} finally { $word.Quit() }
Remove-Item -Recurse -Force $OutDir -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force $OutDir | Out-Null
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$m = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$asOp = ($m | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$asAct = ($m | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Wait-Op($op, [Type]$t) { $x = $asOp.MakeGenericMethod($t).Invoke($null, @($op)); $x.Wait(); $x.Result }
[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null
$f = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Pdf)) ([Windows.Storage.StorageFile])
$p = Wait-Op ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($f)) ([Windows.Data.Pdf.PdfDocument])
for ($i = 0; $i -lt $p.PageCount; $i++) {
  $pg = $p.GetPage($i); $o = New-Object Windows.Data.Pdf.PdfPageRenderOptions; $o.DestinationWidth = 700
  $s = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
  $asAct.Invoke($null, @($pg.RenderToStreamAsync($s, $o))).Wait()
  $n = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($s.GetInputStreamAt(0))
  $fs = [System.IO.File]::Create((Join-Path $OutDir ("s{0:D2}.png" -f ($i + 1)))); $n.CopyTo($fs); $fs.Close(); $pg.Dispose()
}
"görüntü: " + $p.PageCount
