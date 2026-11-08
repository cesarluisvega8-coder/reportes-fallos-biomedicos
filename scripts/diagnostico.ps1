# ============================================
# DIAGNOSTICO - Ejecutar cuando algo falle
# ============================================
# Revisa todo el estado del sistema

$projectDir = "C:\Users\cesar\OneDrive\Desktop\PRACTICAS\PROYECTO REPORTES FALLO"
$venvPython = "$projectDir\venv\Scripts\python.exe"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  DIAGNOSTICO DEL SISTEMA" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Procesos de Python
Write-Host "1. PROCESOS DE PYTHON" -ForegroundColor Yellow
$pythons = Get-Process python -ErrorAction SilentlyContinue
if ($pythons) {
    Write-Host "  Hay $($pythons.Count) proceso(s) de Python:" -ForegroundColor Red
    foreach ($p in $pythons) {
        Write-Host "    PID $($p.Id) - $($p.ProcessName) - Inicio: $($p.StartTime)" -ForegroundColor Gray
    }
} else {
    Write-Host "  No hay procesos de Python (servidor apagado)" -ForegroundColor Red
}

# 2. Puerto 8000
Write-Host ""
Write-Host "2. PUERTO 8000" -ForegroundColor Yellow
$ports = netstat -ano | findstr ":8000" | findstr "LISTENING"
if ($ports) {
    $count = ($ports | Measure-Object).Count
    if ($count -gt 1) {
        Write-Host "  ALERTA: $count procesos escuchando en puerto 8000 (deberia ser 1)" -ForegroundColor Red
    } else {
        Write-Host "  OK: 1 proceso escuchando en puerto 8000" -ForegroundColor Green
    }
    foreach ($line in $ports) {
        Write-Host "    $line" -ForegroundColor Gray
    }
} else {
    Write-Host "  Nada escuchando en puerto 8000 (servidor apagado)" -ForegroundColor Red
}

# 3. Cloudflared
Write-Host ""
Write-Host "3. TUNNEL DE CLOUDFLARE" -ForegroundColor Yellow
$cf = Get-Process cloudflared -ErrorAction SilentlyContinue
if ($cf) {
    Write-Host "  OK: Cloudflared corriendo (PID: $($cf.Id))" -ForegroundColor Green
} else {
    Write-Host "  ALERTA: Cloudflared NO esta corriendo" -ForegroundColor Red
}

# 4. Health check
Write-Host ""
Write-Host "4. HEALTH CHECK (localhost:8000)" -ForegroundColor Yellow
try {
    $r = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 5
    Write-Host "  OK: $($r.status)" -ForegroundColor Green
} catch {
    Write-Host "  ERROR: No responde en localhost:8000" -ForegroundColor Red
}

# 5. Webhook en Meta
Write-Host ""
Write-Host "5. WEBHOOK CONFIGURADO EN META" -ForegroundColor Yellow
try {
    $env:PYTHONIOENCODING = "utf-8"
    & $venvPython -c "
import sys, asyncio
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
import httpx
from dotenv import load_dotenv
import os
os.chdir('$projectDir')
load_dotenv()
from core.config import settings

async def check():
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f'https://graph.facebook.com/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id}',
            headers={'Authorization': f'Bearer {settings.whatsapp_token}'}
        )
        data = r.json()
        url = data.get('webhook_configuration', {}).get('application', 'N/A')
        print(f'  Webhook URL: {url}')
        print(f'  Status: {data.get(\"status\", \"N/A\")}')
        print(f'  Quality: {data.get(\"quality_rating\", \"N/A\")}')

asyncio.run(check())
" 2>$null
} catch {
    Write-Host "  ERROR: No se pudo consultar Meta API" -ForegroundColor Red
}

# 6. Ultimos logs
Write-Host ""
Write-Host "6. ULTIMOS 10 LOGS" -ForegroundColor Yellow
$logFile = "$projectDir\server.log"
if (Test-Path $logFile) {
    Get-Content $logFile -Tail 10 | ForEach-Object { Write-Host "  $_" -ForegroundColor Gray }
} else {
    Write-Host "  No hay archivo de log" -ForegroundColor Red
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  FIN DEL DIAGNOSTICO" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Presiona ENTER para cerrar" -ForegroundColor Gray
Read-Host
