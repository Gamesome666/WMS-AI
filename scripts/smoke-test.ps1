# 端到端冒烟测试：登录 → 基础查询 → 建单/审核/库存校验 → 看板 → 预警 → AI 健康检查
param(
    [string]$JavaBase = "http://127.0.0.1:8080",
    [string]$AgentBase = "http://127.0.0.1:8000",
    [string]$Username = "admin",
    [string]$Password = "123456",
    [switch]$SkipAgent
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$pass = 0
$fail = 0

function Step($name, [scriptblock]$fn) {
    try {
        $r = & $fn
        Write-Host ("  [PASS] {0,-44} {1}" -f $name, $r) -ForegroundColor Green
        $script:pass++
        return $r
    }
    catch {
        Write-Host ("  [FAIL] {0,-44} {1}" -f $name, $_.Exception.Message) -ForegroundColor Red
        $script:fail++
        return $null
    }
}

function CallApi($method, $path, $body) {
    $headers = @{}
    if ($script:token) { $headers["Authorization"] = "Bearer $script:token" }
    $uri = "$JavaBase$path"
    if ($method -eq "GET") {
        return Invoke-RestMethod -Uri $uri -Method GET -Headers $headers -TimeoutSec 30
    }
    $json = if ($body) { $body | ConvertTo-Json -Depth 8 -Compress } else { "{}" }
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    return Invoke-RestMethod -Uri $uri -Method $method -Headers $headers -Body $bytes `
        -ContentType "application/json; charset=utf-8" -TimeoutSec 60
}

Write-Host "`n=== 智能仓储 WMS 冒烟测试 ===`n" -ForegroundColor Cyan

# ---------- 1. 认证 ----------
Write-Host "[1] 认证与权限" -ForegroundColor Yellow
$login = Step "POST /api/auth/login" { CallApi POST "/api/auth/login" @{ username = $Username; password = $Password } }
if (-not $login -or $login.code -ne 200) { Write-Host "登录失败，终止" -ForegroundColor Red; exit 1 }
$script:token = $login.data.token
Step "GET  /api/auth/info" {
    $r = CallApi GET "/api/auth/info"; "roles=" + ($r.data.roles -join ",")
} | Out-Null
Step "GET  /api/auth/menus" {
    $r = CallApi GET "/api/auth/menus"; ($r.data | Measure-Object).Count.ToString() + " 个一级菜单"
} | Out-Null

# ---------- 2. 基础资料 ----------
Write-Host "`n[2] 基础资料" -ForegroundColor Yellow
Step "GET  /api/wms/warehouse/page" {
    $r = CallApi GET "/api/wms/warehouse/page?pageNum=1&pageSize=10"; "total=" + $r.data.total
} | Out-Null
Step "GET  /api/wms/location/page" {
    $r = CallApi GET "/api/wms/location/page?pageNum=1&pageSize=10"; "total=" + $r.data.total
} | Out-Null
Step "GET  /api/wms/goods/page" {
    $r = CallApi GET "/api/wms/goods/page?pageNum=1&pageSize=10"; "total=" + $r.data.total
} | Out-Null

# ---------- 3. 库存 ----------
Write-Host "`n[3] 库存" -ForegroundColor Yellow
$before = Step "GET  /api/wms/stock/summary" {
    $r = CallApi GET "/api/wms/stock/summary"
    $g = $r.data | Where-Object { $_.goodsId -eq 1 } | Select-Object -First 1
    "goods1 total=" + $g.totalQty + " available=" + $g.availableQty
}
$stockBefore = 0
if ($before) { $stockBefore = ($before -replace '.*total=([\d\.]+).*', '$1') -as [double] }

# ---------- 4. 入库闭环 ----------
Write-Host "`n[4] 入库单据闭环（草稿→提交→审核→库存增加）" -ForegroundColor Yellow
$draft = Step "POST /api/wms/inbound（建草稿）" {
    $body = @{
        warehouseId = 1; supplierId = 1; orderType = "purchase"; remark = "冒烟测试"
        details     = @(@{ goodsId = 1; locationId = 1; batchNo = "SMOKE001"; quantity = 10; price = 89 })
    }
    $r = CallApi POST "/api/wms/inbound" $body
    if ($r.code -ne 200) { throw $r.msg }
    $r.data.id.ToString() + " / " + $r.data.orderNo
}
$inboundId = $null
if ($draft) { $inboundId = [int]($draft -split ' / ')[0] }
Step "POST /api/wms/inbound/{id}/submit" {
    $r = CallApi POST "/api/wms/inbound/$inboundId/submit"; "status=" + $r.code
} | Out-Null
Step "POST /api/wms/inbound/{id}/audit（入库生效）" {
    $r = CallApi POST "/api/wms/inbound/$inboundId/audit"; "code=" + $r.code
} | Out-Null
Step "库存已增加 10（账实一致）" {
    $r = CallApi GET "/api/wms/stock/summary"
    $g = $r.data | Where-Object { $_.goodsId -eq 1 } | Select-Object -First 1
    $after = [double]$g.totalQty
    if ([Math]::Abs($after - $stockBefore - 10) -gt 0.001) {
        throw "期望 $($stockBefore + 10)，实际 $after"
    }
    "before=$stockBefore after=$after"
} | Out-Null

# ---------- 5. 出库超量必须失败 ----------
Write-Host "`n[5] 出库可用量校验（超量应整单拒绝）" -ForegroundColor Yellow
$outDraft = Step "POST /api/wms/outbound（建草稿）" {
    $body = @{
        warehouseId = 1; customerId = 1; orderType = "sale"; remark = "冒烟测试-超量"
        details     = @(@{ goodsId = 1; locationId = 1; batchNo = "BAG-001"; quantity = 999999; price = 149 })
    }
    $r = CallApi POST "/api/wms/outbound" $body
    if ($r.code -ne 200) { throw $r.msg }
    $r.data.id.ToString()
}
Step "POST /api/wms/outbound/{id}/submit" {
    $r = CallApi POST "/api/wms/outbound/$outDraft/submit"; "code=" + $r.code
} | Out-Null
Step "POST /api/wms/outbound/{id}/audit（应返回非 200）" {
    $r = CallApi POST "/api/wms/outbound/$outDraft/audit"
    if ($r.code -eq 200) { throw "超量出库竟然成功，可用量校验失效！" }
    "已拒绝: " + $r.msg
} | Out-Null

# ---------- 6. 看板与预警 ----------
Write-Host "`n[6] 看板与预警" -ForegroundColor Yellow
Step "GET  /api/wms/dashboard/overview" {
    $r = CallApi GET "/api/wms/dashboard/overview"; "stockQty=" + $r.data.stockQty
} | Out-Null
Step "GET  /api/wms/dashboard/trend?days=7" {
    $r = CallApi GET "/api/wms/dashboard/trend?days=7"; ($r.data | Measure-Object).Count.ToString() + " 天"
} | Out-Null
Step "GET  /api/wms/alert/low-stock" {
    $r = CallApi GET "/api/wms/alert/low-stock"; "count=" + ($r.data | Measure-Object).Count
} | Out-Null
Step "GET  /api/wms/alert/expiring?days=30" {
    $r = CallApi GET "/api/wms/alert/expiring?days=30"; "count=" + ($r.data | Measure-Object).Count
} | Out-Null
Step "GET  /api/wms/stock/flow/page" {
    $r = CallApi GET "/api/wms/stock/flow/page?pageNum=1&pageSize=10"; "total=" + $r.data.total
} | Out-Null

# ---------- 7. 退出黑名单 ----------
Write-Host "`n[7] 退出登录与 Token 黑名单" -ForegroundColor Yellow
Step "POST /api/auth/logout" { (CallApi POST "/api/auth/logout" $null).code } | Out-Null
Step "旧 Token 应 401" {
    try {
        $r = Invoke-RestMethod -Uri "$JavaBase/api/auth/info" -Headers @{ Authorization = "Bearer $script:token" } -TimeoutSec 15
        throw "旧 token 仍可用"
    }
    catch {
        $code = $_.Exception.Response.StatusCode.value__
        if ($code -eq 401) { return "401 已失效" }
        throw "未按预期返回 401 (实际 $code)"
    }
} | Out-Null

# ---------- 8. Agent 服务 ----------
if (-not $SkipAgent) {
    Write-Host "`n[8] AI Agent 服务" -ForegroundColor Yellow
    try {
        $h = Invoke-RestMethod -Uri "$AgentBase/health" -TimeoutSec 15
        Write-Host ("  [PASS] {0,-44} {1}" -f "GET  /health", ("status=" + $h.status + " model=" + $h.model)) -ForegroundColor Green
        $script:pass++
    }
    catch {
        Write-Host ("  [FAIL] {0,-44} {1}" -f "GET  /health", $_.Exception.Message) -ForegroundColor Red
        $script:fail++
    }
    try {
        $t = Invoke-RestMethod -Uri "$AgentBase/api/agent/team" -TimeoutSec 15
        Write-Host ("  [PASS] {0,-44} {1}" -f "GET  /api/agent/team", (($t | Measure-Object).Count.ToString() + " 位成员")) -ForegroundColor Green
        $script:pass++
    }
    catch {
        Write-Host ("  [FAIL] {0,-44} {1}" -f "GET  /api/agent/team", $_.Exception.Message) -ForegroundColor Red
        $script:fail++
    }
}

Write-Host "`n=== 结果: $pass 通过 / $fail 失败 ===`n" -ForegroundColor $(if ($fail -eq 0) { "Green" } else { "Red" })
if ($fail -gt 0) { exit 1 }

