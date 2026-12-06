# Calls one read-only reviewer CLI and saves stdout, stderr, exit code, and the reply.
# Refuses sandbox bypass. Does not change the locked model. Enforces a timeout.
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('codex', 'claude', 'antigravity')]
    [string]$Reviewer,

    [Parameter(Mandatory = $true)]
    [string]$PromptFile,

    [Parameter(Mandatory = $true)]
    [string]$OutFile,

    [string]$LogDir = "",
    [string]$ResumeId = "",
    [int]$TimeoutSec = 1200
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root

$AgyDir = Join-Path $env:LOCALAPPDATA "agy\bin"
if (Test-Path $AgyDir) {
    $env:PATH = "$AgyDir;" + $env:PATH
}

function Resolve-Bin([string]$Name, [string]$Fallback) {
    if ($Name -eq "codex") {
        $ps1 = Get-Command "codex.ps1" -ErrorAction SilentlyContinue
        if ($ps1) { return $ps1.Source }
    }
    foreach ($candidate in @("$Name.cmd", "$Name.exe", $Name)) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -notlike "*.ps1") { return $cmd.Source }
    }
    if ($Fallback -and (Test-Path $Fallback)) { return $Fallback }
    throw "CLI not found: $Name"
}

function Read-Utf8([string]$Path) {
    $full = (Resolve-Path $Path).Path
    return [System.IO.File]::ReadAllText($full, [System.Text.UTF8Encoding]::new($false))
}

function Write-Utf8([string]$Path, [string]$Text) {
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    [System.IO.File]::WriteAllText($Path, $Text, [System.Text.UTF8Encoding]::new($false))
}

function Read-Captured([string]$Path) {
    if (-not (Test-Path $Path)) { return "" }
    $bytes = [System.IO.File]::ReadAllBytes((Resolve-Path $Path))
    if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) {
        return [System.Text.Encoding]::Unicode.GetString($bytes, 2, $bytes.Length - 2)
    }
    if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) {
        return [System.Text.Encoding]::UTF8.GetString($bytes, 3, $bytes.Length - 3)
    }
    return [System.Text.Encoding]::UTF8.GetString($bytes)
}

function Quote-Ps([string]$Text) {
    return "'" + ($Text -replace "'", "''") + "'"
}

if (-not (Test-Path $PromptFile)) { throw "Prompt file not found: $PromptFile" }
$prompt = Read-Utf8 $PromptFile
if ([string]::IsNullOrWhiteSpace($prompt)) { throw "Prompt file is empty: $PromptFile" }

$agentsPath = Join-Path $Root "AGENTS.md"
if (-not (Test-Path $agentsPath)) { throw "Master rule missing: AGENTS.md" }
$ruleVersion = "1.0.0"
foreach ($line in [System.IO.File]::ReadAllLines($agentsPath)) {
    if ($line -like "rule_version:*") {
        $ruleVersion = $line.Split(":", 2)[1].Trim()
    }
}

if (-not $LogDir) {
    $LogDir = Join-Path (Split-Path -Parent $OutFile) "logs"
}
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
}

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$stdoutPath = Join-Path $LogDir "$Reviewer-$stamp-stdout.txt"
$stderrPath = Join-Path $LogDir "$Reviewer-$stamp-stderr.txt"
$metaPath = Join-Path $LogDir "$Reviewer-$stamp-meta.json"
$promptTemp = Join-Path $LogDir "$Reviewer-$stamp-prompt.txt"
$childPath = Join-Path $LogDir "$Reviewer-$stamp-child.ps1"

# Tell the reviewer where the master rule is. Do not include rule_token here.
$preamble = @"
MAWS rule_version $ruleVersion. Read the master rule file at $agentsPath and quote its rule_token line exactly. Read your role file under .ai-review/roles. Do not edit business source. Do not bypass the sandbox. Then follow the task.

"@
Write-Utf8 $promptTemp ($preamble + $prompt)

$bin = $null
$argList = @()
$pipeStdin = $false
$promptFull = (Resolve-Path $PromptFile).Path

