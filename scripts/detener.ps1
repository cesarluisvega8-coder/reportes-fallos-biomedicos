# ============================================
# DETENER SISTEMA - Mata todo
# ============================================

Write-Host "Deteniendo el sistema..." -ForegroundColor Yellow

# Matar python
taskkill /F /IM python.exe 2>$null
Write-Host "  Servidores Python detenidos" -ForegroundColor Gray

# Matar cloudflared
taskkill /F /IM cloudflared.exe 2>$null
Write-Host "  Tunnel Cloudflare detenido" -ForegroundColor Gray

Start-Sleep -Seconds 2

# Verificar
$pyCheck = Get-Process python -ErrorAction SilentlyContinue
$cfCheck = Get-Process cloudflared -ErrorAction SilentlyContinue

if (-not $pyCheck -and -not $cfCheck) {
    Write-Host "  Todo detenido correctamente" -ForegroundColor Green
} else {
    Write-Host "  ALERTA: Algun proceso sigue corriendo" -ForegroundColor Red
}

Write-Host "Presiona ENTER para cerrar" -ForegroundColor Gray
Read-Host
