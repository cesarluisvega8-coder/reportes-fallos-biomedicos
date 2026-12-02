# Compila styles/input.css a static/tailwind.css (Tailwind CSS standalone, sin Node).
# Requiere tools\bin\tailwindcss.exe (ver docs\rediseno-frontend.md).
$root = Split-Path -Parent $PSScriptRoot
$cli = Join-Path $root "tools\bin\tailwindcss.exe"

if (-not (Test-Path $cli)) {
    Write-Error "No se encontro $cli. Descargar tailwindcss-windows-x64.exe v4.3.5 desde GitHub Releases de tailwindlabs/tailwindcss."
    exit 1
}

& $cli -i (Join-Path $root "styles\input.css") -o (Join-Path $root "static\tailwind.css") --minify
exit $LASTEXITCODE
