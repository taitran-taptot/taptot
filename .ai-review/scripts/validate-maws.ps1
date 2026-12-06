# Checks MAWS files and one task. Exit 0 when the gates that apply are met.
param(
    [string]$TaskDir = "",
    [switch]$SelfTest
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$failed = $false

function Say([string]$Status, [string]$Message) {
    Write-Output "$Status $Message"
    if ($Status -eq "FAIL") { $script:failed = $true }
}

function Read-Text([string]$Path) {
    if (-not (Test-Path $Path)) { return "" }
    return [System.IO.File]::ReadAllText((Resolve-Path $Path), [System.Text.UTF8Encoding]::new($false))
}

$agents = Join-Path $Root "AGENTS.md"
$agentsText = Read-Text $agents
if ($agentsText -match "rule_version:\s*1\.0\.0" -and $agentsText -match "rule_token:\s*MAWS-1\.0\.0-TAPTOT") {
    Say "PASS" "AGENTS.md has rule_version 1.0.0 and rule_token"
} else {
    Say "FAIL" "AGENTS.md missing rule_version or rule_token"
}

$claude = Read-Text (Join-Path $Root "CLAUDE.md")
if ($claude -match "@AGENTS\.md") { Say "PASS" "CLAUDE.md imports AGENTS.md" } else { Say "FAIL" "CLAUDE.md does not import AGENTS.md" }

$cursorRule = Read-Text (Join-Path $Root ".cursor\rules\multi-agent.mdc")
if ($cursorRule -match "FAST PATH|CLASS S") { Say "PASS" "Cursor rule contains FAST PATH" } else { Say "FAIL" "Cursor rule missing FAST PATH" }

$config = Read-Text (Join-Path $Root ".ai-review\config.yaml")
if ($config -match 'rule_version:\s*"1\.0\.0"' -and $config -match "max_review_rounds:\s*3" -and $config -match "timeout_sec:\s*1200") {
    Say "PASS" "config.yaml matches MAWS 1.0.0"
} else {
    Say "FAIL" "config.yaml drifted from AGENTS.md"
}

foreach ($role in @("cursor-developer.md", "codex-qa.md", "claude-architect.md", "antigravity-fitness.md")) {
    $body = Read-Text (Join-Path $Root ".ai-review\roles\$role")
    if ($body -match "AGENTS\.md") { Say "PASS" "$role points at AGENTS.md" } else { Say "FAIL" "$role does not point at AGENTS.md" }
}

function Test-Task([string]$Dir, [switch]$ExpectFail) {
    $localFail = $false
    $statePath = Join-Path $Dir "task-state.yaml"
    $state = Read-Text $statePath
    if (-not $state) {
        Say "FAIL" "missing task-state.yaml in $Dir"
        return
    }
    $maxRounds = 3
    if ($state -match "max_review_rounds:\s*(\d+)") { $maxRounds = [int]$Matches[1] }
    $rounds = @()
    Get-ChildItem -Path $Dir -Filter "*-review-round-*.md" -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.Name -match "round-(\d+)") { $rounds += [int]$Matches[1] }
    }
    $highest = 0
    foreach ($n in $rounds) { if ($n -gt $highest) { $highest = $n } }
    if ($highest -gt $maxRounds) {
        Say "FAIL" "review round $highest exceeds $maxRounds"
        $localFail = $true
    } else {
        Say "PASS" "review rounds within $maxRounds"
    }
    if ($state -match "state:\s*COMPLETED") {
        foreach ($need in @("acceptance-criteria.md", "final-report.md")) {
            if (-not (Test-Path (Join-Path $Dir $need))) {
                Say "FAIL" "COMPLETED missing $need"
                $localFail = $true
            }
        }
        $final = Read-Text (Join-Path $Dir "final-report.md")
        foreach ($heading in @("Executive Summary", "Release Readiness", "Acceptance Criteria")) {
            if ($final -notmatch [regex]::Escape($heading)) {
                Say "FAIL" "final report missing $heading"
                $localFail = $true
            }
        }
    }
    if ($ExpectFail -and -not $localFail) { Say "FAIL" "self-test expected a gate failure" }
    if ($ExpectFail -and $localFail) { Say "PASS" "self-test gate rejected the bad task" }
}

if ($SelfTest) {
    $tmp = Join-Path $env:TEMP ("maws-selftest-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    $bad = @"
id: SELF
state: COMPLETED
max_review_rounds: 3
"@
    [System.IO.File]::WriteAllText((Join-Path $tmp "task-state.yaml"), $bad, [System.Text.UTF8Encoding]::new($false))
    [System.IO.File]::WriteAllText((Join-Path $tmp "codex-review-round-04.md"), "round", [System.Text.UTF8Encoding]::new($false))
    $before = $failed
    Test-Task $tmp -ExpectFail
    Remove-Item -Recurse -Force $tmp
    if ($failed) {
        Say "PASS" "round limit and DoD gate reject a bad task"
        $failed = $before
    }
}

if ($TaskDir) {
    $full = $TaskDir
    if (-not [System.IO.Path]::IsPathRooted($full)) { $full = Join-Path $Root $TaskDir }
    Test-Task $full
    $token = "MAWS-1.0.0-TAPTOT"
    Get-ChildItem -Path $full -Filter "*-review-round-*.md" -ErrorAction SilentlyContinue | ForEach-Object {
        $text = Read-Text $_.FullName
        if ([string]::IsNullOrWhiteSpace($text)) {
            Say "FAIL" "$($_.Name) is empty"
        } elseif ($text -notmatch [regex]::Escape($token)) {
            Say "FAIL" "$($_.Name) did not quote rule_token"
        } else {
            Say "PASS" "$($_.Name) quotes rule_token"
        }
    }
    $logDir = Join-Path $full "logs"
    if (Test-Path $logDir) {
        $byReviewer = @{}
        Get-ChildItem -Path $logDir -Filter "*-meta.json" | ForEach-Object {
            $name = $_.Name.Split("-")[0]
            $meta = Read-Text $_.FullName
            $ok = $meta -match '"exit_code":\s*0'
            if (-not $byReviewer.ContainsKey($name)) { $byReviewer[$name] = $false }
            if ($ok) { $byReviewer[$name] = $true }
        }
        foreach ($key in $byReviewer.Keys) {
            if ($byReviewer[$key]) { Say "PASS" "$key has a successful CLI exit" }
            else { Say "FAIL" "$key has no successful CLI exit" }
        }
    }
}

if ($failed) { exit 1 }
Write-Output "MAWS validation passed"
exit 0