switch ($Reviewer) {
    "codex" {
        $bin = Resolve-Bin "codex" ""
        if ($ResumeId) {
            $argList = @("exec", "resume", "-m", "gpt-6-luna", "-o", $OutFile, $ResumeId, "-")
        } else {
            $argList = @("exec", "-m", "gpt-6-luna", "--sandbox", "read-only", "--color", "never", "-o", $OutFile, "-")
        }
        $pipeStdin = $true
    }
    "claude" {
        $bin = Resolve-Bin "claude" ""
        $task = "Read $agentsPath and quote its rule_token line. Read .ai-review/roles/claude-architect.md. Then follow $promptFull. Do not run shell commands. Do not edit files. Your final message is the complete review."
        $argList = @(
            "-p",
            "--permission-mode", "plan",
            "--disallowedTools", "Edit,Write,NotebookEdit,Bash,PowerShell",
            "--output-format", "text"
        )
        if ($ResumeId) { $argList += @("--resume", $ResumeId) }
        $argList += $task
    }
    "antigravity" {
        $fallback = Join-Path $env:LOCALAPPDATA "agy\bin\agy.exe"
        $bin = Resolve-Bin "agy" $fallback
        $task = "Read $agentsPath and quote its rule_token line. Read .ai-review/roles/antigravity-fitness.md. Then follow $promptFull. Do not run shell commands. Do not edit files. Your final message is the complete review."
        $argList = @("--mode", "plan", "--sandbox", "--output-format", "text")
        if ($ResumeId) { $argList += @("--resume", $ResumeId) }
        $argList += @("-p", $task)
    }
}

$argLiteral = ($argList | ForEach-Object { Quote-Ps $_ }) -join ", "
$pipeWord = if ($pipeStdin) { '$true' } else { '$false' }
$child = @"
`$ErrorActionPreference = 'Continue'
`$utf8 = New-Object System.Text.UTF8Encoding `$false
[Console]::OutputEncoding = `$utf8
`$OutputEncoding = `$utf8
Set-Location $(Quote-Ps $Root)
`$env:PATH = $(Quote-Ps $AgyDir) + ';' + `$env:PATH
`$bin = $(Quote-Ps $bin)
`$argList = @($argLiteral)
`$prompt = [System.IO.File]::ReadAllText($(Quote-Ps $promptTemp))
if ($pipeWord) {
    `$prompt | & `$bin @argList 1> $(Quote-Ps $stdoutPath) 2> $(Quote-Ps $stderrPath)
} else {
    & `$bin @argList 1> $(Quote-Ps $stdoutPath) 2> $(Quote-Ps $stderrPath)
}
exit `$LASTEXITCODE
"@
Write-Utf8 $childPath $child

$started = (Get-Date).ToString("o")
$exitCode = 1
$timedOut = $false
$proc = Start-Process -FilePath "powershell.exe" -ArgumentList @(
    "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $childPath
) -PassThru -WindowStyle Hidden
if ($TimeoutSec -gt 0) {
    if (-not $proc.WaitForExit($TimeoutSec * 1000)) {
        $timedOut = $true
        & taskkill.exe /PID $proc.Id /T /F 1> $null 2> $null
        $exitCode = 124
        Write-Utf8 $stderrPath "TIMEOUT after $TimeoutSec seconds"
    } else {
        $exitCode = $proc.ExitCode
    }
} else {
    $proc.WaitForExit()
    $exitCode = $proc.ExitCode
}

if ($Reviewer -ne "codex") {
    $text = ""
    if (Test-Path $stdoutPath) {
        $text = Read-Captured $stdoutPath
    }
    Write-Utf8 $OutFile $text
    if ([string]::IsNullOrWhiteSpace($text) -and $exitCode -eq 0) { $exitCode = 2 }
} elseif ($exitCode -eq 0) {
    $produced = ""
    if (Test-Path $OutFile) {
        $produced = [System.IO.File]::ReadAllText($OutFile, [System.Text.UTF8Encoding]::new($false))
    }
    if ([string]::IsNullOrWhiteSpace($produced)) { $exitCode = 2 }
}

$ended = (Get-Date).ToString("o")
$hash = (Get-FileHash -Algorithm SHA256 $PromptFile).Hash
$meta = [ordered]@{
    reviewer = $Reviewer
    bin = $bin
    resume_id = $ResumeId
    rule_version = $ruleVersion
    rule_file = $agentsPath
    prompt_file = $promptFull
    prompt_sha256 = $hash
    out_file = $OutFile
    stdout = $stdoutPath
    stderr = $stderrPath
    exit_code = $exitCode
    timed_out = $timedOut
    timeout_sec = $TimeoutSec
    started = $started
    ended = $ended
    sandbox_bypass = $false
}
if ($Reviewer -eq "codex" -and $ResumeId) {
    $meta["sandbox_note"] = "resume subcommand has no --sandbox flag in Codex 0.174.0"
}
Write-Utf8 $metaPath ($meta | ConvertTo-Json -Depth 4)
Write-Output "EXIT:$exitCode"
Write-Output "OUT:$OutFile"
Write-Output "META:$metaPath"
exit $exitCode
