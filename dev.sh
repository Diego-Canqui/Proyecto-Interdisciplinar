#!/usr/bin/env bash
# dev.sh - prepara el entorno (si es la primera vez) y levanta BD, Backend, Seed y Frontend.
# Uso: ./dev.sh  (Ctrl+C para detener todo)

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  echo -e "\nParando servicios..."
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null || true
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  pkill -f "uvicorn.*prestamos_recursos" 2>/dev/null || true
  pkill -f "vite" 2>/dev/null || true
  docker compose down 2>/dev/null || true
  echo "Todo parado."
  exit 0
}
trap cleanup INT TERM

# ---------------------------------------------------------------------------
# 1. Verificar requisitos básicos
# ---------------------------------------------------------------------------
if ! command -v docker >/dev/null 2>&1; then
  echo "Error: Docker no está instalado. Instálalo antes de continuar."
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Error: el servicio de Docker no está corriendo. Inícialo e intenta de nuevo."
  exit 1
fi

PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Error: Python 3.10+ no está instalado."
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "Error: Node.js / npm no está instalado."
  exit 1
fi

# ---------------------------------------------------------------------------
# 2. Preparación automática (solo la primera vez)
# ---------------------------------------------------------------------------
if [ ! -f ".env" ]; then
  if [ -f ".env.example" ]; then
    echo "Creando .env desde .env.example..."
    cp .env.example .env
  else
    echo "Error: no se encontró .env ni .env.example en la raíz."
    exit 1
  fi
fi

# Cargar variables de .env para usar los mismos POSTGRES_USER / POSTGRES_DB
set -a
# shellcheck disable=SC1091
source .env
set +a

if [ ! -x "backend/.venv/bin/uvicorn" ]; then
  echo "Primera vez: creando entorno virtual e instalando dependencias del backend..."
  "$PYTHON_BIN" -m venv backend/.venv
  backend/.venv/bin/pip install --upgrade pip >/dev/null
  backend/.venv/bin/pip install -e "./backend[dev]"
fi

if [ ! -d "frontend/node_modules" ]; then
  echo "Primera vez: instalando dependencias del frontend..."
  (cd frontend && npm install)
fi

# ---------------------------------------------------------------------------
# 3. Levantar PostgreSQL (Docker)
# ---------------------------------------------------------------------------
echo "Iniciando PostgreSQL..."
docker compose up -d

echo "Esperando a que PostgreSQL esté listo..."
PG_READY=false
for _ in $(seq 1 30); do
  if docker compose exec -T db pg_isready -h 127.0.0.1 -U "${POSTGRES_USER:-prestamos}" -d "${POSTGRES_DB:-prestamos_recursos}" >/dev/null 2>&1; then
    PG_READY=true
    break
  fi
  sleep 1
done
if [ "$PG_READY" != "true" ]; then
  echo "Error: PostgreSQL no respondió a tiempo. Revisa 'docker compose logs db'."
  exit 1
fi

# ---------------------------------------------------------------------------
# 4. Levantar Backend (FastAPI) y esperar a que cree las tablas
# ---------------------------------------------------------------------------
echo "Iniciando Backend (FastAPI)..."
(cd backend && .venv/bin/uvicorn prestamos_recursos.main:app --reload --app-dir src) &
BACKEND_PID=$!

echo "Esperando a que el Backend esté listo..."
BACKEND_READY=false
for _ in $(seq 1 30); do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "Error: el backend se detuvo inesperadamente. Revisa los logs arriba."
    exit 1
  fi
  if "$PYTHON_BIN" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" >/dev/null 2>&1; then
    BACKEND_READY=true
    break
  fi
  sleep 1
done
if [ "$BACKEND_READY" != "true" ]; then
  echo "Error: el backend no respondió en http://127.0.0.1:8000/health."
  exit 1
fi

# ---------------------------------------------------------------------------
# 5. Cargar datos iniciales solo si la BD está vacía
# ---------------------------------------------------------------------------
if [ -f "db/seed.sql" ]; then
  USUARIOS_ACTUALES="$(docker compose exec -T db psql -X -t -A \
    -U "${POSTGRES_USER:-prestamos}" \
    -d "${POSTGRES_DB:-prestamos_recursos}" \
    -c "SELECT COUNT(*) FROM identidad_reputacion.usuario;" 2>/dev/null || echo "0")"
  if [ "${USUARIOS_ACTUALES:-0}" = "0" ]; then
    echo "Base de datos vacía: cargando datos iniciales..."
    ./cargar_datos.sh
  else
    echo "Base de datos ya tiene datos ($USUARIOS_ACTUALES usuarios). Se omite seed.sql (usa ./cargar_datos.sh si deseas recargarlo)."
  fi
fi

# ---------------------------------------------------------------------------
# 6. Levantar Frontend (Vite)
# ---------------------------------------------------------------------------
echo "Iniciando Frontend (Vite)..."
(cd frontend && npm run dev) &
FRONTEND_PID=$!

echo ""
echo "=== TODO CORRIENDO ==="
echo "   Aplicación Web:     http://localhost:5173/"
echo "   Login:              http://localhost:5173/login"
echo "   Registro:           http://localhost:5173/registro"
echo "   API Docs (Swagger): http://localhost:8000/docs"
echo ""
echo "   Cuentas precargadas:"
echo "      Admin / Gestor:  admin@example.com       (clave: admin123)"
echo "      Estudiante:      estudiante@example.com  (clave: estudiante123)"
echo "      48 alumnos, 5 docentes y 2 administrativos (@unsa.edu.pe, clave: estudiante123)"
echo ""
echo "   Presiona Ctrl+C para detener todos los servicios."
echo ""

wait "$BACKEND_PID" "$FRONTEND_PID"
