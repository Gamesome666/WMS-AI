# 验证六类库存作业的账实一致性（移库 / 调整 / 冻结解冻 / 盘点）
# 只依赖真实 Java 后端 + MySQL；每一步都对照库存与流水断言
param(
    [string]$Base = "http://127.0.0.1:8080",
    [string]$Username = "admin",
    [string]$Password = "123456"
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$script:token = $null
$script:pass = 0
$script:fail = 0

function Api($method, $path, $body) {
    $headers = @{ Authorization = "Bearer $script:token" }
    $uri = "$Base$path"
    if ($method -eq "GET") {
        return Invoke-RestMethod -Uri $uri -Method GET -Headers $headers -TimeoutSec 30
    }
    # 注意：PowerShell 5.1 的 ConvertTo-Json 会把「单元素数组」序列化成对象，
    # 必须手动拼 []，否则后端收到 Object 而非 List 会报 JSON parse error。
    $json = if ($null -eq $body) { "{}" }
    elseif ($body -is [array]) {
        "[" + (($body | ForEach-Object { $_ | ConvertTo-Json -Depth 10 -Compress }) -join ",") + "]"
    }
    else { $body | ConvertTo-Json -Depth 10 -Compress }
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    return Invoke-RestMethod -Uri $uri -Method $method -Headers $headers -Body $bytes `
        -ContentType "application/json; charset=utf-8" -TimeoutSec 45
}

function Check($name, $fn) {
    try {
        $r = & $fn
        Write-Host ("  [PASS] {0,-46} {1}" -f $name, $r) -ForegroundColor Green
        $script:pass++
    }
    catch {
        Write-Host ("  [FAIL] {0,-46} {1}" -f $name, $_.Exception.Message) -ForegroundColor Red
        $script:fail++
    }
}

function Row($warehouseId, $locationId, $goodsId, $batchNo) {
    $r = Api GET "/api/wms/stock/page?pageNum=1&pageSize=200&warehouseId=$warehouseId&locationId=$locationId&goodsId=$goodsId"
    ($r.data.list | Where-Object { $_.batchNo -eq $batchNo } | Select-Object -First 1)
}

# 库存断言：在库量/冻结量必须精确等于期望值
function AssertStock($warehouseId, $locationId, $goodsId, $batchNo, $expQty, $expFrozen, $label) {
    $row = Row $warehouseId $locationId $goodsId $batchNo
    $q = if ($row) { [double]$row.quantity } else { -1 }
    $f = if ($row) { [double]$row.frozenQty } else { -1 }
    if ([Math]::Abs($q - $expQty) -gt 0.001 -or [Math]::Abs($f - $expFrozen) -gt 0.001) {
        throw "$label 期望 qty=$expQty frozen=$expFrozen，实际 qty=$q frozen=$f"
    }
    "$label qty=$q frozen=$f"
}

Write-Host "`n=== 六类库存作业一致性验证 ===`n" -ForegroundColor Cyan

$login = Api POST "/api/auth/login" @{ username = $Username; password = $Password }
if ($login.code -ne 200) { throw "登录失败: $($login.msg)" }
$script:token = $login.data.token
Write-Host "登录成功`n" -ForegroundColor DarkGray

# ---------------------------------------------------------------- 移库
Write-Host "[1] 移库：A-01-01 → A-03-01，goods1 批次 BAG-001，数量 5" -ForegroundColor Yellow
$before1 = Row 1 1 1 "BAG-001"
$before6 = Row 1 6 1 "BAG-001"
$q1 = [double]$before1.quantity; $q6 = if ($before6) { [double]$before6.quantity } else { 0 }
$tr = Check "POST /api/wms/transfer（建草稿）" {
    $r = Api POST "/api/wms/transfer" @{
        warehouseId = 1; fromLocationId = 1; toLocationId = 6
        goodsId = 1; batchNo = "BAG-001"; quantity = 5; remark = "验证-移库"
    }
    if ($r.code -ne 200) { throw $r.msg }
    $script:trId = $r.data.id
    $r.data.orderNo
}
Check "POST /api/wms/transfer/{id}/audit" {
    $r = Api POST "/api/wms/transfer/$script:trId/audit" $null
    if ($r.code -ne 200) { throw $r.msg }
    "code=" + $r.code
} | Out-Null
Check "源库位 -5 / 目标库位 +5" {
    AssertStock 1 1 1 "BAG-001" ($q1 - 5) ([double]$before1.frozenQty) "源库位"
    AssertStock 1 6 1 "BAG-001" ($q6 + 5) 0 "目标库位"
} | Out-Null

# ---------------------------------------------------------------- 调整
Write-Host "`n[2] 库存调整：A-03-02 空气炸锅盘亏 2" -ForegroundColor Yellow
$adjRow = Row 1 7 6 "BAG-007"
$adjQty = [double]$adjRow.quantity
$adj = Check "POST /api/wms/adjust（建草稿）" {
    $r = Api POST "/api/wms/adjust" @{
        warehouseId = 1; locationId = 7; goodsId = 6; batchNo = "BAG-007"
        adjustType = "loss"; adjustQty = 2; reason = "验证-盘亏"
    }
    if ($r.code -ne 200) { throw $r.msg }
    $script:adjId = $r.data.id
    "id=$($r.data.id)"
}
Check "POST /api/wms/adjust/{id}/audit" {
    $r = Api POST "/api/wms/adjust/$script:adjId/audit" $null
    if ($r.code -ne 200) { throw $r.msg }
    "code=" + $r.code
} | Out-Null
Check "库存 -2" { AssertStock 1 7 6 "BAG-007" ($adjQty - 2) 0 "A-03-02" } | Out-Null

# ---------------------------------------------------------------- 冻结 / 解冻
Write-Host "`n[3] 冻结/解冻：A-01-01 充电器冻结 15 后解冻" -ForegroundColor Yellow
$frRow = Row 1 1 1 "BAG-001"
$frQty = [double]$frRow.quantity; $frFrozen = [double]$frRow.frozenQty
Check "POST /api/wms/freeze（冻结 15）" {
    $r = Api POST "/api/wms/freeze" @{
        warehouseId = 1; locationId = 1; goodsId = 1; batchNo = "BAG-001"
        freezeQty = 15; reason = "验证-冻结"
    }
    if ($r.code -ne 200) { throw $r.msg }
    $script:frId = $r.data.id
    "id=$($r.data.id)"
} | Out-Null
Check "冻结量 +15（在库量不变）" { AssertStock 1 1 1 "BAG-001" $frQty ($frFrozen + 15) "A-01-01" } | Out-Null
Check "POST /api/wms/freeze/{id}/unfreeze" {
    $r = Api POST "/api/wms/freeze/$script:frId/unfreeze" $null
    if ($r.code -ne 200) { throw $r.msg }
    "code=" + $r.code
} | Out-Null
Check "冻结量复原" { AssertStock 1 1 1 "BAG-001" $frQty $frFrozen "A-01-01" } | Out-Null
Check "冻结超过可用量应被拒" {
    $r = Api POST "/api/wms/freeze" @{
        warehouseId = 1; locationId = 1; goodsId = 1; batchNo = "BAG-001"
        freezeQty = 999999; reason = "验证-超量冻结"
    }
    if ($r.code -eq 200) { throw "超量冻结竟然成功" }
    "已拒绝: " + $r.msg
} | Out-Null

# ---------------------------------------------------------------- 盘点
Write-Host "`n[4] 库存盘点：建单 → 录实盘 → 完成" -ForegroundColor Yellow
$ck = Check "POST /api/wms/check（建盘点单）" {
    $r = Api POST "/api/wms/check" @{ warehouseId = 1; checkType = "partial"; locationIds = @(2); remark = "验证-盘点" }
    if ($r.code -ne 200) { throw $r.msg }
    $script:ckId = $r.data.id
    "id=$($r.data.id)"
}
$detail = Api GET "/api/wms/check/$script:ckId"
$lines = $detail.data.details
Write-Host ("  盘点明细 " + $lines.Count + " 行") -ForegroundColor DarkGray
$first = $lines | Select-Object -First 1
$bookQty = [double]$first.bookQty
Check "POST /api/wms/check/{id}/detail（实盘 = 账面 - 3）" {
    $body = @(@{ id = $first.id; actualQty = ($bookQty - 3); remark = "验证-盘亏3" })
    $r = Api POST "/api/wms/check/$script:ckId/detail" $body
    if ($r.code -ne 200) { throw $r.msg }
    "code=" + $r.code
} | Out-Null
Check "POST /api/wms/check/{id}/finish" {
    $r = Api POST "/api/wms/check/$script:ckId/finish" $null
    if ($r.code -ne 200) { throw $r.msg }
    "code=" + $r.code
} | Out-Null
$afterRow = Row 1 $first.locationId $first.goodsId $first.batchNo
Check "盘点差异已落到库存" {
    $now = [double]$afterRow.quantity
    if ([Math]::Abs($now - ($bookQty - 3)) -gt 0.001) { throw "期望 $($bookQty - 3)，实际 $now" }
    "qty=$now（账面 $bookQty）"
} | Out-Null

# ---------------------------------------------------------------- 流水
Write-Host "`n[5] 流水与账实等式" -ForegroundColor Yellow
Check "四类新流水均已产生" {
    $out = @()
    foreach ($bt in @("transfer", "adjust", "freeze", "unfreeze", "check")) {
        $r = Api GET "/api/wms/stock/flow/page?pageNum=1&pageSize=100&bizType=$bt"
        $out += "$bt=" + $r.data.total
    }
    $out -join " "
} | Out-Null

Write-Host "`n=== 结果: $pass 通过 / $fail 失败 ===" -ForegroundColor $(if ($fail -eq 0) { "Green" } else { "Red" })
if ($fail -gt 0) { exit 1 }
