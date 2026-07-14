# GUIA DE SOLUCION DE PROBLEMAS
# Sistema de Reporte de Fallas Biomédicas

## Scripts disponibles (carpeta scripts/)

| Archivo | Para qué sirve |
|---------|---------------|
| `iniciar.ps1` | Iniciar todo limpio (servidor + tunnel) |
| `detener.ps1` | Detener todo |
| `diagnostico.ps1` | Revisar qué está mal cuando algo falla |

---

## Si apago y prendo el PC

1. Ejecuta `scripts/iniciar.ps1` (doble clic)
2. Si la URL del tunnel cambió, actualiza el webhook en Meta Developer Console:
   - WhatsApp > Configuración > Webhook > Editar
   - Pegar la nueva URL + `/webhook`
   - Token de verificación: `mi_token_secreto_123`

---

## Si el bot no responde (envías "hola" y nada pasa)

**Paso 1:** Ejecuta `scripts/diagnostico.ps1` y revisa:

- **Procesos de Python**: ¿Dice "No hay procesos"? → El servidor está apagado
- **Puerto 8000**: ¿Dice "Nada escuchando"? → El servidor está apagado
- **Tunnel**: ¿Dice "NO esta corriendo"? → El tunnel se cayó
- **Health check**: ¿Dice "ERROR"? → El servidor no funciona

**Paso 2:** Dependiendo del problema:

| Problema | Solución |
|----------|----------|
| Servidor apagado | Ejecuta `iniciar.ps1` |
| Varios procesos Python | Ejecuta `detener.ps1` y luego `iniciar.ps1` |
| Tunnel apagado | Solo ejecuta `iniciar.ps1` |
| Tunnel URL cambió | Actualiza en Meta Developer Console |
| Health check falla | Revisa `server.log` para ver el error |

---

## Si aparece "Puerto 8000 ocupado"

Esto pasa cuando hay procesos viejos. Solución:
```powershell
# Ejecuta en PowerShell:
taskkill /F /IM python.exe
taskkill /F /IM cloudflared.exe
# Luego ejecuta iniciar.ps1
```

---

## Si Google Sheets no sincroniza

- Error 429 = Cuota de Google API agotada. Espera 1-2 minutos
- Error 403 = Credenciales de Google inválidas
- Verifica que la service account tenga permisos de editor en el Sheet

---

## Si el webhook no recibe mensajes (Meta no envía)

1. Verifica que la URL del webhook en Meta sea la misma que muestra `iniciar.ps1`
2. Verifica que `messages` esté suscrito en Meta Developer Console
3. Verifica que tu número esté como "destinatario de prueba" en Meta
4. Verifica que tu app tenga tu cuenta como "tester" o "developer"

---

## Referencia rápida de comandos

```powershell
# Ver procesos corriendo
Get-Process python, cloudflared -ErrorAction SilentlyContinue

# Ver qué usa el puerto 8000
netstat -ano | findstr ":8000"

# Ver logs del servidor
Get-Content server.log -Tail 20

# Matar todo
taskkill /F /IM python.exe; taskkill /F /IM cloudflared.exe

# Verificar que el servidor responde
Invoke-RestMethod http://localhost:8000/health

# Ver tickets en la base de datos
Invoke-RestMethod http://localhost:8000/api/tickets

# Verificar webhook en Meta
# La API del Graph de Meta siempre muestra la URL configurada:
# GET https://graph.facebook.com/v18.0/{phone_number_id}
# con header Authorization: Bearer {token}
```

---

## Datos importantes

| Dato | Valor |
|------|-------|
| Puerto del servidor | 8000 |
| URL local | http://localhost:8000 |
| URL health | http://localhost:8000/health |
| URL tickets | http://localhost:8000/api/tickets |
| Webhook token | mi_token_secreto_123 |
| Phone Number ID | 1204463466082365 |
| Número de prueba | +1 555-139-3818 |
| Número del usuario | +57 316 292 5919 |
| Google Service Account | reportes-fallos-biomedicos-b452b8f341e4.json |
| Google Sheet ID | Ver .env |
| Log file | server.log |

---

## Flujo del bot (recordatorio)

```
hola → bienvenida → si/no
  ↓ si
servicio → equipo → ubicación → descripción → foto
  ↓
estado equipo → marca → modelo → serie → inventario
  ↓
impacto → incidencia paciente → incidencia personal
  ↓
confirmación → ticket creado en BD + Google Sheets
  ↓
Asignar prioridad manualmente en Google Sheets
```
