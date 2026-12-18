# DOCX 를 PDF 로 바꾸고 Word 가 센 쪽수를 알려준다.
# Word 가 직접 센 쪽수라 어림값이 아니다.
#
# 사용: powershell -NoProfile -ExecutionPolicy Bypass -File docx_to_pdf.ps1 `
#           -In <절대경로.docx> -Out <절대경로.pdf>
#
# 경로는 반드시 절대 경로로 준다. Word 는 상대 경로를 쓰는 폴더가 다르다.
param(
    [Parameter(Mandatory=$true)][string]$In,
    [Parameter(Mandatory=$true)][string]$Out
)
$ErrorActionPreference = "Stop"

if (-not (Test-Path $In)) { throw "DOCX 가 없다: $In" }

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    # ReadOnly 로 연다. 원본을 건드리지 않는다.
    $doc = $word.Documents.Open($In, $false, $true)
    $doc.Repaginate()

    # wdStatisticPages = 2
    $pages = $doc.ComputeStatistics(2)
    # wdStatisticWords = 0
    $words = $doc.ComputeStatistics(0)

    # wdFormatPDF = 17
    $doc.SaveAs([ref]$Out, [ref]17)

    Write-Output "PAGES=$pages"
    Write-Output "WORDS=$words"
    Write-Output "PDF=$Out"
    $doc.Close($false)
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
