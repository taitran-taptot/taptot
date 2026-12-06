# Sequential task queue for MAWS. State only. Does not edit business source,
# does not call reviewers, and does not write under .ai-review/tasks.
[CmdletBinding()]
param(
    [string]$Action = "",
    [string]$QueueId = "",
    [string]$ItemId = "",
    [string]$Title = "",
    [string]$RequestFile = "",
    [string]$RequestText = "",
    [string]$SourceFile = "",
    [string]$DependsOn = "",
    [string]$Profile = "",
    [string]$Class = "",
    [ValidateSet("", "REVIEW_ONLY", "SEMI_AUTO", "FULL_AUTO")]
    [string]$Mode = "",
    [string]$TouchesSource = "",
    [string[]]$IncludeOptional = @(),
    [string]$OptionalReason = "",
    [string]$Status = "",
    [string]$Reason = "",
    [string]$Evidence = "",
    [string]$Phase = "",
    [string]$Summary = "",
    [string]$EvidenceNote = "",
    [string]$Unresolved = "",
    [string]$NextAction = "",
    [string]$Round = "1",
    [string]$Verdict = "",
    [string]$Tests = "",
    [string]$TestReason = "",
    [string]$Changes = "",
    [string]$AcceptanceResult = "",
    [string]$Remaining = "",
    [string]$ScopeFile = "",
    [string]$Path = "",
    [string]$MawsTaskDir = "",
    [string]$Root = "",
    [switch]$ContinueIndependent,
    [switch]$SelfTest
)

$ErrorActionPreference = "Stop"
$script:InstallRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if ($Root) {
    $script:DataRoot = (Resolve-Path $Root).Path
} else {
    $script:DataRoot = $script:InstallRoot
}
$script:GitRoot = $script:DataRoot
$script:ValidatorOverride = ""
$script:Utf8 = New-Object System.Text.UTF8Encoding $false

$script:QueueKeys = @(
    "id", "extension_version", "rule_version", "rule_token", "status",
    "continue_independent", "order_locked", "current_item", "created_at",
    "updated_at", "source_file", "protected_tasks", "items"
)
$script:ItemKeys = @(
    "id", "order", "title", "status", "class", "mode", "profile",
    "touches_source", "depends_on", "agents", "optional_agents",
    "optional_reason", "maws_task_dir", "phase", "checkpoint", "block_reason",
    "failure_reason", "failure_evidence", "skip_reason", "regression_reason",
    "verdict", "tests", "test_reason", "changes", "acceptance_result",
    "remaining", "quality_gate", "definition_of_done", "git_revision_start",
    "overwrite_risk", "report", "started_at", "updated_at"
)
$script:ListKeys = @("depends_on", "agents", "optional_agents", "items", "protected_tasks", "dependency_results")
$script:Phases = @(
    "REQUIREMENT_ANALYSIS", "SOLUTION_DESIGN", "INDEPENDENT_REVIEW",
    "DISCUSSION_AND_VERIFICATION", "IMPLEMENTATION", "TESTING",
    "INDEPENDENT_RETEST", "ACCEPTANCE_AND_REPORT"
)
$script:ActiveStatus = @("IN_PROGRESS", "REVIEWING", "TESTING", "WAITING_APPROVAL", "RATE_LIMITED")
$script:Transitions = @{
    "PENDING"           = @("IN_PROGRESS", "SKIPPED", "BLOCKED")
    "IN_PROGRESS"       = @("REVIEWING", "TESTING", "WAITING_APPROVAL", "RATE_LIMITED", "FAILED", "BLOCKED", "COMPLETED")
    "REVIEWING"         = @("IN_PROGRESS", "TESTING", "WAITING_APPROVAL", "RATE_LIMITED", "FAILED", "BLOCKED")
    "TESTING"           = @("IN_PROGRESS", "REVIEWING", "WAITING_APPROVAL", "RATE_LIMITED", "FAILED", "BLOCKED", "COMPLETED")
    "WAITING_APPROVAL"  = @("IN_PROGRESS", "FAILED", "BLOCKED", "SKIPPED")
    "RATE_LIMITED"      = @("IN_PROGRESS", "FAILED", "BLOCKED")
    "BLOCKED"           = @()
    "FAILED"            = @()
    "COMPLETED"         = @()
    "SKIPPED"           = @()
}

function Read-Utf8([string]$Path) {
    return [System.IO.File]::ReadAllText((Resolve-Path $Path), $script:Utf8)
}

function Write-Utf8([string]$Path, [string]$Text) {
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    [System.IO.File]::WriteAllText($Path, $Text, $script:Utf8)
}

