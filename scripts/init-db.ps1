# 初始化数据库：重建 wms 库并导入演示数据
param(
    [string]$MysqlBin = "C:\Program Files\MySQL\MySQL Server 9.3\bin\mysql.exe",
    [string]$User = "root",
    [string]$Password = "060615"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$sql = Join-Path $root "wms.sql"

if (-not (Test-Path $sql)) { throw "找不到 wms.sql: $sql" }
if (-not (Test-Path $MysqlBin)) { throw "找不到 mysql 客户端: $MysqlBin" }

Write-Host ">> 导入 $sql ..." -ForegroundColor Cyan
Push-Location $root
try {
    & $MysqlBin "-u$User" "-p$Password" --default-character-set=utf8mb4 -e "source wms.sql"
    if ($LASTEXITCODE -ne 0) { throw "导入失败，退出码 $LASTEXITCODE" }
}
finally {
    Pop-Location
}

$check = & $MysqlBin "-u$User" "-p$Password" --default-character-set=utf8mb4 -N -e `
    "select count(*) from information_schema.tables where table_schema='wms';" 2>$null
Write-Host ">> 导入完成，表数量: $check" -ForegroundColor Green
Write-Host ">> 演示账号: admin / keeper / user   密码均为 123456" -ForegroundColor Yellow
