# 천마다 몇 쪽에서 시작하는지 Word 로 직접 읽는다.
# 글자 수로 나눠 어림하지 않는다. 어림값은 그림과 표의 높이를
# 반영하지 못해 긴 절을 잘못 짚는다.
#
# 절 제목은 스타일 이름이 아니라 OutlineLevel 로 고른다.
# 스타일 이름은 Word 언어에 따라 달라진다.
param([Parameter(Mandatory=$true)][string]$In)

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($In, $false, $true)
    $doc.Repaginate()
    $total = $doc.ComputeStatistics(2)
    foreach ($p in $doc.Paragraphs) {
        $lvl = $p.OutlineLevel
        if ($lvl -gt 2) { continue }
        $t = $p.Range.Text.Trim()
        if ($t -notmatch "^[0-9]+\.") { continue }
        $page = $p.Range.Information(3)   # wdActiveEndPageNumber
        Write-Output ("SEC`t{0}`t{1}`t{2}" -f $lvl, $page, $t)
    }
    Write-Output ("TOTAL`t{0}" -f $total)
    $doc.Close($false)
} finally {
    # Quit() 만으로는 WINWORD 프로세스가 남는다. 남은 프로세스가 docx 를
    # 붙잡고 있어 파일을 지우지 못했다. COM 참조를 끊고 수거까지 시킨다.
    try { $word.Quit() } catch {}
    if ($doc) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc) }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
    Remove-Variable doc, word -ErrorAction SilentlyContinue
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