function Get-Stamp {
    return (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssK")
}

function Format-Quoted([string]$Value) {
    if ($null -eq $Value) { $Value = "" }
    $escaped = $Value.Replace("\", "\\").Replace('"', '\"')
    return '"' + $escaped + '"'
}

function Unquote([string]$Value) {
    $text = $Value.Trim()
    if ($text.Length -ge 2 -and $text.StartsWith('"') -and $text.EndsWith('"')) {
        $inner = $text.Substring(1, $text.Length - 2)
        return $inner.Replace('\"', '"').Replace("\\", "\")
    }
    return $text
}

function New-StringList {
    $list = New-Object "System.Collections.Generic.List[string]"
    return ,$list
}

function ConvertTo-QueueYaml($Map) {
    $lines = New-StringList
    foreach ($key in @($Map.Keys)) {
        $val = $Map[$key]
        $isList = ($val -is [System.Collections.IList]) -and -not ($val -is [string])
        if ($isList) {
            if ($val.Count -eq 0) {
                $lines.Add("${key}: []")
            } else {
                $lines.Add("${key}:")
                foreach ($item in $val) {
                    $lines.Add("  - $(Format-Quoted ([string]$item))")
                }
            }
        } else {
            $lines.Add("${key}: $(Format-Quoted ([string]$val))")
        }
    }
    return (($lines -join "`n") + "`n")
}

function Read-QueueYaml([string]$Path) {
    $map = @{}
    $lines = [System.IO.File]::ReadAllLines((Resolve-Path $Path), $script:Utf8)
    $i = 0
    while ($i -lt $lines.Length) {
        $line = $lines[$i]
        if ($line -match '^\s*$' -or $line -match '^\s*#') { $i++; continue }
        if ($line -match '^([A-Za-z0-9_]+):\s*\[(.*)\]\s*$') {
            $list = New-StringList
            $inner = $Matches[2].Trim()
            if ($inner) {
                foreach ($part in $inner.Split(",")) { $list.Add((Unquote $part.Trim())) }
            }
            $map[$Matches[1]] = $list
            $i++
            continue
        }
        if ($line -match '^([A-Za-z0-9_]+):\s*$') {
            $key = $Matches[1]
            $list = New-StringList
            $i++
            while ($i -lt $lines.Length -and $lines[$i] -match '^\s+-\s+(.*)$') {
                $list.Add((Unquote $Matches[1].Trim()))
                $i++
            }
            $map[$key] = $list
            continue
        }
        if ($line -match '^([A-Za-z0-9_]+):\s*(.*)$') {
            $map[$Matches[1]] = Unquote $Matches[2]
            $i++
            continue
        }
        throw "Cannot parse YAML line: $line"
    }
    foreach ($key in $script:ListKeys) {
        if (-not $map.ContainsKey($key) -or $null -eq $map[$key]) {
            $map[$key] = New-StringList
        }
    }
    return $map
}

function Write-MapFile([string]$Path, $Map, [string[]]$Keys) {
    $ordered = [ordered]@{}
    foreach ($key in $Keys) {
        if ($script:ListKeys -contains $key) {
            $list = New-StringList
            if ($Map.ContainsKey($key) -and $null -ne $Map[$key]) {
                foreach ($item in @($Map[$key])) {
                    if ($null -ne $item -and [string]$item -ne "") { $list.Add([string]$item) }
                }
            }
            $ordered[$key] = $list
        } else {
            $value = ""
            if ($Map.ContainsKey($key) -and $null -ne $Map[$key]) { $value = [string]$Map[$key] }
            $ordered[$key] = $value
        }
    }
    Write-Utf8 $Path (ConvertTo-QueueYaml $ordered)
}

function Field($Map, [string]$Key) {
    if ($null -eq $Map -or -not $Map.ContainsKey($Key) -or $null -eq $Map[$Key]) { return "" }
    return [string]$Map[$Key]
}

function List-Field($Map, [string]$Key) {
    $list = New-StringList
    if ($null -eq $Map -or -not $Map.ContainsKey($Key) -or $null -eq $Map[$Key]) { return ,$list }
    foreach ($item in @($Map[$Key])) {
        if ($null -ne $item -and [string]$item -ne "") { $list.Add([string]$item) }
    }
    return ,$list
}

function Get-QueueDir([string]$Id) {
    if ($Id -notmatch '^QUEUE-\d{3}$') { throw "bad queue id: $Id" }
    return (Join-Path $script:DataRoot ".ai-review\queues\$Id")
}

function Get-ItemDir([string]$Queue, [string]$QItem) {
    if ($QItem -notmatch '^QITEM-\d{3}$') { throw "bad item id: $QItem" }
    return (Join-Path (Get-QueueDir $Queue) "items\$QItem")
}

function Read-Queue([string]$Id) {
    return (Read-QueueYaml (Join-Path (Get-QueueDir $Id) "queue.yaml"))
}

function Save-Queue($Map) {
    $Map["updated_at"] = Get-Stamp
    Write-MapFile (Join-Path (Get-QueueDir (Field $Map "id")) "queue.yaml") $Map $script:QueueKeys
}

function Read-Item([string]$Queue, [string]$QItem) {
    return (Read-QueueYaml (Join-Path (Get-ItemDir $Queue $QItem) "item.yaml"))
}

function Save-Item([string]$Queue, $Map) {
    $Map["updated_at"] = Get-Stamp
    Write-MapFile (Join-Path (Get-ItemDir $Queue (Field $Map "id")) "item.yaml") $Map $script:ItemKeys
}

function Add-History([string]$Queue, [string]$QItem, [string]$Line) {
    $path = Join-Path (Get-ItemDir $Queue $QItem) "history.log"
    $prior = ""
    if (Test-Path $path) { $prior = Read-Utf8 $path }
    Write-Utf8 $path ($prior + (Get-Stamp) + " " + $Line + "`n")
}

function Get-Items([string]$Id) {
    $queue = Read-Queue $Id
    $list = New-Object System.Collections.Generic.List[object]
    foreach ($itemId in (List-Field $queue "items")) {
        $list.Add((Read-Item $Id $itemId))
    }
    $sorted = @($list | Sort-Object { [int](Field $_ "order") })
    return ,$sorted
}

function Get-QueueIds {
    $root = Join-Path $script:DataRoot ".ai-review\queues"
    $list = New-StringList
    if (-not (Test-Path $root)) { return ,$list }
    Get-ChildItem -Path $root -Directory | ForEach-Object {
        if ($_.Name -match '^QUEUE-\d{3}$' -and (Test-Path (Join-Path $_.FullName "queue.yaml"))) {
            $list.Add($_.Name)
        }
    }
    return ,$list
}

function Resolve-Queue([string]$Id) {
    if ($Id) { return $Id }
    $ids = Get-QueueIds
    if ($ids.Count -eq 0) { throw "no queue exists" }
    if ($ids.Count -eq 1) { return $ids[0] }
    $best = ""
    $bestStamp = ""
    foreach ($candidate in $ids) {
        $stamp = Field (Read-Queue $candidate) "updated_at"
        if ($stamp -gt $bestStamp) { $best = $candidate; $bestStamp = $stamp }
    }
    return $best
}

function Get-ProtectedTasks {
    $list = New-StringList
    $taskRoot = Join-Path $script:DataRoot ".ai-review\tasks"
    if (-not (Test-Path $taskRoot)) { return ,$list }
    Get-ChildItem -Path $taskRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.Name -match '^TASK-\d+$') { $list.Add($_.Name) }
    }
    return ,$list
}

function Read-TaskFlags([string]$StatePath) {
    $flags = New-StringList
    foreach ($line in [System.IO.File]::ReadAllLines($StatePath, $script:Utf8)) {
        if ($line -match '^(status|state):\s*(.+)$') {
            $value = $Matches[2].Trim().Trim('"').Trim("'")
            if ($value) { $flags.Add($value) }
        }
        if ($line -match '^title:\s*(.+)$' -and -not $flags.Contains("__title__")) {
            $script:ReadTitle = Unquote $Matches[1]
        }
    }
    return ,$flags
}

function New-Queue {
    $root = Join-Path $script:DataRoot ".ai-review\queues"
    if (-not (Test-Path $root)) { New-Item -ItemType Directory -Force -Path $root | Out-Null }
    $max = 0
    foreach ($id in (Get-QueueIds)) {
        $n = [int]$id.Substring(6)
        if ($n -gt $max) { $max = $n }
    }
    $id = "QUEUE-{0:D3}" -f ($max + 1)
    $dir = Get-QueueDir $id
    New-Item -ItemType Directory -Force -Path (Join-Path $dir "items") | Out-Null
    $continue = "false"
    if ($ContinueIndependent) { $continue = "true" }
    $map = @{
        id = $id
        extension_version = "1.0.0"
        rule_version = "1.0.0"
        rule_token = "MAWS-1.0.0-TAPTOT"
        status = "BUILDING"
        continue_independent = $continue
        order_locked = "true"
        current_item = ""
        created_at = Get-Stamp
        updated_at = ""
        source_file = ""
        protected_tasks = (Get-ProtectedTasks)
        items = (New-StringList)
    }
    if ($SourceFile) {
        if (-not (Test-Path $SourceFile)) { throw "source file not found: $SourceFile" }
        $dest = Join-Path $dir "source.md"
        Write-Utf8 $dest (Read-Utf8 $SourceFile)
        $map["source_file"] = "source.md"
    }
    Save-Queue $map
    Write-Output $id
}

function Add-QueueItem([string]$Id, [string]$ItemTitle, [string]$DepText) {
    $queue = Read-Queue $Id
    if ((Field $queue "status") -ne "BUILDING") { throw "queue is sealed" }
    if (-not $ItemTitle.Trim()) { throw "title is required" }
    $items = List-Field $queue "items"
    $next = $items.Count + 1
    $itemId = "QITEM-{0:D3}" -f $next
    $deps = New-StringList
    if ($DepText.Trim()) {
        foreach ($part in $DepText.Split(",")) {
            $dep = $part.Trim()
            if (-not $dep) { continue }
            if ($dep -eq $itemId) { throw "item cannot depend on itself" }
            if ($items -notcontains $dep) { throw "unknown dependency: $dep" }
            $depItem = Read-Item $Id $dep
            if ([int](Field $depItem "order") -ge $next) { throw "dependency must be earlier in the queue" }
            $deps.Add($dep)
        }
    }
    $dir = Get-ItemDir $Id $itemId
    New-Item -ItemType Directory -Force -Path (Join-Path $dir "checkpoints") | Out-Null
    $requestPath = Join-Path $dir "request.md"
    if ($RequestFile -and $RequestText) { throw "pass either RequestFile or RequestText" }
    if ($RequestFile) {
        if (-not (Test-Path $RequestFile)) { throw "request file not found: $RequestFile" }
        Write-Utf8 $requestPath (Read-Utf8 $RequestFile)
    } elseif ($RequestText) {
        Write-Utf8 $requestPath ($RequestText.Trim() + "`n")
    } else {
        throw "request text or request file is required"
    }
    Write-Utf8 (Join-Path $dir "acceptance.md") "# Acceptance`n`n"
    $item = @{
        id = $itemId
        order = [string]$next
        title = $ItemTitle.Trim()
        status = "PENDING"
        class = ""
        mode = "REVIEW_ONLY"
        profile = ""
        touches_source = "false"
        depends_on = $deps
        agents = (New-StringList)
        optional_agents = (New-StringList)
        optional_reason = ""
        maws_task_dir = ""
        phase = ""
        checkpoint = ""
        block_reason = ""
        failure_reason = ""
        failure_evidence = ""
        skip_reason = ""
        regression_reason = ""
        verdict = ""
        tests = ""
        test_reason = ""
        changes = ""
        acceptance_result = ""
        remaining = ""
        quality_gate = ""
        definition_of_done = ""
        git_revision_start = ""
        overwrite_risk = ""
        report = ""
        started_at = ""
        updated_at = ""
    }
    Save-Item $Id $item
    $items.Add($itemId)
    $queue["items"] = $items
    Save-Queue $queue
    Add-History $Id $itemId "add"
    Write-Output $itemId
}

function Seal-Queue([string]$Id) {
    $queue = Read-Queue $Id
    if ((Field $queue "status") -ne "BUILDING") { throw "queue is already sealed" }
    if ((List-Field $queue "items").Count -eq 0) { throw "queue has no items" }
    $queue["status"] = "ACTIVE"
    $queue["order_locked"] = "true"
    Save-Queue $queue
    Write-Output "SEALED $Id"
}

function Get-Profiles {
    $dir = Join-Path $script:InstallRoot ".ai-review\task-queue\profiles"
    $map = @{}
    Get-ChildItem -Path $dir -Filter "*.yaml" | ForEach-Object {
        $profile = Read-QueueYaml $_.FullName
        $map[(Field $profile "id")] = $profile
    }
    return $map
}

function Set-Classification([string]$Id, [string]$QItem, [string]$ProfileId) {
    $queue = Read-Queue $Id
    if ((Field $queue "status") -eq "BUILDING") { throw "seal the queue before classify" }
    $item = Read-Item $Id $QItem
    if ((Field $item "status") -ne "PENDING") { throw "classify is only available while PENDING" }
    $profiles = Get-Profiles
    if (-not $profiles.ContainsKey($ProfileId)) { throw "unknown profile: $ProfileId" }
    $profile = $profiles[$ProfileId]
    $wanted = $Class
    if (-not $wanted) { $wanted = Field $profile "class" }
    if ($wanted -ne (Field $profile "class")) {
        throw "class $wanted does not match profile $ProfileId"
    }
    $agents = List-Field $profile "agents"
    $optional = List-Field $profile "optional_agents"
    $selectedOptional = New-StringList
    foreach ($name in @($IncludeOptional)) {
        if (-not $name) { continue }
        if ($optional -notcontains $name) { throw "optional agent is not allowed for ${ProfileId}: $name" }
        if ($agents -contains $name) { throw "agent is already required: $name" }
        $selectedOptional.Add($name)
        $agents.Add($name)
    }
    if ($selectedOptional.Count -gt 0 -and -not $OptionalReason.Trim()) {
        throw "optional agents require OptionalReason"
    }
    $touches = $TouchesSource
    if (-not $touches) { $touches = Field $profile "default_touches_source" }
    if ($touches -ne "true" -and $touches -ne "false") { throw "TouchesSource must be true or false" }
    $itemMode = $Mode
    if (-not $itemMode) { $itemMode = "REVIEW_ONLY" }
    $item["class"] = $wanted
    $item["mode"] = $itemMode
    $item["profile"] = $ProfileId
    $item["touches_source"] = $touches
    $item["agents"] = $agents
    $item["optional_agents"] = $selectedOptional
    $item["optional_reason"] = $OptionalReason.Trim()
    Save-Item $Id $item
    Add-History $Id $QItem "classify $ProfileId $wanted"
    Write-Output "CLASSIFIED $QItem $ProfileId $wanted"
}

function Invoke-ReadOnlyGit([string]$Repo, [string]$Sub, [string[]]$GitArgs) {
    if ($Sub -notin @("status", "diff", "rev-parse")) { throw "git command not allowed: $Sub" }
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $output = & git -C $Repo $Sub @GitArgs 2>$null
    $code = $LASTEXITCODE
    $ErrorActionPreference = $previous
    $text = @()
    foreach ($row in @($output)) {
        if ($null -ne $row -and [string]$row -ne "") { $text += [string]$row }
    }
    return @{ code = $code; output = $text }
}

function Test-GitRepo([string]$Repo) {
    $result = Invoke-ReadOnlyGit $Repo "rev-parse" @("--is-inside-work-tree")
    return ($result.code -eq 0)
}

function Save-Preflight([string]$Id, [string]$QItem) {
    $dir = Get-ItemDir $Id $QItem
    $path = Join-Path $dir "preflight.txt"
    if (-not (Test-GitRepo $script:GitRoot)) {
        Write-Utf8 $path "git: unavailable`n"
        $item = Read-Item $Id $QItem
        $item["overwrite_risk"] = "unknown"
        $item["git_revision_start"] = ""
        Save-Item $Id $item
        Write-Output "PREFLIGHT git-unavailable"
        return
    }
    $rev = Invoke-ReadOnlyGit $script:GitRoot "rev-parse" @("--short", "HEAD")
    $status = Invoke-ReadOnlyGit $script:GitRoot "status" @("--short")
    $revision = (($rev.output | Where-Object { $_ }) -join "").Trim()
    $lines = @($status.output | Where-Object { $_ })
    $text = "git_revision: $revision`n" + ($lines -join "`n")
    if ($lines.Count -gt 0) { $text = $text + "`n" }
    Write-Utf8 $path ($text.TrimEnd() + "`n")
    $item = Read-Item $Id $QItem
    $item["git_revision_start"] = $revision
    if ($lines.Count -gt 0) { $item["overwrite_risk"] = "true" } else { $item["overwrite_risk"] = "false" }
    Save-Item $Id $item
    Write-Output "PREFLIGHT $($item['overwrite_risk'])"
}

function Read-Scope([string]$Id, [string]$QItem) {
    $path = Join-Path (Get-ItemDir $Id $QItem) "scope-paths.txt"
    $list = New-StringList
    if (-not (Test-Path $path)) { return ,$list }
    foreach ($line in [System.IO.File]::ReadAllLines($path, $script:Utf8)) {
        $rel = $line.Trim()
        if (-not $rel -or $rel.StartsWith("#")) { continue }
        $rel = $rel.Replace("\", "/")
        if ($rel -match '(^|/)\.\.(/|$)' -or $rel.StartsWith("/") -or $rel -match '^[A-Za-z]:') {
            throw "scope path escapes the repo: $rel"
        }
        $full = [System.IO.Path]::GetFullPath((Join-Path $script:GitRoot ($rel.Replace("/", "\"))))
        $rootFull = [System.IO.Path]::GetFullPath($script:GitRoot)
        if (-not $rootFull.EndsWith("\")) { $rootFull = $rootFull + "\" }
        if (-not $full.StartsWith($rootFull, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "scope path escapes the repo: $rel"
        }
        $list.Add($rel)
    }
    return ,$list
}

function Set-ScopePaths([string]$Id, [string]$QItem) {
    if (-not $ScopeFile) { throw "ScopeFile is required" }
    if (-not (Test-Path $ScopeFile)) { throw "scope file not found: $ScopeFile" }
    $incoming = Read-Utf8 $ScopeFile
    foreach ($line in ($incoming -split "`r?`n")) {
        $rel = $line.Trim()
        if (-not $rel -or $rel.StartsWith("#")) { continue }
        $rel = $rel.Replace("\", "/")
        if ($rel -match '(^|/)\.\.(/|$)' -or $rel.StartsWith("/") -or $rel -match '^[A-Za-z]:') {
            throw "scope path escapes the repo: $rel"
        }
    }
    $dest = Join-Path (Get-ItemDir $Id $QItem) "scope-paths.txt"
    Write-Utf8 $dest $incoming
    $count = (Read-Scope $Id $QItem).Count
    if ($count -eq 0) { throw "scope file has no paths" }
    Add-History $Id $QItem "scope $count"
    Write-Output "SCOPE $count"
}

function Save-ItemDiff([string]$Id, [string]$QItem) {
    $queue = Read-Queue $Id
    if ((Field $queue "current_item") -ne $QItem) { throw "diff is only saved for the current item" }
    $paths = Read-Scope $Id $QItem
    $dest = Join-Path (Get-ItemDir $Id $QItem) "diff.patch"
    if ($paths.Count -eq 0) {
        Write-Utf8 $dest "# scope paths not set; full diff not captured`n"
        Write-Output "DIFF_REFUSED scope-missing"
        return
    }
    if (-not (Test-GitRepo $script:GitRoot)) {
        Write-Utf8 $dest "# git unavailable; diff not captured`n"
        Write-Output "DIFF_REFUSED git-unavailable"
        return
    }
    $workArgs = New-Object System.Collections.Generic.List[string]
    $cachedArgs = New-Object System.Collections.Generic.List[string]
    $workArgs.Add("--")
    $cachedArgs.Add("--cached")
    $cachedArgs.Add("--")
    foreach ($scopePath in $paths) {
        $workArgs.Add([string]$scopePath)
        $cachedArgs.Add([string]$scopePath)
    }
    $work = Invoke-ReadOnlyGit $script:GitRoot "diff" $workArgs.ToArray()
    $cached = Invoke-ReadOnlyGit $script:GitRoot "diff" $cachedArgs.ToArray()
    $statusArgs = New-Object System.Collections.Generic.List[string]
    $statusArgs.Add("--short")
    $statusArgs.Add("--")
    foreach ($scopePath in $paths) { $statusArgs.Add([string]$scopePath) }
    $status = Invoke-ReadOnlyGit $script:GitRoot "status" $statusArgs.ToArray()
    $notes = New-StringList
    foreach ($line in @($status.output)) {
        if ($line -and $line.StartsWith("??")) { $notes.Add("# untracked-scope: $line") }
    }
    $body = @()
    $body += "# worktree"
    $body += @($work.output)
    $body += "# index"
    $body += @($cached.output)
    $body += @($notes)
    Write-Utf8 $dest (($body -join "`n").TrimEnd() + "`n")
    Add-History $Id $QItem "save-diff"
    Write-Output "DIFF_SAVED"
}

function Test-ScopePath([string]$Id, [string]$QItem, [string]$RelPath) {
    $rel = $RelPath.Trim().Replace("\", "/")
    $scope = Read-Scope $Id $QItem
    $allowed = $scope -contains $rel
    $dirty = $false
    $preflight = Join-Path (Get-ItemDir $Id $QItem) "preflight.txt"
    if (Test-Path $preflight) {
        foreach ($line in [System.IO.File]::ReadAllLines($preflight, $script:Utf8)) {
            if ($line.Length -ge 4 -and $line.Substring(3).Trim().Replace("\", "/") -eq $rel) { $dirty = $true }
        }
    }
    if ($dirty -and -not $allowed) {
        Write-Output "OVERWRITE_RISK $rel"
        $script:pathCode = 3
        return
    }
    Write-Output "SCOPE_OK $rel"
    $script:pathCode = 0
}

function Sync-AutoBlocks([string]$Id) {
    $changed = $true
    while ($changed) {
        $changed = $false
        $items = Get-Items $Id
        $byId = @{}
        foreach ($item in $items) { $byId[(Field $item "id")] = $item }
        foreach ($item in $items) {
            $blockedBy = ""
            foreach ($dep in (List-Field $item "depends_on")) {
                $depStatus = Field $byId[$dep] "status"
                if ($depStatus -in @("FAILED", "BLOCKED", "SKIPPED")) { $blockedBy = "$dep is $depStatus" }
            }
            $status = Field $item "status"
            if ($blockedBy -and $status -in @("PENDING", "IN_PROGRESS", "REVIEWING", "TESTING", "WAITING_APPROVAL", "RATE_LIMITED")) {
                $item["status"] = "BLOCKED"
                $item["block_reason"] = "auto: $blockedBy"
                Save-Item $Id $item
                Add-History $Id (Field $item "id") "auto-block $blockedBy"
                $changed = $true
            } elseif (-not $blockedBy -and $status -eq "BLOCKED" -and (Field $item "block_reason").StartsWith("auto:")) {
                $item["status"] = "PENDING"
                $item["block_reason"] = ""
                Save-Item $Id $item
                Add-History $Id (Field $item "id") "auto-unblock"
                $changed = $true
            }
        }
    }
}

function Assert-Acceptance([string]$Id, [string]$QItem) {
    $path = Join-Path (Get-ItemDir $Id $QItem) "acceptance.md"
    if (-not (Test-Path $path)) { throw "acceptance criteria missing" }
    $body = @()
    foreach ($line in [System.IO.File]::ReadAllLines($path, $script:Utf8)) {
        if ($line -match '^\s*$' -or $line -match '^\s*#') { continue }
        $body += $line
    }
    if ($body.Count -eq 0) { throw "acceptance criteria empty" }
}

function Assert-CanComplete([string]$Id, $QItem) {
    $itemId = Field $QItem "id"
    Assert-Acceptance $Id $itemId
    $report = Join-Path (Get-ItemDir $Id $itemId) "report.md"
    if (-not (Test-Path $report)) { throw "report missing" }
    if ((Read-Utf8 $report) -notmatch [regex]::Escape($itemId)) { throw "report does not name the item" }
    $verdict = Field $QItem "verdict"
    if ($verdict -notin @("GO", "CONDITIONAL_GO")) { throw "COMPLETED requires verdict GO or CONDITIONAL_GO" }
    $tests = Field $QItem "tests"
    if ($tests -eq "PASS") {
    } elseif ($tests -in @("NOT_RUN", "BLOCKED")) {
        if (-not (Field $QItem "test_reason")) { throw "test reason required" }
        if ($verdict -ne "CONDITIONAL_GO") { throw "tests that are not PASS require CONDITIONAL_GO" }
    } else {
        throw "tests must be PASS, or NOT_RUN or BLOCKED with a conditional verdict"
    }
    if ($verdict -eq "CONDITIONAL_GO" -and ((Field $QItem "remaining") -eq "" -or (Field $QItem "remaining") -eq "none")) {
        throw "CONDITIONAL_GO needs remaining notes"
    }
    if (-not (Field $QItem "changes") -or -not (Field $QItem "acceptance_result")) {
        throw "changes and acceptance result are required"
    }
    $gatesPath = Join-Path (Get-ItemDir $Id $itemId) "gates.yaml"
    if (-not (Test-Path $gatesPath)) { throw "refusing COMPLETED without gates.yaml" }
    $gates = Read-QueueYaml $gatesPath
    if ((Field $gates "quality_gate") -ne "pass" -or (Field $gates "definition_of_done") -ne "pass") {
        throw "refusing COMPLETED because the quality gate or definition of done is not pass"
    }
    $class = Field $QItem "class"
    $maws = Field $QItem "maws_task_dir"
    if ($class -eq "S") {
        if ($maws) { throw "CLASS S must not link a QA task directory" }
        if ((Field $gates "validate_maws") -ne "not_applicable") {
            throw "CLASS S requires validate_maws not_applicable"
        }
    } elseif ($class -in @("M", "H", "R")) {
        if (-not $maws) { throw "class $class requires a linked MAWS task" }
        if ((Field $gates "validate_maws") -ne "pass") { throw "class $class requires validate_maws pass" }
        $queue = Read-Queue $Id
        $taskName = Split-Path $maws -Leaf
        if ((List-Field $queue "protected_tasks") -contains $taskName) {
            throw "refusing to complete against a protected task: $taskName"
        }
        $validator = $script:ValidatorOverride
        if (-not $validator) { $validator = Join-Path $PSScriptRoot "validate-maws.ps1" }
        if (-not (Test-Path $validator)) { throw "validator missing: $validator" }
        $fullMaws = $maws
        if (-not [System.IO.Path]::IsPathRooted($fullMaws)) {
            $fullMaws = Join-Path $script:DataRoot $maws
        }
        & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $validator -TaskDir $fullMaws
        if ($LASTEXITCODE -ne 0) { throw "validate-maws failed with exit $LASTEXITCODE" }
    } else {
        throw "class is not set"
    }
    $QItem["quality_gate"] = "pass"
    $QItem["definition_of_done"] = "pass"
}

function Set-ItemStatus([string]$Id, [string]$QItem, [string]$Target) {
    $allowed = @(
        "PENDING", "IN_PROGRESS", "REVIEWING", "TESTING", "WAITING_APPROVAL",
        "COMPLETED", "BLOCKED", "RATE_LIMITED", "FAILED", "SKIPPED"
    )
    if ($allowed -notcontains $Target) { throw "unknown status: $Target" }
    $queue = Read-Queue $Id
    if ((Field $queue "status") -eq "BUILDING") { throw "seal the queue first" }
    $item = Read-Item $Id $QItem
    $from = Field $item "status"
    $nextAllowed = @($script:Transitions[$from])
    if ($nextAllowed -notcontains $Target) { throw "cannot move $QItem from $from to $Target" }
    if ($Target -eq "IN_PROGRESS") {
        if (-not (Field $item "class") -or -not (Field $item "profile")) { throw "classify the item first" }
        foreach ($other in (Get-Items $Id)) {
            if ((Field $other "id") -eq $QItem) { continue }
            if ($script:ActiveStatus -contains (Field $other "status")) {
                throw "another item is active: $(Field $other 'id')"
            }
        }
        if ((Field $item "touches_source") -eq "true") {
            foreach ($other in (Get-Items $Id)) {
                if ((Field $other "id") -eq $QItem) { continue }
                if ((Field $other "touches_source") -eq "true" -and $script:ActiveStatus -contains (Field $other "status")) {
                    throw "another source-editing item is open: $(Field $other 'id')"
                }
            }
        }
    }
    if ($Target -in @("SKIPPED", "BLOCKED", "WAITING_APPROVAL", "RATE_LIMITED") -and -not $Reason.Trim()) {
        throw "$Target requires a reason"
    }
    if ($Target -eq "FAILED") {
        if (-not $Reason.Trim() -or -not $Evidence.Trim()) { throw "FAILED requires a reason and evidence" }
    }
    if ($Target -eq "COMPLETED") { Assert-CanComplete $Id $item }
    $item["status"] = $Target
    if ($Target -eq "IN_PROGRESS" -and -not (Field $item "started_at")) { $item["started_at"] = Get-Stamp }
    if ($Target -eq "FAILED") {
        $item["failure_reason"] = $Reason.Trim()
        $evidencePath = Join-Path (Get-ItemDir $Id $QItem) "failure.md"
        $body = $Evidence.Trim()
        if (Test-Path $Evidence) { $body = Read-Utf8 $Evidence }
        Write-Utf8 $evidencePath ($body.TrimEnd() + "`n")
        $item["failure_evidence"] = "failure.md"
    }
    if ($Target -eq "BLOCKED") { $item["block_reason"] = $Reason.Trim() }
    if ($Target -eq "SKIPPED") { $item["skip_reason"] = $Reason.Trim() }
    if ($Target -eq "WAITING_APPROVAL" -or $Target -eq "RATE_LIMITED") { $item["block_reason"] = $Reason.Trim() }
    Save-Item $Id $item
    Add-History $Id $QItem "status $from -> $Target"
    $queue = Read-Queue $Id
    if ($Target -eq "IN_PROGRESS") {
        $queue["current_item"] = $QItem
    } elseif ($Target -in @("COMPLETED", "FAILED", "BLOCKED", "SKIPPED") -and (Field $queue "current_item") -eq $QItem) {
        $queue["current_item"] = ""
    }
    Save-Queue $queue
    if ($Target -eq "IN_PROGRESS" -and $from -eq "PENDING") { Save-Preflight $Id $QItem }
    Sync-AutoBlocks $Id
    Update-QueueRollup $Id
    Write-Output "STATUS $QItem $Target"
}

function Update-QueueRollup([string]$Id) {
    $queue = Read-Queue $Id
    if ((Field $queue "status") -eq "BUILDING") { return }
    $decision = Get-Decision $Id
    switch ($decision.action) {
        "QUEUE_COMPLETE" { $queue["status"] = "COMPLETED" }
        "STOP_FOR_APPROVAL" { $queue["status"] = "WAITING_APPROVAL" }
        "STOP_RATE_LIMITED" { $queue["status"] = "RATE_LIMITED" }
        "STOP_FAILED" { $queue["status"] = "FAILED" }
        "STOP_BLOCKED" { $queue["status"] = "BLOCKED" }
        "STOP_DEPENDENCY" { $queue["status"] = "BLOCKED" }
        default { $queue["status"] = "ACTIVE" }
    }
    Save-Queue $queue
}

function Get-Decision([string]$Id) {
    $Queue = Read-Queue $Id
    $id = Field $Queue "id"
    if ((Field $Queue "status") -eq "BUILDING") {
        return @{ action = "STOP_BUILDING"; queue = $id; item = ""; status = "BUILDING"; detail = "seal the queue" }
    }
    $list = Get-Items $Id
    $active = @($list | Where-Object { $script:ActiveStatus -contains (Field $_ "status") })
    if ($active.Count -gt 1) {
        return @{ action = "INCONSISTENT"; queue = $id; item = ""; status = ""; detail = "more than one active item" }
    }
    if ($active.Count -eq 1) {
        $current = $active[0]
        $action = "RESUME"
        if ((Field $current "status") -eq "WAITING_APPROVAL") { $action = "STOP_FOR_APPROVAL" }
        if ((Field $current "status") -eq "RATE_LIMITED") { $action = "STOP_RATE_LIMITED" }
        return @{
            action = $action
            queue = $id
            item = (Field $current "id")
            status = (Field $current "status")
            detail = ""
        }
    }
    $continue = (Field $Queue "continue_independent") -eq "true"
    foreach ($item in $list) {
        $status = Field $item "status"
        if ($status -in @("COMPLETED", "SKIPPED")) { continue }
        if ($status -eq "FAILED") {
            if ($continue) { continue }
            return @{ action = "STOP_FAILED"; queue = $id; item = (Field $item "id"); status = $status; detail = (Field $item "failure_reason") }
        }
        if ($status -eq "BLOCKED") {
            if ($continue) { continue }
            return @{ action = "STOP_BLOCKED"; queue = $id; item = (Field $item "id"); status = $status; detail = (Field $item "block_reason") }
        }
        if ($status -eq "PENDING") {
            foreach ($dep in (List-Field $item "depends_on")) {
                $depItem = $null
                foreach ($candidate in $list) {
                    if ((Field $candidate "id") -eq $dep) { $depItem = $candidate }
                }
                if ($null -eq $depItem -or (Field $depItem "status") -ne "COMPLETED") {
                    return @{
                        action = "STOP_DEPENDENCY"
                        queue = $id
                        item = (Field $item "id")
                        status = "PENDING"
                        detail = "dependency $dep is not COMPLETED"
                    }
                }
            }
            return @{ action = "START"; queue = $id; item = (Field $item "id"); status = "PENDING"; detail = "" }
        }
    }
    foreach ($item in $list) {
        if ((Field $item "status") -notin @("COMPLETED", "SKIPPED")) {
            return @{ action = "STOP_FAILED"; queue = $id; item = (Field $item "id"); status = (Field $item "status"); detail = "queue is not complete" }
        }
    }
    return @{ action = "QUEUE_COMPLETE"; queue = $id; item = ""; status = ""; detail = "" }
}

function Write-Decision($Decision) {
    Write-Output "action: $($Decision.action)"
    Write-Output "queue: $($Decision.queue)"
    Write-Output "item: $($Decision.item)"
    Write-Output "status: $($Decision.status)"
    Write-Output "detail: $($Decision.detail)"
}

function Show-Next([string]$Id) {
    $queue = Read-Queue $Id
    Write-Decision (Get-Decision $Id)
}

function Show-Resume {
    $runnable = @()
    foreach ($id in (Get-QueueIds)) {
        $status = Field (Read-Queue $id) "status"
        if ($status -ne "COMPLETED" -and $status -ne "BUILDING") { $runnable += $id }
    }
    if ($runnable.Count -eq 0) {
        Write-Output "action: NO_OPEN_QUEUE"
        Write-Output "queue:"
        Write-Output "item:"
        Write-Output "status:"
        Write-Output "detail:"
        return
    }
    $best = ""
    $bestStamp = ""
    foreach ($id in $runnable) {
        $stamp = Field (Read-Queue $id) "updated_at"
        if ($stamp -gt $bestStamp) { $best = $id; $bestStamp = $stamp }
    }
    $queue = Read-Queue $best
    $decision = Get-Decision $best
    if ($runnable.Count -gt 1) { $decision.detail = "also_open: " + (($runnable | Where-Object { $_ -ne $best }) -join ",") }
    Write-Decision $decision
}

function Show-Status([string]$Id) {
    $queue = Read-Queue $Id
    Write-Output "queue: $Id"
    Write-Output "queue_status: $(Field $queue 'status')"
    foreach ($item in (Get-Items $Id)) {
        Write-Output ("item: {0} order={1} status={2} class={3} profile={4} title={5}" -f (Field $item "id"), (Field $item "order"), (Field $item "status"), (Field $item "class"), (Field $item "profile"), (Field $item "title"))
    }
}

function Write-Checkpoint([string]$Id, [string]$QItem) {
    if ($script:Phases -notcontains $Phase) { throw "unknown phase: $Phase" }
    if (-not $Summary.Trim()) { throw "summary is required" }
    $item = Read-Item $Id $QItem
    if ((Field $item "status") -eq "PENDING") { throw "start the item before writing a checkpoint" }
    $template = Read-Utf8 (Join-Path $script:InstallRoot ".ai-review\templates\queue-checkpoint.md")
    $rev = Field $item "git_revision_start"
    $filled = Fill-Template $template @{
        item_id = $QItem
        message_id = "$Id-$QItem-$Phase"
        round = $Round
        phase = $Phase
        rule_version = "1.0.0"
        rule_token = "MAWS-1.0.0-TAPTOT"
        git_revision = $rev
        summary = $Summary.Trim()
        evidence = $EvidenceNote.Trim()
        unresolved = $Unresolved.Trim()
        next_action = $NextAction.Trim()
        status = (Field $item "status")
    }
    $checkpointDir = Join-Path (Get-ItemDir $Id $QItem) "checkpoints"
    Write-Utf8 (Join-Path $checkpointDir ($Phase + ".md")) $filled
    $deps = New-StringList
    foreach ($dep in (List-Field $item "depends_on")) { $deps.Add("items/$dep/report.md") }
    $context = @{
        master_rule = "AGENTS.md"
        roles = ".ai-review/roles"
        request = "items/$QItem/request.md"
        specs = ".ai-review/task-queue/spec.md"
        dependency_results = $deps
        business_decisions = ""
        excluded = "previous task transcripts"
    }
    $contextKeys = @("master_rule", "roles", "request", "specs", "dependency_results", "business_decisions", "excluded")
    Write-MapFile (Join-Path (Get-ItemDir $Id $QItem) "context.yaml") $context ($contextKeys + @())
    $item["phase"] = $Phase
    $item["checkpoint"] = "checkpoints/$Phase.md"
    Save-Item $Id $item
    Add-History $Id $QItem "checkpoint $Phase"
    Write-Output "CHECKPOINT $QItem $Phase"
}

function Fill-Template([string]$Text, $Map) {
    foreach ($key in @($Map.Keys)) {
        $value = ""
        if ($null -ne $Map[$key]) { $value = [string]$Map[$key] }
        $Text = $Text.Replace("{{" + $key + "}}", $value)
    }
    return $Text
}

function Write-ItemReport([string]$Id, [string]$QItem) {
    if ($Verdict -notin @("GO", "CONDITIONAL_GO", "NO_GO")) { throw "verdict is required" }
    if ($Tests -notin @("PASS", "FAIL", "BLOCKED", "NOT_RUN")) { throw "tests value is required" }
    if (-not $Changes.Trim() -or -not $AcceptanceResult.Trim()) { throw "changes and acceptance result are required" }
    $item = Read-Item $Id $QItem
    $item["verdict"] = $Verdict
    $item["tests"] = $Tests
    $item["test_reason"] = $TestReason.Trim()
    $item["changes"] = $Changes.Trim()
    $item["acceptance_result"] = $AcceptanceResult.Trim()
    $item["remaining"] = $Remaining.Trim()
    $agents = (List-Field $item "agents") -join ", "
    $template = Read-Utf8 (Join-Path $script:InstallRoot ".ai-review\templates\queue-item-report.md")
    $filled = Fill-Template $template @{
        item_id = $QItem
        queue_id = $Id
        title = (Field $item "title")
        class = (Field $item "class")
        mode = (Field $item "mode")
        agents = $agents
        maws_task_dir = (Field $item "maws_task_dir")
        status = (Field $item "status")
        verdict = $Verdict
        changes = $Changes.Trim()
        tests = $Tests
        test_reason = $TestReason.Trim()
        acceptance_result = $AcceptanceResult.Trim()
        remaining = $Remaining.Trim()
    }
    Write-Utf8 (Join-Path (Get-ItemDir $Id $QItem) "report.md") $filled
    $item["report"] = "report.md"
    Save-Item $Id $item
    Add-History $Id $QItem "report $Verdict $Tests"
    Write-Output "REPORT $QItem"
}

function Write-Summary([string]$Id) {
    $queue = Read-Queue $Id
    $rows = New-StringList
    $open = New-StringList
    foreach ($item in (Get-Items $Id)) {
        $status = Field $item "status"
        if ($status -notin @("COMPLETED", "SKIPPED")) { $open.Add((Field $item "id")) }
        $title = (Field $item "title").Replace("|", "/")
        $rows.Add(("| {0} | {1} | {2} | {3} | {4} | {5} |" -f (Field $item "id"), (Field $item "order"), $status, (Field $item "class"), (Field $item "verdict"), $title))
    }
    if ($open.Count -eq 0) {
        $conclusion = "Queue finished. Every item is COMPLETED or SKIPPED."
    } else {
        $conclusion = "Queue is not finished. Open items: " + ($open -join ", ")
    }
    $template = Read-Utf8 (Join-Path $script:InstallRoot ".ai-review\templates\queue-summary.md")
    $filled = Fill-Template $template @{
        queue_id = $Id
        queue_status = (Field $queue "status")
        rule_version = "1.0.0"
        extension_version = "1.0.0"
        rows = ($rows -join "`n")
        conclusion = $conclusion
    }
    Write-Utf8 (Join-Path (Get-QueueDir $Id) "summary.md") $filled
    Update-QueueRollup $Id
    Write-Output "SUMMARY $Id"
    Write-Output $conclusion
}

function Link-MawsTask([string]$Id, [string]$QItem, [string]$TaskDir) {
    $item = Read-Item $Id $QItem
    if ((Field $item "class") -eq "S") { throw "CLASS S must not link a QA task directory" }
    $full = $TaskDir
    if (-not [System.IO.Path]::IsPathRooted($full)) { $full = Join-Path $script:DataRoot $TaskDir }
    $full = [System.IO.Path]::GetFullPath($full)
    $tasksRoot = [System.IO.Path]::GetFullPath((Join-Path $script:DataRoot ".ai-review\tasks"))
    $prefix = $tasksRoot
    if (-not $prefix.EndsWith("\")) { $prefix = $prefix + "\" }
    if (-not $full.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "MAWS task directory is outside .ai-review/tasks"
    }
    $taskName = Split-Path $full -Leaf
    if ($taskName -notmatch '^TASK-\d+$') { throw "not a MAWS task directory" }
    $queue = Read-Queue $Id
    if ((List-Field $queue "protected_tasks") -contains $taskName) {
        throw "refusing to link a task that existed before this queue: $taskName"
    }
    foreach ($other in (Get-Items $Id)) {
        if ((Field $other "id") -ne $QItem -and (Field $other "maws_task_dir") -match [regex]::Escape($taskName)) {
            throw "task is already linked: $taskName"
        }
    }
    $statePath = Join-Path $full "task-state.yaml"
    if (-not (Test-Path $statePath)) { throw "task-state.yaml missing" }
    $script:ReadTitle = ""
    $flags = Read-TaskFlags $statePath
    if ($script:ReadTitle -ne (Field $item "title")) { throw "task title does not match the queue item" }
    if ($flags -notcontains "CREATED") { throw "task is not CREATED" }
    foreach ($flag in $flags) {
        if ($flag -ne "CREATED") { throw "task is not CREATED" }
    }
    $relative = ".ai-review/tasks/$taskName"
    $item["maws_task_dir"] = $relative
    Save-Item $Id $item
    Add-History $Id $QItem "link $relative"
    Write-Output "LINKED $QItem $relative"
}

function Retry-Item([string]$Id, [string]$QItem) {
    if (-not $Reason.Trim()) { throw "retry requires a reason" }
    $item = Read-Item $Id $QItem
    if ((Field $item "status") -ne "FAILED") { throw "retry is only for FAILED items" }
    $attemptDir = Join-Path (Get-ItemDir $Id $QItem) "failures"
    if (-not (Test-Path $attemptDir)) { New-Item -ItemType Directory -Force -Path $attemptDir | Out-Null }
    $source = Join-Path (Get-ItemDir $Id $QItem) "failure.md"
    if (Test-Path $source) {
        $n = @(Get-ChildItem -Path $attemptDir -Filter "attempt-*.md" -ErrorAction SilentlyContinue).Count + 1
        Copy-Item $source (Join-Path $attemptDir ("attempt-{0:D2}.md" -f $n))
    }
    $item["status"] = "PENDING"
    Save-Item $Id $item
    Add-History $Id $QItem "retry $($Reason.Trim())"
    Sync-AutoBlocks $Id
    Update-QueueRollup $Id
    Write-Output "RETRY $QItem"
}

function Rerun-Item([string]$Id, [string]$QItem) {
    if (-not $Reason.Trim()) { throw "rerun requires a regression reason" }
    $item = Read-Item $Id $QItem
    if ((Field $item "status") -ne "COMPLETED") { throw "rerun is only for COMPLETED items" }
    $report = Join-Path (Get-ItemDir $Id $QItem) "report.md"
    if (Test-Path $report) {
        Copy-Item $report (Join-Path (Get-ItemDir $Id $QItem) ("report-previous-" + (Get-Date).ToString("yyyyMMddHHmmss") + ".md")) -Force
    }
    $item["status"] = "PENDING"
    $item["regression_reason"] = $Reason.Trim()
    $item["verdict"] = ""
    $item["quality_gate"] = ""
    $item["definition_of_done"] = ""
    $item["tests"] = ""
    Save-Item $Id $item
    Add-History $Id $QItem "rerun $($Reason.Trim())"
    Update-QueueRollup $Id
    Write-Output "RERUN $QItem"
}

function Invoke-SelfTest {
    $failures = 0
    function Check([bool]$Ok, [string]$Name) {
        if ($Ok) { Write-Output "PASS $Name" } else { Write-Output "FAIL $Name"; $script:selfFailures++ }
    }
    $script:selfFailures = 0
    $temp = Join-Path $env:TEMP ("tq-self-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $temp | Out-Null
    if (-not $temp.StartsWith($env:TEMP)) { throw "self-test root escaped TEMP" }
    $script:DataRoot = $temp
    $script:GitRoot = $temp
    $taskDir = Join-Path $temp ".ai-review\tasks\TASK-006"
    New-Item -ItemType Directory -Force -Path $taskDir | Out-Null
    $protectedState = Join-Path $taskDir "task-state.yaml"
    Write-Utf8 $protectedState "status: IN_REVIEW`ntitle: `"foreign`"`n"
    $protectedHash = (Get-FileHash -Algorithm SHA256 $protectedState).Hash
    $source = Join-Path $temp "request.md"
    Write-Utf8 $source "first list`n"
    $id = New-Queue
    Check ((Read-Queue $id).protected_tasks -contains "TASK-006") "init snapshots existing tasks"
    $req = Join-Path $temp "one.md"
    Write-Utf8 $req "do the first thing`n"
    $script:RequestFile = $req
    $a = Add-QueueItem $id "Alpha" ""
    $threw = $false
    try { Add-QueueItem $id "Bad" "QITEM-099" } catch { $threw = $true }
    Check $threw "unknown dependency is rejected"
    $b = Add-QueueItem $id "Beta" ""
    $c = Add-QueueItem $id "Gamma" $b
    $d = Add-QueueItem $id "Delta" ""
    Check ((Field (Read-Item $id $c) "order") -eq "3") "items keep insertion order"
    Seal-Queue $id | Out-Null
    $threw = $false
    try { Add-QueueItem $id "After" "" } catch { $threw = $true }
    Check $threw "sealed queue rejects new items"
    $decision = Get-Decision $id
    Check ($decision.action -eq "START" -and $decision.item -eq $a) "next starts the first item"
    $script:Class = "M"
    $threw = $false
    try { Set-Classification $id $a "release" } catch { $threw = $true }
    Check $threw "class M cannot use the release profile"
    $script:Class = "S"
    $threw = $false
    try { Set-Classification $id $a "release" } catch { $threw = $true }
    Check $threw "class S cannot use the release profile"
    $script:IncludeOptional = @("claude")
    $threw = $false
    try { Set-Classification $id $a "text_css_small_ui" } catch { $threw = $true }
    Check $threw "text profile rejects an optional agent it does not list"
    $script:IncludeOptional = @()
    $script:Class = ""
    $script:Mode = "REVIEW_ONLY"
    $script:TouchesSource = "true"
    Set-Classification $id $a "text_css_small_ui" | Out-Null
    Check ((List-Field (Read-Item $id $a) "agents") -contains "cursor" -and -not ((List-Field (Read-Item $id $a) "agents") -contains "codex")) "text profile assigns only Cursor"
    $threw = $false
    try { Set-ItemStatus $id $a "COMPLETED" } catch { $threw = $true }
    Check ($threw -and (Field (Read-Item $id $a) "status") -eq "PENDING") "COMPLETED is refused before the item starts"
    Set-ItemStatus $id $a "IN_PROGRESS" | Out-Null
    $script:TouchesSource = "true"
    $script:Class = ""
    Set-Classification $id $b "text_css_small_ui" | Out-Null
    $threw = $false
    try { Set-ItemStatus $id $b "IN_PROGRESS" } catch { $threw = $true }
    Check $threw "a second item cannot start while one is active"
    $threw = $false
    try { Set-ItemStatus $id $a "COMPLETED" } catch { $threw = $true }
    Check ($threw -and (Field (Read-Item $id $a) "status") -eq "IN_PROGRESS") "COMPLETED is refused without gates"
    Write-Utf8 (Join-Path (Get-ItemDir $id $a) "gates.yaml") "quality_gate: `"fail`"`ndefinition_of_done: `"pass`"`nvalidate_maws: `"not_applicable`"`n"
    $threw = $false
    try { Set-ItemStatus $id $a "COMPLETED" } catch { $threw = $true }
    Check $threw "COMPLETED is refused when the quality gate is not pass"
    Write-Utf8 (Join-Path (Get-ItemDir $id $a) "gates.yaml") "quality_gate: `"pass`"`ndefinition_of_done: `"pass`"`nvalidate_maws: `"not_applicable`"`n"
    Write-Utf8 (Join-Path (Get-ItemDir $id $a) "acceptance.md") "# Acceptance`n`n- done`n"
    $script:Verdict = "GO"
    $script:Tests = "PASS"
    $script:Changes = "none"
    $script:AcceptanceResult = "met"
    $script:Remaining = "none"
    $script:TestReason = ""
    Write-ItemReport $id $a | Out-Null
    Set-ItemStatus $id $a "COMPLETED" | Out-Null
    Check ((Field (Read-Item $id $a) "status") -eq "COMPLETED") "CLASS S completes only after the gate passes"
    $decision = Get-Decision $id
    Check ($decision.action -eq "START" -and $decision.item -eq $b) "completed item is not selected again"
    Set-ItemStatus $id $b "IN_PROGRESS" | Out-Null
    $script:Reason = "broken"
    $script:Evidence = "log shows the failure"
    Set-ItemStatus $id $b "FAILED" | Out-Null
    Check ((Field (Read-Item $id $c) "status") -eq "BLOCKED") "dependent item becomes BLOCKED"
    Check ((Field (Read-Item $id $d) "status") -eq "PENDING") "independent item stays PENDING"
    $decision = Get-Decision $id
    Check ($decision.action -eq "STOP_FAILED" -and $decision.item -eq $b) "failure stops the queue when continue_independent is false"
    $summaryBefore = ""
    Write-Summary $id | Out-Null
    $summaryText = Read-Utf8 (Join-Path (Get-QueueDir $id) "summary.md")
    Check ($summaryText -match "not finished" -and $summaryText -notmatch "Every item is COMPLETED") "summary does not claim success after a failure"
    $script:Class = "M"
    $script:TouchesSource = "false"
    $script:IncludeOptional = @()
    Set-Classification $id $d "ui_ux" | Out-Null
    $threw = $false
    try { Link-MawsTask $id $d ".ai-review/tasks/TASK-006" } catch { $threw = $true }
    $afterHash = (Get-FileHash -Algorithm SHA256 $protectedState).Hash
    Check ($threw -and $afterHash -eq $protectedHash) "existing task cannot be linked or rewritten"
    $fresh = Join-Path $temp ".ai-review\tasks\TASK-009"
    New-Item -ItemType Directory -Force -Path $fresh | Out-Null
    $freshState = Join-Path $fresh "task-state.yaml"
    Write-Utf8 $freshState "state: CREATED`ntitle: `"Delta`"`n"
    $freshHash = (Get-FileHash -Algorithm SHA256 $freshState).Hash
    Link-MawsTask $id $d ".ai-review/tasks/TASK-009" | Out-Null
    Check ((Get-FileHash -Algorithm SHA256 $freshState).Hash -eq $freshHash) "link does not modify task-state.yaml"
    $script:Phase = "REQUIREMENT_ANALYSIS"
    $script:Summary = "scope recorded"
    $script:EvidenceNote = "requirement.md"
    Write-Checkpoint $id $c | Out-Null
    $context = Read-Utf8 (Join-Path (Get-ItemDir $id $c) "context.yaml")
    Check ($context.Contains("previous task transcripts")) "checkpoint names the excluded history"
    Check ($context.Contains("items/$b/report.md")) "checkpoint keeps the dependency report path"
    Check (-not $context.Contains("items/$a/report.md")) "checkpoint context excludes unrelated item reports"
    $script:Reason = ""
    $threw = $false
    try { Rerun-Item $id $a } catch { $threw = $true }
    Check ($threw -and (Field (Read-Item $id $a) "status") -eq "COMPLETED") "rerun without a regression reason is refused"

    $id2 = $null
    $script:ContinueIndependent = $true
    $id2 = New-Queue
    $script:ContinueIndependent = $false
    $p = Add-QueueItem $id2 "One" ""
    $q = Add-QueueItem $id2 "Two" ""
    $r = Add-QueueItem $id2 "Three" $p
    Seal-Queue $id2 | Out-Null
    $script:Class = ""
    $script:IncludeOptional = @()
    $script:TouchesSource = "false"
    Set-Classification $id2 $p "text_css_small_ui" | Out-Null
    Set-ItemStatus $id2 $p "IN_PROGRESS" | Out-Null
    $script:Reason = "no"
    $script:Evidence = "evidence"
    Set-ItemStatus $id2 $p "FAILED" | Out-Null
    $decision = Get-Decision $id2
    Check ($decision.action -eq "START" -and $decision.item -eq $q) "independent item can start after a failure when configured"
    Check ((Field (Read-Item $id2 $r) "status") -eq "BLOCKED") "a dependent stays blocked when continue_independent is true"

    $stub = Join-Path $temp "validator-stub.ps1"
    Write-Utf8 $stub "param([string]`$TaskDir)`nif (Test-Path (Join-Path `$TaskDir 'FAIL')) { exit 1 }`nexit 0`n"
    $classM = Join-Path $temp ".ai-review\tasks\TASK-100"
    New-Item -ItemType Directory -Force -Path $classM | Out-Null
    Write-Utf8 (Join-Path $classM "task-state.yaml") "state: CREATED`ntitle: `"Two`"`n"
    $script:ValidatorOverride = $stub
    $script:TouchesSource = "false"
    $script:Class = "M"
    Set-Classification $id2 $q "ui_ux" | Out-Null
    Check ((List-Field (Read-Item $id2 $q) "agents") -contains "codex" -and -not ((List-Field (Read-Item $id2 $q) "agents") -contains "claude")) "ui profile does not call every agent"
    Set-ItemStatus $id2 $q "IN_PROGRESS" | Out-Null
    Link-MawsTask $id2 $q ".ai-review/tasks/TASK-100" | Out-Null
    Write-Utf8 (Join-Path (Get-ItemDir $id2 $q) "gates.yaml") "quality_gate: `"pass`"`ndefinition_of_done: `"pass`"`nvalidate_maws: `"pass`"`n"
    Write-Utf8 (Join-Path (Get-ItemDir $id2 $q) "acceptance.md") "# Acceptance`n`n- done`n"
    $script:Verdict = "GO"
    $script:Tests = "PASS"
    $script:Changes = "none"
    $script:AcceptanceResult = "met"
    $script:Remaining = "none"
    Write-ItemReport $id2 $q | Out-Null
    Write-Utf8 (Join-Path $classM "FAIL") "x`n"
    $threw = $false
    try { Set-ItemStatus $id2 $q "COMPLETED" } catch { $threw = $true }
    Check ($threw -and (Field (Read-Item $id2 $q) "status") -eq "IN_PROGRESS") "validator failure refuses COMPLETED"
    Remove-Item (Join-Path $classM "FAIL")
    Set-ItemStatus $id2 $q "COMPLETED" | Out-Null
    Check ((Field (Read-Item $id2 $q) "status") -eq "COMPLETED") "validator success allows COMPLETED"

    $gitRepo = Join-Path $env:TEMP ("tq-git-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $gitRepo | Out-Null
    if (-not $gitRepo.StartsWith($env:TEMP)) { throw "git self-test root escaped TEMP" }
    & git -C $gitRepo init -q
    & git -C $gitRepo -c user.email=queue@example.com -c user.name=queue commit --allow-empty -m init -q
    [System.IO.File]::WriteAllText((Join-Path $gitRepo "file.txt"), "one`n", $script:Utf8)
    & git -C $gitRepo add -- file.txt
    & git -C $gitRepo -c user.email=queue@example.com -c user.name=queue commit -m add -q
    [System.IO.File]::WriteAllText((Join-Path $gitRepo "file.txt"), "two`n", $script:Utf8)
    [System.IO.File]::WriteAllText((Join-Path $gitRepo "secret.txt"), "secret-body`n", $script:Utf8)
    $script:GitRoot = $gitRepo
    $scope = Join-Path $temp "scope.txt"
    Write-Utf8 $scope "file.txt`nsecret.txt`n"
    $script:ScopeFile = $scope
    Set-ScopePaths $id2 $q | Out-Null
    $threw = $false
    try { Invoke-ReadOnlyGit $gitRepo "commit" @("-m", "nope") } catch { $threw = $true }
    Check $threw "git commit is rejected by the queue git wrapper"
    $queueNow = Read-Queue $id2
    $queueNow["current_item"] = $q
    Save-Queue $queueNow
    Save-ItemDiff $id2 $q | Out-Null
    $patch = Read-Utf8 (Join-Path (Get-ItemDir $id2 $q) "diff.patch")
    Check ($patch.Contains("+two") -and $patch.Contains("secret-body") -eq $false -and $patch.Contains("untracked-scope")) "saved diff is limited to scope and does not copy untracked contents"
    $badScope = Join-Path $temp "bad-scope.txt"
    Write-Utf8 $badScope "..\outside.txt`n"
    $script:ScopeFile = $badScope
    $threw = $false
    try { Set-ScopePaths $id2 $q } catch { $threw = $true }
    Check $threw "scope paths cannot escape the repo"

    $real = Join-Path $PSScriptRoot "validate-maws.ps1"
    if (Test-Path $real) {
        $good = Join-Path $temp ".ai-review\tasks\TASK-101"
        New-Item -ItemType Directory -Force -Path $good | Out-Null
        Write-Utf8 (Join-Path $good "task-state.yaml") "id: TASK-101`nstate: COMPLETED`nmax_review_rounds: 3`n"
        Write-Utf8 (Join-Path $good "acceptance-criteria.md") "# Acceptance`n`n- [x] done`n"
        Write-Utf8 (Join-Path $good "final-report.md") "# Report`n`nExecutive Summary`n`nRelease Readiness`n`nAcceptance Criteria`n"
        & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $real -TaskDir $good
        Check ($LASTEXITCODE -eq 0) "real validate-maws accepts a complete task fixture"
        $bad = Join-Path $temp ".ai-review\tasks\TASK-102"
        New-Item -ItemType Directory -Force -Path $bad | Out-Null
        Write-Utf8 (Join-Path $bad "task-state.yaml") "id: TASK-102`nstate: COMPLETED`nmax_review_rounds: 3`n"
        Write-Utf8 (Join-Path $bad "codex-review-round-04.md") "round`n"
        & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $real -TaskDir $bad
        Check ($LASTEXITCODE -ne 0) "real validate-maws rejects a round past the cap"
    } else {
        Check $true "real validate-maws is not beside this script; stub coverage used"
    }

    Remove-Item -Recurse -Force $temp -ErrorAction SilentlyContinue
    Remove-Item -Recurse -Force $gitRepo -ErrorAction SilentlyContinue
    if ($script:selfFailures -gt 0) {
        Write-Output "TASK_QUEUE_SELFTEST_FAIL $($script:selfFailures)"
        $script:selfTestCode = 1
        return
    }
    Write-Output "TASK_QUEUE_SELFTEST_OK"
    $script:selfTestCode = 0
}

if ($SelfTest) {
    Invoke-SelfTest
    exit $script:selfTestCode
}

try {
    switch ($Action) {
        "init" { New-Queue }
        "add-item" { Add-QueueItem (Resolve-Queue $QueueId) $Title $DependsOn }
        "seal" { Seal-Queue (Resolve-Queue $QueueId) }
        "status" { Show-Status (Resolve-Queue $QueueId) }
        "next" { Show-Next (Resolve-Queue $QueueId) }
        "resume" { Show-Resume }
        "classify" { Set-Classification (Resolve-Queue $QueueId) $ItemId $Profile }
        "set-status" { Set-ItemStatus (Resolve-Queue $QueueId) $ItemId $Status }
        "checkpoint" { Write-Checkpoint (Resolve-Queue $QueueId) $ItemId }
        "git-preflight" { Save-Preflight (Resolve-Queue $QueueId) $ItemId }
        "save-diff" { Save-ItemDiff (Resolve-Queue $QueueId) $ItemId }
        "set-scope" { Set-ScopePaths (Resolve-Queue $QueueId) $ItemId }
        "check-path" {
            Test-ScopePath (Resolve-Queue $QueueId) $ItemId $Path
            exit $script:pathCode
        }
        "link-task" { Link-MawsTask (Resolve-Queue $QueueId) $ItemId $MawsTaskDir }
        "report" { Write-ItemReport (Resolve-Queue $QueueId) $ItemId }
        "summary" { Write-Summary (Resolve-Queue $QueueId) }
        "retry" { Retry-Item (Resolve-Queue $QueueId) $ItemId }
        "rerun" { Rerun-Item (Resolve-Queue $QueueId) $ItemId }
        default { throw "Action is required. Use init, add-item, seal, status, next, resume, classify, set-status, checkpoint, git-preflight, save-diff, set-scope, check-path, link-task, report, summary, retry, or rerun." }
    }
} catch {
    Write-Output ("ERROR " + $_.Exception.Message)
    exit 1
}
exit 0
