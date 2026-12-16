#Requires -Version 5.1
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$skillsRoot = Join-Path $PSScriptRoot 'Skills'
$codexRoot = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$globalRoot = Join-Path $codexRoot 'skills'
$null = New-Item -ItemType Directory -Path $globalRoot -Force
$plan = foreach ($skill in (Get-ChildItem -LiteralPath $skillsRoot -Directory -Filter 'jiyeon-*')) {
    $destination = Join-Path $globalRoot $skill.Name
    if (-not (Test-Path -LiteralPath (Join-Path $skill.FullName 'SKILL.md') -PathType Leaf)) {
        throw "Missing SKILL.md in $($skill.FullName)"
    }
    $prior = Get-Item -LiteralPath $destination -Force -ErrorAction SilentlyContinue
    if ($prior -and ($prior.LinkType -ne 'Junction' -or $prior.Target -notcontains $skill.FullName)) {
        throw "Existing skill is not this junction. No changes made: $destination"
    }
    [pscustomobject]@{ Source = $skill.FullName; Path = $destination; Exists = [bool]$prior }
}
foreach ($item in $plan) {
    if (-not $item.Exists) {
        $null = New-Item -ItemType Junction -Path $item.Path -Target $item.Source
    }
    $src = Get-FileHash -LiteralPath (Join-Path $item.Source 'SKILL.md')
    $dst = Get-FileHash -LiteralPath (Join-Path $item.Path 'SKILL.md')
    if ($src.Hash -ne $dst.Hash) { throw "Link check failed: $($item.Path)" }
    Get-Item -LiteralPath $item.Path | Select-Object Name, LinkType, Target
}
