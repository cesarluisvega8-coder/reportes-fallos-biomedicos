# Gestión de reportes y mantenimiento de equipos biomédicos

Portal FastAPI + Supabase para gestionar el inventario, las solicitudes de
servicio, las órdenes de trabajo y los planes preventivos. Los códigos QR del
inventario abren WhatsApp con un mensaje que identifica el equipo.

## Instalación local

1. Crea un proyecto Supabase de desarrollo. En la carpeta [`database/`](database/),
   ejecuta los scripts de `schema_fase1.sql` a `schema_fase12.sql` en orden numérico.
   Crea los buckets privados
   `reportes-fotos` y `documentos-equipos`.
2. Crea un usuario en Supabase Auth y vincula su UUID a un registro de
   `staff_profiles` con el rol correspondiente.
3. Copia `.env.example` a `.env` y completa la configuración de tu instalación.
4. En PowerShell, con Python 3.14:

   ```powershell
   py -3.14 -m venv venv
   venv\Scripts\python.exe -m pip install -r requirements.txt
   venv\Scripts\python.exe run.py
   ```

5. Abre `http://localhost:8000`. Para probar WhatsApp, conecta Meta Cloud API
   a una URL HTTPS que termine en `/webhook` y suscríbete a `messages`.

El portal se configura desde el catálogo de sedes, servicios y tipos de
equipo. Los planes preventivos se pueden crear y copiar desde la interfaz.
Los checklists reales, los documentos fuente y la correspondencia de
protocolos de una institución son datos privados de cada instalación; no se
necesitan para levantar una instalación vacía.

## Documentación del proyecto

- [Plan inicial](docs/plan-inicial.txt)
- [Máquina de estados del bot](docs/maquina-de-estados-bot.txt)

## Pruebas

```powershell
venv\Scripts\python.exe -m pytest tests/ -q -o asyncio_default_fixture_loop_scope=function
node --test tests/*.cjs
```

Las pruebas de integración con Supabase requieren `TEST_DATABASE_URL` en un
proyecto de pruebas separado. Si falta, se omiten. El CSS compilado se incluye
en `static/tailwind.css`.
