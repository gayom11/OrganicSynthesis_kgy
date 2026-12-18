# 쪽마다 내용이 어디서 끝나는지 본다.
#
# 문단의 '시작' 위치로 재면 여러 줄 문단의 꼬리가 빠져 빈 공간을
# 실제보다 크게 본다. 문단 끝으로 접은 범위의 세로 위치를 쓴다.
param([Parameter(Mandatory=$true)][string]$In)

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($In, $false, $true)
    $doc.Repaginate()
    Write-Output ("TOTAL`t{0}" -f $doc.ComputeStatistics(2))

    $sec = $doc.Sections.Item(1).PageSetup
    $top = $sec.TopMargin
    $bottom = $sec.PageHeight - $sec.BottomMargin
    Write-Output ("AREA`t{0:N0}`t{1:N0}" -f $top, $bottom)

    $last = @{}
    foreach ($p in $doc.Paragraphs) {
        $r = $p.Range.Duplicate
        $r.Collapse(0)                # wdCollapseEnd
        $pg = $r.Information(3)
        $y = $r.Information(6)
        if (-not $last.ContainsKey($pg) -or $y -gt $last[$pg]) { $last[$pg] = $y }
    }
    foreach ($pg in ($last.Keys | Sort-Object)) {
        Write-Output ("PAGE`t{0}`t{1:N0}" -f $pg, $last[$pg])
    }
    $doc.Close($false)
} finally {
    try { $word.Quit() } catch {}
    if ($doc) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc) }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
    Remove-Variable doc, word -ErrorAction SilentlyContinue
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
