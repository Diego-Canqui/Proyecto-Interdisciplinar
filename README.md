# Proyecto Interdisciplinar — Sistema de Gestión de Préstamos de Recursos

Sistema web para la gestión de inventario, reservas con cola de espera priorizada por reputación, entrega en ventanilla con garantía/checklists, devoluciones y trazabilidad de reputación en una institución académica.

- **Stack:** Python 3.10+ (FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt, slowapi) · React 18 + Vite · PostgreSQL 16 (Docker).
- **Arquitectura:** DDD por *bounded context* (`domain`, `application`, `infrastructure`, `presentation`) con un schema independiente de PostgreSQL por contexto.

---

## Requisitos previos (en cualquier computadora)

Antes de clonar y levantar el proyecto asegúrate de tener instalado:

- **Git**
- **Docker** y **Docker Compose** (con el servicio Docker iniciado)
- **Python 3.10+** (recomendado 3.11+) con `venv`
- **Node.js 18+** y **npm**

> ¿No tienes alguna de estas herramientas instalada? Revisa la guía paso a paso por sistema operativo (Linux, Windows y macOS) en [docs/guia-instalacion.md](docs/guia-instalacion.md).

---

## Arranque rápido (Linux / macOS / WSL)

Si solo quieres clonar el repositorio y levantar todo en **un solo comando** (sin pasos manuales previos):

```bash
git clone <URL-DEL-REPOSITORIO>
cd Proyecto-Interdisciplinar
./dev.sh
```

La primera vez, `./dev.sh` hace todo automáticamente:
1. Verifica que Docker, Python y npm estén disponibles.
2. Crea `.env` desde `.env.example` si aún no existe.
3. Crea `backend/.venv` e instala las dependencias de Python.
4. Instala `frontend/node_modules` con `npm install`.
5. Levanta PostgreSQL en Docker, arranca FastAPI (creando las tablas), carga los datos de `db/seed.sql` **solo si la BD está vacía** y abre el frontend en Vite.

En los siguientes arranques omite las instalaciones y **no sobreescribe** los cambios que hayas hecho en la BD. Presiona `Ctrl+C` para detener todos los servicios.

Para cargar o reiniciar los datos iniciales manualmente en cualquier momento (con el sistema corriendo):

```bash
./cargar_datos.sh          # carga db/seed.sql sin borrar datos propios
./cargar_datos.sh --reset  # limpia todas las tablas y deja los datos de fábrica
```

---

## Instalación y ejecución manual (Windows o terminales separadas)

Si estás en **Windows (PowerShell)** o prefieres controlar cada servicio por separado:

### 1. Clonar y configurar `.env`

```powershell
git clone <URL-DEL-REPOSITORIO>
cd Proyecto-Interdisciplinar
Copy-Item .env.example .env
```

*(En Linux/macOS/Git Bash usa `cp .env.example .env`.)*

### 2. Instalar dependencias (solo la primera vez)

```powershell
# Backend
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cd ..

# Frontend
cd frontend
npm install
cd ..
```

### 3. Levantar los servicios

**1. PostgreSQL (Docker):**
```bash
docker compose up -d
```

**2. Backend (Terminal 1):**
```powershell
cd backend
.venv\Scripts\uvicorn.exe prestamos_recursos.main:app --reload --app-dir src
```
*(En Linux/macOS: `cd backend && .venv/bin/uvicorn prestamos_recursos.main:app --reload --app-dir src`)*

**3. Cargar los datos iniciales (`db/seed.sql`)** *(esperar a que el backend responda en `http://localhost:8000/health` para que las tablas ya existan)*:
```powershell
# Windows (PowerShell)
Get-Content db/seed.sql | docker compose exec -T db psql -U prestamos -d prestamos_recursos
```
```bash
# Linux / macOS / Git Bash
docker compose exec -T db psql -U prestamos -d prestamos_recursos < db/seed.sql
```

**4. Frontend (Terminal 2):**
```bash
cd frontend
npm run dev
```

---

## URLs de acceso

- **Aplicación Web (Frontend):** http://localhost:5173
- **Documentación API (Swagger):** http://localhost:8000/docs
- **Healthcheck Backend:** http://localhost:8000/health

Rutas principales de la interfaz:
- Solicitantes (`ESTUDIANTE`, `DOCENTE`, `PERSONAL_ADMINISTRATIVO`): `/recursos`, `/reservas`, `/historial`, `/reputacion`
- Gestión (`GESTOR_ALMACEN`, `ADMINISTRADOR_SISTEMA`): `/recursos`, `/ventanilla`, `/gestion-reputacion`, `/usuarios`

---

## Datos precargados (`db/seed.sql`)

El script `db/seed.sql` es idempotente (puede ejecutarse varias veces sin duplicar registros) y carga automáticamente:

- **2 cuentas base de prueba:** `admin@example.com` y `estudiante@example.com`.
- **48 alumnos de la clase** registrados con correo institucional (`@unsa.edu.pe`, rol `ESTUDIANTE`, contraseña `estudiante123`).
- **5 docentes** (`DOCENTE`) y **2 administrativos** (`PERSONAL_ADMINISTRATIVO`), contraseña `estudiante123`.
- **20 artículos en el catálogo** (Cómputo, Multimedia, Laboratorio y Libros: 15 `DISPONIBLE` y 5 `EN_USO`).
- **5 artículos actualmente prestados** (en estado `EN_USO`, con su reserva `CONVERTIDA`, préstamo `ENTREGADO`, garantía `REGISTRADA` y checklist de estado inicial completo).

