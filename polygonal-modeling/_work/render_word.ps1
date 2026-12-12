$ErrorActionPreference = 'Stop'
$wordApp = New-Object -ComObject Word.Application
$wordApp.Visible = $false
$wordApp.DisplayAlerts = 0
$wordDoc = $null
try {
    $wordDoc = $wordApp.Documents.Open('D:\polyg\Референсы_лофт\Доска_референсов_Квартира_лофт.docx', $false, $true)
    $wordDoc.ExportAsFixedFormat('D:\polyg\_work\word_check.pdf', 17)
    Write-Output ('Word pages: ' + $wordDoc.ComputeStatistics(2))
}
finally {
    if ($null -ne $wordDoc) { $wordDoc.Close(0) }
    $wordApp.Quit()
}
