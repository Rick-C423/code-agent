param(
    [string]$BaseUrl = "http://127.0.0.1:8000",
    [string]$LocalPath
)

$ErrorActionPreference = "Stop"
$OutputEncoding = [System.Text.UTF8Encoding]::new()
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$ProjectRoot = Split-Path -Parent $PSScriptRoot
if (-not $LocalPath) {
    $LocalPath = $ProjectRoot
}

function Invoke-JsonPost {
    param(
        [string]$Uri,
        [hashtable]$Payload
    )
    $json = $Payload | ConvertTo-Json -Depth 8 -Compress
    Invoke-RestMethod `
        -Method Post `
        -Uri $Uri `
        -ContentType "application/json; charset=utf-8" `
        -Body ([System.Text.Encoding]::UTF8.GetBytes($json))
}

Write-Host "Running demo against $BaseUrl"
Write-Host "Repository path: $LocalPath"

$health = Invoke-RestMethod -Uri "$BaseUrl/health"
Write-Host "Health: $($health.status)"

$analysis = Invoke-JsonPost -Uri "$BaseUrl/repo/analyze-workflow" -Payload @{ local_path = $LocalPath }
Write-Host "repo_id: $($analysis.repo_id)"
Write-Host "run_id:  $($analysis.run_id)"
Write-Host "status:  $($analysis.status)"
Write-Host "artifact dir: $($analysis.artifact_manifest.artifact_dir)"

$chat = Invoke-JsonPost -Uri "$BaseUrl/chat" -Payload @{
    repo_id = $analysis.repo_id
    question = "这个项目用了哪些技术栈？"
}
Write-Host "chat tools: $($chat.tools -join ', ')"
Write-Host "answer preview:"
Write-Host ($chat.answer.Substring(0, [Math]::Min(500, $chat.answer.Length)))

$codeMap = Invoke-RestMethod -Uri "$BaseUrl/repo/$($analysis.repo_id)/code-map"
Write-Host "code map: $($codeMap.summary.total_files) files, $($codeMap.summary.total_classes) classes, $($codeMap.summary.total_functions) functions/methods"
Write-Host "top file: $($codeMap.top_files[0].path)"

$report = Invoke-JsonPost -Uri "$BaseUrl/report/generate" -Payload @{ repo_id = $analysis.repo_id }
Write-Host "report path: $($report.report_path)"
Write-Host "report length: $($report.content.Length)"
