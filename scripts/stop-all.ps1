# 释放本项目占用的端口（8080 Java / 8000 Python Agent / 5173 Vite）
#
# 用法：
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\stop-all.ps1           # 只会列出占用者，不动手
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\stop-all.ps1 -Kill     # 真正结束占用进程
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\stop-all.ps1 -Kill -Ports 8080
#
# 说明：结束的是监听该端口的进程本身，以及它的父进程（通常是 mvn / npm / python 包装进程），
#       避免出现"端口空了但 mvn 还在重试启动"的假象。

param(
    [int[]]$Ports = @(8080, 8000, 5173),
    [switch]$Kill
)

$ErrorActionPreference = "SilentlyContinue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Show-Owner($port) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen
    if (-not $conns) {
        Write-Host ("  {0,-5} 空闲" -f $port) -ForegroundColor DarkGray
        return @()
    }
    $pids = @()
    foreach ($conn in $conns) {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)"
        if (-not $proc) { continue }
        $pids += [int]$proc.ProcessId
        $cmd = ($proc.CommandLine -replace '\s+', ' ')
        if ($cmd.Length -gt 110) { $cmd = $cmd.Substring(0, 110) + "…" }
        Write-Host ("  {0,-5} PID={1,-7} {2}" -f $port, $proc.ProcessId, $proc.Name) -ForegroundColor Yellow
        Write-Host ("        {0}" -f $cmd) -ForegroundColor DarkGray
    }
    return $pids
}

Write-Host "`n=== 端口占用检查 ===" -ForegroundColor Cyan
$targets = @{}
foreach ($port in $Ports) {
    foreach ($procId in (Show-Owner $port)) {
        if (-not $targets.ContainsKey($procId)) { $targets[$procId] = $port }
    }
}

if ($targets.Count -eq 0) {
    Write-Host "`n所有端口都空闲，无需处理。`n" -ForegroundColor Green
    exit 0
}

if (-not $Kill) {
    Write-Host "`n以上进程仍占用端口。加 -Kill 参数才会真正结束它们：" -ForegroundColor Yellow
    Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File .\stop-all.ps1 -Kill`n"
    exit 0
}

Write-Host "`n=== 开始结束进程 ===" -ForegroundColor Cyan
foreach ($procId in $targets.Keys) {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$procId"
    $name = if ($proc) { $proc.Name } else { "?" }
    $parent = if ($proc) { $proc.ParentProcessId } else { 0 }
    Stop-Process -Id $procId -Force
    Write-Host ("  已结束 PID={0} ({1})，原占用端口 {2}" -f $procId, $name, $targets[$procId]) -ForegroundColor Green
    # 父进程通常是 mvn.cmd / npm.cmd / powershell 包装壳，一起收掉避免"卡住重试"
    if ($parent -and $parent -ne 0) {
        $pproc = Get-CimInstance Win32_Process -Filter "ProcessId=$parent"
        if ($pproc -and $pproc.Name -match '^(cmd|mvn|java|node|python|powershell|pwsh)') {
            Stop-Process -Id $parent -Force
            Write-Host ("  已结束父进程 PID={0} ({1})" -f $parent, $pproc.Name) -ForegroundColor DarkGray
        }
    }
}

Start-Sleep -Seconds 2
Write-Host "`n=== 复检 ===" -ForegroundColor Cyan
$still = 0
foreach ($port in $Ports) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen) {
        Write-Host ("  {0,-5} 仍被占用" -f $port) -ForegroundColor Red
        $still++
    } else {
        Write-Host ("  {0,-5} 已释放" -f $port) -ForegroundColor Green
    }
}
Write-Host ""
if ($still -gt 0) { exit 1 }
