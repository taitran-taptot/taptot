# Creates the next .ai-review/tasks/TASK-NNN directory with MAWS state files.
param(
    [string]$Title = "",
    [ValidateSet("S", "M", "H", "R")]
    [string]$Class = "M",
    [ValidateSet("REVIEW_ONLY", "SEMI_AUTO", "FULL_AUTO")]
    [string]$Mode = "REVIEW_ONLY"
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$TaskRoot = Join-Path $Root ".ai-review\tasks"
if (-not (Test-Path $TaskRoot)) {
    New-Item -ItemType Directory -Force -Path $TaskRoot | Out-Null
}

$max = 0
Get-ChildItem -Path $TaskRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.Name -match '^TASK-(\d+)$') {
        $n = [int]$Matches[1]
        if ($n -gt $max) { $max = $n }
    }
}
$id = "TASK-{0:D3}" -f ($max + 1)
$dir = Join-Path $TaskRoot $id
New-Item -ItemType Directory -Force -Path (Join-Path $dir "logs") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $dir "prompts") | Out-Null

$rev = ""
try { $rev = (& git -C $Root rev-parse --short HEAD 2>$null) } catch { $rev = "" }
$today = Get-Date -Format "yyyy-MM-dd"
$utf8 = [System.Text.UTF8Encoding]::new($false)

$requirement = @"
# $id

Ngày: $today
Chế độ: $Mode
Class: $Class
Tiêu đề: $Title
rule_version: 1.0.0

## Mục tiêu

## Phạm vi

## Ngoài phạm vi

## Reviewer

## Quyền

$Mode. Không vượt quyền trong AGENTS.md.
"@
[System.IO.File]::WriteAllText((Join-Path $dir "requirement.md"), $requirement.Trim() + "`n", $utf8)
[System.IO.File]::WriteAllText((Join-Path $dir "scope.md"), "# Phạm vi`n`n# Ngoài phạm vi`n", $utf8)
[System.IO.File]::WriteAllText((Join-Path $dir "acceptance-criteria.md"), "# Acceptance`n`n- [ ] `n", $utf8)
$state = @"
id: $id
title: "$Title"
class: $Class
mode: $Mode
state: CREATED
rule_version: "1.0.0"
git_revision: "$rev"
phase: REQUIREMENT_ANALYSIS
agents: []
rounds_used: 0
max_review_rounds: 3
max_fix_rounds: 2
phases_done: []
phases_skipped: []
"@
[System.IO.File]::WriteAllText((Join-Path $dir "task-state.yaml"), $state.Trim() + "`n", $utf8)
Write-Output $dir
