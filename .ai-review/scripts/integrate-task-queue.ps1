# Appends the task-queue section to AGENTS.md only when no MAWS task is still open.
# Without -Apply this script only reports. It never edits config, tasks, or business source.
param(
    [string]$Root = "",
    [switch]$Apply,
    [switch]$SelfTest
)

$ErrorActionPreference = "Stop"
$script:InstallRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $Root) { $Root = $script:InstallRoot }
$Marker = "<!-- maws-task-queue -->"
$Terminal = @("COMPLETED", "CANCELLED", "FAILED", "BLOCKED", "SKIPPED")

function Read-Utf8([string]$Path) {
    return [System.IO.File]::ReadAllText((Resolve-Path $Path), (New-Object System.Text.UTF8Encoding $false))
}

function Write-Utf8([string]$Path, [string]$Text) {
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding $false))
}

function Get-OpenTasks([string]$Project) {
    $open = New-Object System.Collections.Generic.List[string]
    $taskRoot = Join-Path $Project ".ai-review\tasks"
    if (-not (Test-Path $taskRoot)) { return $open }
    Get-ChildItem -Path $taskRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.Name -notmatch '^TASK-\d+$') { return }
        $statePath = Join-Path $_.FullName "task-state.yaml"
        if (-not (Test-Path $statePath)) {
            if (Test-Path (Join-Path $_.FullName "final-report.md")) { return }
            $open.Add("$($_.Name) MISSING_STATE")
            return
        }
        $flags = New-Object System.Collections.Generic.List[string]
        foreach ($line in [System.IO.File]::ReadAllLines($statePath, (New-Object System.Text.UTF8Encoding $false))) {
            if ($line -match '^(status|state):\s*(.+)$') {
                $value = $Matches[2].Trim().Trim('"').Trim("'")
                if ($value) { $flags.Add($value) }
            }
        }
        if ($flags.Count -eq 0) {
            $open.Add("$($_.Name) UNSPECIFIED")
            return
        }
        foreach ($value in $flags) {
            if ($script:Terminal -notcontains $value) {
                $open.Add("$($_.Name) $value")
                break
            }
        }
    }
    return $open
}

function Test-Section([string]$Text) {
    if ($Text -notmatch [regex]::Escape($script:Marker)) {
        throw "section file is missing the task-queue marker"
    }
    foreach ($line in ($Text -split "`n")) {
        if ($line -match '^\s*rule_version\s*:') {
            throw "section file must not set rule_version"
        }
    }
}

function Invoke-Integrate([string]$Project, [bool]$DoApply) {
    $sectionPath = Join-Path $script:InstallRoot ".ai-review\task-queue\agents-section.md"
    if (-not (Test-Path $sectionPath)) { throw "missing section file: $sectionPath" }
    $section = Read-Utf8 $sectionPath
    Test-Section $section
    $agentsPath = Join-Path $Project "AGENTS.md"
    if (-not (Test-Path $agentsPath)) {
        Write-Output "REFUSE missing AGENTS.md"
        $script:integrateCode = 2
        return
    }
    $original = Read-Utf8 $agentsPath
    if ($original -notmatch 'rule_version:\s*1\.0\.0' -or $original -notmatch 'rule_token:\s*MAWS-1\.0\.0-TAPTOT') {
        Write-Output "REFUSE AGENTS.md is not rule_version 1.0.0"
        $script:integrateCode = 2
        return
    }
    $open = @(Get-OpenTasks $Project)
    if ($open.Count -gt 0) {
        foreach ($row in $open) { Write-Output "REFUSE active task $row" }
        Write-Output "NO_WRITE"
        $script:integrateCode = 2
        return
    }
    if ($original.Contains($script:Marker)) {
        Write-Output "ALREADY"
        $script:integrateCode = 0
        return
    }
    if (-not $DoApply) {
        Write-Output "WOULD_APPEND AGENTS.md"
        Write-Output "NO_WRITE"
        $script:integrateCode = 0
        return
    }
    $suffix = $section.TrimEnd() + "`n"
    if (-not $original.EndsWith("`n")) { $original = $original + "`n" }
    $updated = $original + "`n" + $suffix
    if (($updated -split 'rule_version:\s*1\.0\.0').Count -lt 2) {
        throw "refusing to write because rule_version 1.0.0 would disappear"
    }
    if (-not $updated.Contains("rule_token: MAWS-1.0.0-TAPTOT") -and $updated -notmatch 'rule_token:\s*MAWS-1\.0\.0-TAPTOT') {
        throw "refusing to write because rule_token would disappear"
    }
    Write-Utf8 $agentsPath $updated
    $written = Read-Utf8 $agentsPath
    if (-not $written.Contains($script:Marker) -or $written -notmatch 'rule_version:\s*1\.0\.0') {
        Write-Utf8 $agentsPath $original
        throw "append verification failed and the original AGENTS.md was restored"
    }
    Write-Output "APPENDED"
    $script:integrateCode = 0
}