### Cuentas de acceso rápido

| Rol | Correo | Contraseña | Acceso principal |
|---|---|---|---|
| Administrador / Gestor | `admin@example.com` | `admin123` | Gestión completa del catálogo, ventanilla de entregas/devoluciones con garantía y checklists, panel de reputación/sanciones/excepciones/CSV y administración de usuarios. |
| Estudiante (prueba) | `estudiante@example.com` | `estudiante123` | Consulta de catálogo, solicitud y cancelación de reservas (o cola de espera), consulta de historial de préstamos y estado de reputación. |
| Alumnos de la clase (48) | `<usuario>@unsa.edu.pe` (ej. `dcanqui@unsa.edu.pe`) | `estudiante123` | Mismos permisos de solicitante (`ESTUDIANTE`). |
| Docentes (5) | `yyarira@unsa.edu.pe`, `apazv@unsa.edu.pe`, etc. | `estudiante123` | Permisos de solicitante (`DOCENTE`). |
| Administrativos (2) | `secretaria.epcc@unsa.edu.pe`, `laboratorios.epcc@unsa.edu.pe` | `estudiante123` | Permisos de solicitante (`PERSONAL_ADMINISTRATIVO`). |

### Reiniciar la base de datos desde cero

Si necesitas dejar la base de datos exactamente como recién instalada (con los 20 artículos y 5 préstamos activos intactos, por ejemplo antes de una evaluación):

```bash
# Opción rápida (con el sistema ya levantado):
./cargar_datos.sh --reset

# O borrando el volumen completo de Docker:
docker compose down -v
./dev.sh
```

*(Si usas la instalación manual en Windows, ejecuta `docker compose down -v`, vuelve a levantar `docker compose up -d`, inicia el backend y vuelve a importar `db/seed.sql`.)*

---

## Estructura del proyecto

```text
backend/src/prestamos_recursos/
├── main.py, config.py
├── shared/                      # base_entity.py, database.py, rate_limit.py
└── contexts/
    ├── identidad_reputacion/    # Usuario, PerfilReputacion, Sancion, ExcepcionAcademica, MovimientoReputacion
    ├── catalogo/                # Recurso, FichaTecnica
    ├── reservas/                # Reserva, AlgoritmoPrioridadService
    └── prestamos/               # Prestamo, Garantia, Checklist
frontend/src/features/           # identidad, catalogo, reservas, prestamos
db/init.sql                      # creación de schemas de PostgreSQL (uno por contexto)
db/seed.sql                      # datos iniciales (usuarios, catálogo y 5 préstamos activos)
docs/                            # arquitectura DDD, modelo de datos, políticas y guías de defensa
scripts/consultar.sh             # utilidad para consultas SQL en la BD local
dev.sh                           # levanta BD, backend y frontend (con setup automático)
cargar_datos.sh                  # carga o resetea db/seed.sql (--reset) con resumen de BD
```

## Reparto del equipo

| Integrante | Contexto (backend) | Feature (frontend) |
|---|---|---|
| Diego Canqui Ecos (Líder) | `identidad_reputacion` + integración | `identidad` |
| Rodrigo Abraham Ramos Mamani | `catalogo` | `catalogo` |
| Johan Diego Huamani Sabina | `reservas` | `reservas` |
| Diego Mauricio Villanueva Flores | `prestamos` | `prestamos` |

---

## Consultas SQL rápidas (`scripts/consultar.sh`)

En Linux/macOS/WSL puedes inspeccionar PostgreSQL directamente:

```bash
./scripts/consultar.sh 'SELECT count(*) AS total_usuarios FROM identidad_reputacion.usuario;'
./scripts/consultar.sh 'SELECT estado, count(*) FROM catalogo.recursos GROUP BY estado;'
./scripts/consultar.sh 'SELECT id, usuario_id, recurso_id, estado FROM prestamos.prestamos;'

# O abrir consola interactiva psql con search_path en los 4 schemas
./scripts/consultar.sh
```

## Tests, linter y build

Con PostgreSQL corriendo (`docker compose up -d`):

```bash
# Backend: tests completos (unit, integration y e2e) y linter
cd backend
.venv/bin/pytest
.venv/bin/pytest -m unit
.venv/bin/ruff check src

# Frontend: compilación de producción
cd ../frontend
npm run build
```

## Solución de problemas comunes

- **El backend no arranca con error de `JWT_SECRET`:** verifica que creaste `.env` en la raíz (`cp .env.example .env`).
- **El puerto `5432` ya está en uso:** tienes otro PostgreSQL local corriendo. Detén ese servicio o cambia `POSTGRES_PORT` y el puerto en `DATABASE_URL` dentro de `.env`.
- **`db/seed.sql` falla diciendo que una tabla no existe:** asegúrate de levantar primero el backend (FastAPI crea las tablas al iniciar) antes de ejecutar `psql < db/seed.sql`.
- **En Windows no funciona `./dev.sh`:** usa la **Opción B** en terminales de PowerShell (o ejecuta `./dev.sh` desde WSL).
