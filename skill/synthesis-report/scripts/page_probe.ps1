# 쪽이 비는 자리에 무엇이 있는지 본다.
param([Parameter(Mandatory=$true)][string]$In,
      [Parameter(Mandatory=$true)][int[]]$Pages)

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($In, $false, $true)
    $doc.Repaginate()
    $n = 0
    foreach ($p in $doc.Paragraphs) {
        $n++
        $pg = $p.Range.Information(3)
        if ($Pages -notcontains $pg -and $Pages -notcontains ($pg - 1)) { continue }
        $t = $p.Range.Text.Trim()
        if ($t.Length -eq 0) { $t = "(빈 문단)" }
        if ($t.Length -gt 60) { $t = $t.Substring(0, 60) }
        $st = ""
        try { $st = $p.OutlineLevel } catch {}
        Write-Output ("{0}`t{1}`t{2:N0}`t{3}" -f $pg, $st, $p.Range.Information(6), $t)
    }
    $doc.Close($false)
} finally {
    try { $word.Quit() } catch {}
    if ($doc) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc) }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
    Remove-Variable doc, word -ErrorAction SilentlyContinue
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
