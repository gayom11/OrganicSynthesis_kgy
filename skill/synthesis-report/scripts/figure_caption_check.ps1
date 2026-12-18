# 그림과 그림 설명이 같은 쪽에 있는지 본다.
param([Parameter(Mandatory=$true)][string]$In)
$word = New-Object -ComObject Word.Application
$word.Visible = $false; $word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($In, $false, $true)
    $doc.Repaginate()
    foreach ($s in $doc.InlineShapes) {
        $figPage = $s.Range.Information(3)
        $p = $s.Range.Paragraphs.Item(1).Range.Next(4, 1)   # wdParagraph
        $capPage = $figPage
        $cap = ""
        if ($p) { $capPage = $p.Information(3); $cap = $p.Text.Trim() }
        if ($cap.Length -gt 30) { $cap = $cap.Substring(0, 30) }
        $ok = if ($figPage -eq $capPage) { "같은 쪽" } else { "**떨어짐**" }
        Write-Output ("그림 {0}쪽 / 설명 {1}쪽  {2}  {3}" -f $figPage, $capPage, $ok, $cap)
    }
    $doc.Close($false)
} finally {
    try { $word.Quit() } catch {}
    if ($doc) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc) }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
    Remove-Variable doc, word -ErrorAction SilentlyContinue
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
