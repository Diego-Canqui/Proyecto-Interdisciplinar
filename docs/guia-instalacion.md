# Guía de Instalación de Requisitos Previos

Esta guía explica cómo instalar desde cero todas las herramientas que necesita el **Sistema de Gestión de Préstamos de Recursos** en una computadora nueva (**Linux**, **Windows** o **macOS**).

Una vez instalados estos requisitos, sigue las instrucciones del [README.md](../README.md) para levantar el proyecto.

---

## Resumen de requisitos

| Herramienta | Versión mínima | Para qué se usa |
|---|---|---|
| **Git** | Cualquiera reciente | Clonar el repositorio |
| **Docker + Docker Compose** | Docker Engine 24+ / Docker Desktop | Ejecutar PostgreSQL 16 sin instalarlo manualmente |
| **Python** | 3.10+ (recomendado 3.11+) | Ejecutar el backend (FastAPI) y los tests |
| **Node.js + npm** | Node 18+ (recomendado 20 LTS) | Ejecutar el frontend (React + Vite) |

---

## 1. Instalación en Linux (Ubuntu / Debian)

### 1.1 Git, Python (con `venv`) y utilidades
```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip curl
```

### 1.2 Node.js 20 LTS y npm
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
```

### 1.3 Docker Engine y Docker Compose
Sigue la instalación oficial o ejecuta:
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo systemctl enable --now docker
```

Para poder ejecutar `docker` y `./dev.sh` **sin `sudo`**:
```bash
sudo usermod -aG docker "$USER"
```
> **Importante:** cierra sesión y vuelve a iniciarla (o ejecuta `newgrp docker`) para que el cambio de grupo surta efecto.

---

## 2. Instalación en Linux (Arch / Manjaro / EndeavourOS)

```bash
sudo pacman -Syu git python nodejs npm docker docker-compose
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```
> Cierra sesión y vuelve a entrar (o ejecuta `newgrp docker`) para usar Docker sin `sudo`.

---

## 3. Instalación en Windows 10 / 11

### 3.1 Git
1. Descarga el instalador desde https://git-scm.com/download/win
2. Instálalo con las opciones por defecto (incluye **Git Bash**).

### 3.2 Docker Desktop
1. Descarga **Docker Desktop for Windows** desde https://www.docker.com/products/docker-desktop/
2. Durante la instalación, deja marcada la opción **Use WSL 2 instead of Hyper-V** (recomendado).
3. Reinicia si el instalador lo pide y abre **Docker Desktop** hasta ver el indicador en verde (*Engine running*).

### 3.3 Python 3.11+
1. Descarga Python desde https://www.python.org/downloads/windows/
2. **Muy importante:** marca la casilla **"Add python.exe to PATH"** antes de hacer clic en *Install Now*.

### 3.4 Node.js 20 LTS (incluye npm)
1. Descarga la versión **LTS** desde https://nodejs.org/
2. Instala con las opciones por defecto.

### 3.5 Nota sobre PowerShell (permiso para activar `.venv`)
Si al ejecutar `.venv\Scripts\Activate.ps1` PowerShell bloquea el script, abre PowerShell y ejecuta una sola vez:
```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

> **Tip:** si tienes **WSL 2** (Ubuntu en Windows) con Docker Desktop integrado, puedes abrir una terminal de Ubuntu, clonar el repositorio y usar directamente `./dev.sh` igual que en Linux.

---

## 4. Instalación en macOS

Con **Homebrew** (si no lo tienes, instálalo desde https://brew.sh):

```bash
brew install git python@3.11 node
brew install --cask docker
```

Luego abre **Docker Desktop** desde Aplicaciones y espera a que el motor de Docker esté activo.

---

## 5. Verificar que todo quedó bien instalado

Abre una terminal nueva y ejecuta estos comandos:

```bash
git --version
docker --version
docker compose version
python3 --version   # en Windows: python --version
node --version
npm --version
```

Además, verifica que el servicio de Docker está encendido:

```bash
docker info
```

Si todos los comandos muestran su versión sin errores, ya puedes volver al [README.md](../README.md) y ejecutar:

- **Linux / macOS / WSL:** `./dev.sh`
- **Windows (PowerShell):** seguir la sección *Instalación y ejecución manual*.

---

## Problemas frecuentes al instalar

- **`permission denied while trying to connect to the Docker daemon socket` (Linux):**
  Ejecuta `sudo usermod -aG docker "$USER"`, cierra sesión y vuelve a entrar.
- **`Cannot connect to the Docker daemon`:**
  Docker no está iniciado. En Linux ejecuta `sudo systemctl start docker`; en Windows/macOS abre **Docker Desktop**.
- **`No module named venv` (Ubuntu/Debian):**
  Instala el paquete de entorno virtual: `sudo apt install -y python3-venv`.
- **`python` no reconocido en Windows:**
  Reinstala Python marcando **"Add python.exe to PATH"** y abre una terminal nueva.
