#Requires -Version 5.1
<#
.SYNOPSIS
    把 wise-eda 技能安装到各 Agent 平台。

.EXAMPLE
    .\install.ps1 -Target doubao
    .\install.ps1 -Target claude
    .\install.ps1 -Target project -ProjectPath "D:\my-board"
    .\install.ps1 -Target all
#>
param(
    [ValidateSet('doubao', 'claude', 'project', 'all')]
    [string]$Target = 'doubao',
    [string]$ProjectPath = '',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$src = $PSScriptRoot
$skillName = 'wise-eda'

function Copy-Skill([string]$dest, [string]$label) {
    if ((Test-Path $dest) -and -not $Force) {
        $existing = Join-Path $dest 'SKILL.md'
        if (Test-Path $existing) {
            Write-Host "  [跳过] $label 已存在：$dest（加 -Force 覆盖）" -ForegroundColor Yellow
            return
        }
    }
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    Copy-Item -Path (Join-Path $src '*') -Destination $dest -Recurse -Force
    $n = (Get-ChildItem $dest -Recurse -File).Count
    Write-Host "  [完成] $label -> $dest（$n 个文件）" -ForegroundColor Green
}

Write-Host "安装 wise-eda 技能，源目录：$src`n" -ForegroundColor Cyan

if (-not (Test-Path (Join-Path $src 'SKILL.md'))) {
    throw "当前目录没有 SKILL.md，请在技能根目录运行本脚本。"
}

$targets = @()
if ($Target -eq 'all') { $targets = @('doubao', 'claude', 'project') } else { $targets = @($Target) }

foreach ($t in $targets) {
    switch ($t) {
        'doubao' {
            $base = Join-Path $env:LOCALAPPDATA 'DoubaoWork\User Data\Default\.doubaowork\agent_mode\workspace\.user_skills'
            if (-not (Test-Path (Split-Path $base -Parent))) {
                Write-Host "  [跳过] 没找到豆包工作目录：$base" -ForegroundColor Yellow
                continue
            }
            Copy-Skill (Join-Path $base $skillName) '豆包 / Doubao Work'
        }
        'claude' {
            $base = Join-Path $HOME '.claude\skills'
            Copy-Skill (Join-Path $base $skillName) 'Claude Code（用户级）'
        }
        'project' {
            if ([string]::IsNullOrWhiteSpace($ProjectPath)) {
                Write-Host "  [跳过] project 目标需要 -ProjectPath" -ForegroundColor Yellow
                continue
            }
            if (-not (Test-Path $ProjectPath)) {
                Write-Host "  [跳过] 项目路径不存在：$ProjectPath" -ForegroundColor Yellow
                continue
            }
            Copy-Skill (Join-Path $ProjectPath ".trae\skills\$skillName") 'Trae（项目级）'

            $agentsMd = Join-Path $ProjectPath 'AGENTS.md'
            if (Test-Path $agentsMd) {
                Write-Host "  [保留] 项目已有 AGENTS.md，未覆盖。请手动加入一行：" -ForegroundColor Yellow
                Write-Host "        硬件设计任务请先读 .trae/skills/$skillName/SKILL.md" -ForegroundColor DarkGray
            }
            else {
                Copy-Item (Join-Path $src 'AGENTS.md') $agentsMd -Force
                Write-Host "  [完成] 项目根写入 AGENTS.md" -ForegroundColor Green
            }
        }
    }
}

Write-Host "`n提示：豆包的技能列表在开会话时读取，装完请新开一轮对话。" -ForegroundColor Cyan
Write-Host "自检：" -ForegroundColor Cyan
Write-Host "  python scripts/netcheck.py <netlist.csv>" -ForegroundColor DarkGray
Write-Host "  python scripts/bomcheck.py <bom.csv> --boards 5 --smt standard" -ForegroundColor DarkGray
