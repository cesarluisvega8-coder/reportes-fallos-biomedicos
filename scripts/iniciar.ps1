# ============================================
# INICIAR SISTEMA - Ejecutar doble clic
# ============================================
# Mata procesos antiguos, inicia servidor y tunnel

$projectDir = "C:\Users\cesar\OneDrive\Desktop\PRACTICAS\PROYECTO REPORTES FALLO"
$venvPython = "$projectDir\venv\Scripts\python.exe"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  SISTEMA DE REPORTE DE FALLAS" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Paso 1: Matar procesos antiguos
Write-Host "[1/4] Limpiando procesos antiguos..." -ForegroundColor Yellow
$oldPythons = Get-Process python -ErrorAction SilentlyContinue
if ($oldPythons) {
    foreach ($p in $oldPythons) {
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "  Procesos de Python anteriores eliminados" -ForegroundColor Gray
}

$oldTunnel = Get-Process cloudflared -ErrorAction SilentlyContinue
if ($oldTunnel) {
    foreach ($p in $oldTunnel) {
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "  Tuneles anteriores eliminados" -ForegroundColor Gray
}

Start-Sleep -Seconds 2

# Paso 2: Verificar puerto libre
$portCheck = netstat -ano | findstr ":8000" | findstr "LISTENING"
if ($portCheck) {
    Write-Host "  ERROR: Puerto 8000 aun ocupado. Reintentando..." -ForegroundColor Red
    taskkill /F /IM python.exe 2>$null
    Start-Sleep -Seconds 3
}

Write-Host "  Puerto 8000 libre" -ForegroundColor Green

# Paso 3: Iniciar servidor
Write-Host "[2/4] Iniciando servidor FastAPI..." -ForegroundColor Yellow
Start-Process -FilePath $venvPython -ArgumentList "run.py" -WorkingDirectory $projectDir -WindowStyle Hidden

Start-Sleep -Seconds 4

$serverCheck = netstat -ano | findstr ":8000" | findstr "LISTENING"
if ($serverCheck) {
    Write-Host "  Servidor iniciado en puerto 8000" -ForegroundColor Green
} else {
    Write-Host "  ERROR: El servidor no se pudo iniciar" -ForegroundColor Red
    Write-Host "  Abre manualmente una terminal y ejecuta:" -ForegroundColor Yellow
    Write-Host "  cd `"$projectDir`"" -ForegroundColor White
    Write-Host "  venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload" -ForegroundColor White
    pause
    exit
}

# Paso 4: Iniciar tunnel
Write-Host "[3/4] Iniciando tunnel de Cloudflare..." -ForegroundColor Yellow
Start-Process -FilePath "C:\Program Files (x86)\cloudflared\cloudflared.exe" -ArgumentList "tunnel","--url","http://localhost:8000" -WorkingDirectory $projectDir -RedirectStandardOutput "$projectDir\tunnel.log" -WindowStyle Hidden

Start-Sleep -Seconds 5

$tunnelUrl = ""
if (Test-Path "$projectDir\tunnel.log") {
    $tunnelUrl = (Get-Content "$projectDir\tunnel.log" | Select-String "https://.*trycloudflare.com" | Select-Object -First 1).Line.Trim()
}

if ($tunnelUrl) {
    Write-Host "  Tunnel activo: $tunnelUrl" -ForegroundColor Green
} else {
    Write-Host "  ERROR: No se pudo obtener la URL del tunnel" -ForegroundColor Red
    Write-Host "  Verifica que cloudflared este instalado" -ForegroundColor Yellow
}

# Paso 5: Resumen
Write-Host ""
Write-Host "[4/4] Estado del sistema" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Servidor:   http://localhost:8000" -ForegroundColor White
Write-Host "  Tunnel:     $tunnelUrl" -ForegroundColor White
Write-Host "  Webhook:    $tunnelUrl/webhook" -ForegroundColor White
Write-Host "  Health:     http://localhost:8000/health" -ForegroundColor White
Write-Host "  Tickets:    http://localhost:8000/api/tickets" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

if ($tunnelUrl) {
    Write-Host "NOTA: Si la URL del tunnel cambio, actualiza el webhook en:" -ForegroundColor Yellow
    Write-Host "  Meta Developer Console > WhatsApp > Configuracion > Webhook" -ForegroundColor Yellow
    Write-Host "  URL: $tunnelUrl/webhook" -ForegroundColor White
    Write-Host "  Token: mi_token_secreto_123" -ForegroundColor White
}

Write-Host ""
Write-Host "Presiona ENTER para cerrar esta ventana (el servidor sigue corriendo)" -ForegroundColor Gray
Read-Host
