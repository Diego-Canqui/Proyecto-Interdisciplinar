#!/usr/bin/env bash
# cargar_datos.sh - carga los datos iniciales (db/seed.sql) en PostgreSQL.
# Uso:
#   ./cargar_datos.sh          -> carga db/seed.sql (idempotente, no borra datos propios)
#   ./cargar_datos.sh --reset  -> limpia todas las tablas y recarga db/seed.sql desde cero

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

RESET=false
if [ "${1:-}" = "--reset" ]; then
  RESET=true
elif [ -n "${1:-}" ]; then
  echo "Uso: ./cargar_datos.sh [--reset]"
  exit 1
fi

if [ -f ".env" ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

PG_USER="${POSTGRES_USER:-prestamos}"
PG_DB="${POSTGRES_DB:-prestamos_recursos}"

if ! command -v docker >/dev/null 2>&1; then
  echo "Error: Docker no está instalado."
  exit 1
fi

if ! docker compose exec -T db pg_isready -h 127.0.0.1 -U "$PG_USER" -d "$PG_DB" >/dev/null 2>&1; then
  echo "Error: PostgreSQL no está corriendo. Ejecuta primero './dev.sh' o 'docker compose up -d'."
  exit 1
fi

TABLA_EXISTE="$(docker compose exec -T db psql -X -t -A -U "$PG_USER" -d "$PG_DB" \
  -c "SELECT to_regclass('identidad_reputacion.usuario');" 2>/dev/null || true)"

if [ -z "$TABLA_EXISTE" ]; then
  echo "Error: las tablas aún no existen. Inicia el backend primero ('./dev.sh') para crearlas."
  exit 1
fi

if [ "$RESET" = "true" ]; then
  echo "Limpiando tablas existentes (--reset)..."
  docker compose exec -T db psql -X -q -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$PG_DB" <<'SQL'
TRUNCATE TABLE
  prestamos.checklists,
  prestamos.garantias,
  prestamos.prestamos,
  reservas.reservas,
  catalogo.recursos,
  identidad_reputacion.movimientos_reputacion,
  identidad_reputacion.excepciones_academicas,
  identidad_reputacion.sancion,
  identidad_reputacion.perfiles_reputacion,
  identidad_reputacion.usuario
RESTART IDENTITY CASCADE;
SQL
fi

echo "Cargando datos iniciales desde db/seed.sql..."
docker compose exec -T db psql -X -q -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$PG_DB" < db/seed.sql >/dev/null

echo "Datos cargados correctamente. Resumen actual en BD:"
docker compose exec -T db psql -X -t -A -U "$PG_USER" -d "$PG_DB" <<'SQL'
SELECT '  - Usuarios totales:       ' || COUNT(*) FROM identidad_reputacion.usuario;
SELECT '  - Estudiantes:            ' || COUNT(*) FROM identidad_reputacion.usuario WHERE 'ESTUDIANTE' = ANY(roles);
SELECT '  - Docentes:               ' || COUNT(*) FROM identidad_reputacion.usuario WHERE 'DOCENTE' = ANY(roles);
SELECT '  - Administrativos:        ' || COUNT(*) FROM identidad_reputacion.usuario WHERE 'PERSONAL_ADMINISTRATIVO' = ANY(roles);
SELECT '  - Recursos en catálogo:   ' || COUNT(*) FROM catalogo.recursos;
SELECT '  - Artículos prestados:    ' || COUNT(*) FROM prestamos.prestamos WHERE estado = 'ENTREGADO';
SQL
