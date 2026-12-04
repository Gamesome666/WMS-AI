# 一键启动三端（每个进程独立窗口）
param(
    [switch]$SkipJava,
    [switch]$SkipAgent,
    [switch]$SkipVue
)

$root = Split-Path -Parent $PSScriptRoot

if (-not $SkipJava) {
    # JDK 自动探测：优先 JAVA_HOME，其次 C:\Program Files\Java\jdk-*（挑版本号最大的，21+ 均可跑）
    $jdk = $env:JAVA_HOME
    if (-not $jdk -or -not (Test-Path (Join-Path $jdk "bin\javac.exe"))) {
        $found = Get-ChildItem "C:\Program Files\Java" -Directory -Filter "jdk-*" -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending |
            Where-Object { Test-Path (Join-Path $_.FullName "bin\javac.exe") } |
            Select-Object -First 1
        if ($found) { $jdk = $found.FullName }
    }

    if (-not $jdk) {
        Write-Warning "未找到可用 JDK（需 21+）。请设置 `$env:JAVA_HOME，或安装到 C:\Program Files\Java\jdk-*，或用 -SkipJava 单独启动。"
    }
    else {
        Write-Host "[1/3] JDK: $jdk"
        Start-Process powershell -ArgumentList @(
            "-NoExit", "-Command",
            "`$env:JAVA_HOME='$jdk'; `$env:PATH=`"$jdk\bin;`$env:PATH`"; Set-Location '$root\springboot'; mvn -B -DskipTests spring-boot:run"
        ) -WindowStyle Normal
        Write-Host "[1/3] Java 后端启动中 → http://127.0.0.1:8080" -ForegroundColor Cyan
    }
}

if (-not $SkipAgent) {
    $py = Join-Path $root "fastapi\.venv\Scripts\python.exe"
    if (Test-Path $py) {
        Start-Process powershell -ArgumentList @(
            "-NoExit", "-Command", "Set-Location '$root\fastapi'; & '$py' run.py"
        ) -WindowStyle Normal
        Write-Host "[2/3] Agent 服务启动中 → http://127.0.0.1:8000" -ForegroundColor Cyan
    }
    else {
        Write-Warning "未找到 fastapi\.venv，请先执行: python -m venv .venv 并安装 requirements"
    }
}

if (-not $SkipVue) {
    Start-Process powershell -ArgumentList @(
        "-NoExit", "-Command", "Set-Location '$root\vue'; npm run dev"
    ) -WindowStyle Normal
    Write-Host "[3/3] 前端启动中 → http://127.0.0.1:5173" -ForegroundColor Cyan
}

Write-Host "`n提示：Java 首次启动约 10-20s，前端约 3-5s。查看窗口日志确认无报错。" -ForegroundColor Yellow