function Invoke-IntegrateSelfTest {
    $script:failures = 0
    function Check([bool]$Ok, [string]$Name) {
        if ($Ok) { Write-Output "PASS $Name" } else { Write-Output "FAIL $Name"; $script:failures++ }
    }
    $temp = Join-Path $env:TEMP ("tq-integrate-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path (Join-Path $temp ".ai-review\tasks\TASK-006") | Out-Null
    if (-not $temp.StartsWith($env:TEMP)) { throw "self-test root escaped TEMP" }
    $agents = Join-Path $temp "AGENTS.md"
    $body = "# Rule`n`nrule_version: 1.0.0`nrule_token: MAWS-1.0.0-TAPTOT`n`n## Body`n`nOriginal sentence.`n"
    Write-Utf8 $agents $body
    $state = Join-Path $temp ".ai-review\tasks\TASK-006\task-state.yaml"
    Write-Utf8 $state "status: IN_REVIEW`n"
    New-Item -ItemType Directory -Force -Path (Join-Path $temp ".ai-review\tasks\TASK-009") | Out-Null
    Write-Utf8 (Join-Path $temp ".ai-review\tasks\TASK-009\final-report.md") "# done`n"
    New-Item -ItemType Directory -Force -Path (Join-Path $temp ".ai-review\tasks\TASK-010") | Out-Null
    $before = Read-Utf8 $agents
    Invoke-Integrate $temp $true
    $after = Read-Utf8 $agents
    Check ($script:integrateCode -eq 2) "active task refuses apply"
    $openNow = @(Get-OpenTasks $temp)
    Check ($openNow -contains "TASK-010 MISSING_STATE") "folder without state or report stays open"
    $historicalClosed = -not ($openNow -contains "TASK-009 MISSING_STATE")
    Check $historicalClosed "final report without state is not an open task"
    Check ($after -eq $before) "active task does not change AGENTS.md"
    Remove-Item -Recurse -Force (Join-Path $temp ".ai-review\tasks\TASK-010")
    Write-Utf8 $state "status: COMPLETED`n"
    Invoke-Integrate $temp $false
    $after = Read-Utf8 $agents
    Check ($script:integrateCode -eq 0) "dry run exits 0 when tasks are terminal"
    Check ($after -eq $before) "dry run does not write"
    Invoke-Integrate $temp $true
    $after = Read-Utf8 $agents
    Check ($script:integrateCode -eq 0) "apply exits 0 when tasks are terminal"
    Check ($after.Contains($script:Marker)) "apply adds the marker"
    Check ($after.Contains("Original sentence.")) "apply keeps the existing rule text"
    Check (($after -split 'rule_version:\s*1\.0\.0').Count -eq 2) "apply keeps a single rule_version"
    Invoke-Integrate $temp $true
    $twice = Read-Utf8 $agents
    Check ($script:integrateCode -eq 0 -and $twice -eq $after) "second apply does not duplicate the section"
    Remove-Item -Recurse -Force $temp
    if ($script:failures -gt 0) {
        $script:integrateSelfCode = 1
        return
    }
    Write-Output "INTEGRATE_SELFTEST_OK"
    $script:integrateSelfCode = 0
}

if ($SelfTest) {
    Invoke-IntegrateSelfTest
    exit $script:integrateSelfCode
}

Invoke-Integrate $Root ([bool]$Apply)
exit $script:integrateCode
