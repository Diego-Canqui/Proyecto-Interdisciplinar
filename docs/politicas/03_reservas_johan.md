# Contexto 3: Gestión de Reservas (`reservas`)

**Responsable:** Integrante 3 (Johan)  
**Backend:** `backend/src/prestamos_recursos/contexts/reservas/`  
**Frontend:** `frontend/src/features/reservas/`  
**Schema BD:** `reservas`

---

## 1. Qué se implementó en este contexto

1. **Solicitud de Reservas con Autoconfirmación, Rechazo de Cruce o Encolamiento (`crear_reserva`):**
   - Validación de políticas temporales e institucionales (Spec 007 / Colchón y Feriados): horario de atención de **lunes a viernes de 08:00 a 20:00** en zona horaria institucional **`America/Lima`** (inicio máximo **19:30**, excluyendo **feriados de diciembre: 8, 9 y 25**), duración mínima de **1 hora** y máxima de **7 días**, prohibición de fechas en el pasado (con tolerancia de 5 minutos) y anticipación máxima de **30 días**.
   - Verificación del estado operativo del recurso vía `RecursoApplicationService`: se admiten recursos en `DISPONIBLE` y `EN_USO`; se rechazan recursos en `MANTENIMIENTO` o `FUERA_DE_SERVICIO` con `409 Conflict`.
   - Verificación de conflictos con préstamos en curso (`POR_ENTREGAR`, `ENTREGADO`, `VENCIDO`) y con reservas `CONFIRMADA` considerando el `dias_habiles_colchon` del recurso: cualquier superposición se rechaza con `409 Conflict`.
   - Si no hay conflicto y el recurso está `DISPONIBLE`, la reserva se confirma automáticamente en el acto (`CONFIRMADA`). Si no hay conflicto pero el recurso está actualmente `EN_USO`, la reserva queda en **Lista de Espera** en estado `PENDIENTE`.

2. **Algoritmo de Prioridad por Reputación (`AlgoritmoPrioridadService`):**
   - Servicio de dominio puro que ordena la cola de espera de un recurso priorizando a los usuarios con **mayor puntaje de reputación** (obtenido del contexto `identidad_reputacion`) y desempatando por orden de llegada (`fecha_inicio` más antigua).
3. **Resolución Automática de Cola al Liberarse el Recurso (`resolver_pendientes_por_recurso`):**
   - Cuando un préstamo se devuelve, cancela o expira y el recurso vuelve a quedar disponible, `PrestamoService` notifica a `ReservaService.resolver_pendientes_por_recurso`: ordena las reservas `PENDIENTE` vigentes con `AlgoritmoPrioridadService`, **promueve automáticamente** a los candidatos elegibles sin sanciones que no se crucen en horario (saltando sancionados), o cancela las pendientes si el recurso pasó a `MANTENIMIENTO`/`FUERA_DE_SERVICIO`. Por su parte, `cancelar_reserva` cancela únicamente la reserva solicitada.
4. **Conversión de Reserva a Préstamo y Permisos por Rol:**
   - Restricción de confirmación manual (`PATCH /reservas/{id}/confirmar`) e inicio de préstamo (`POST /reservas/{id}/prestamo`) exclusivamente a los roles de gestión (`GESTOR_ALMACEN` y `ADMINISTRADOR_SISTEMA`).
   - Listado propio para estudiantes/docentes y listado global (`GET /reservas`) para personal de gestión.

---

## 2. Políticas y Reglas de Negocio del Módulo

### Política 1: Reglas Temporales y Horario de Atención Institucional (Spec 007)
- **Horario de atención institucional:** Las fechas y horas de entrega (`fecha_inicio`) y devolución (`fecha_fin`) deben ubicarse estrictamente de **lunes a viernes entre las 08:00 y las 20:00** (zona horaria institucional `America/Lima`, inicio máximo 19:30), excluyendo fines de semana y **feriados de diciembre** (**8 de diciembre** – Inmaculada Concepción, **9 de diciembre** – Batalla de Ayacucho y **25 de diciembre** – Navidad) (`Reserva._validar_horario_atencion`). Se rechaza cualquier solicitud en fin de semana, feriado o fuera del horario de ventanilla con `409 Conflict`. Se permiten reservas multidía (p. ej. de viernes 15:00 a lunes 15:00) siempre que ambos extremos caigan dentro del horario hábil.
- **Día colchón entre reservas/préstamos (`dias_habiles_colchon`, rango `0..7`, default `0` en dominio):**
  - **Equipos de alto valor (uso exclusivo dentro de la infraestructura):** se configuran con `dias_habiles_colchon = 0` (no salen del campus y no requieren día colchón).
  - **Libros y material llevable (préstamo a domicilio):** se configuran con `dias_habiles_colchon >= 1` (en `db/seed.sql`, los libros tienen `1` día hábil), sumado tras `fecha_fin` mediante `sumar_dias_habiles` (saltando fines de semana y feriados de diciembre: 8, 9 y 25 de diciembre).
- **Duración de la reserva:**
  - Duración mínima de **1 hora** (`duracion >= timedelta(hours=1)`).
  - Duración máxima de **7 días** (`duracion <= timedelta(days=7)`).
  - Toda reserva exige `fecha_fin > fecha_inicio`.
- **Ventana temporal de anticipación y no pasado:**
  - Prohibido reservar en el pasado respecto al instante actual, permitiendo una tolerancia de **5 minutos** para compensar desfases de reloj entre cliente y servidor.
  - Anticipación máxima permitida: **30 días** respecto a `fecha_inicio`.
- **Superposición y unicidad:** Dos reservas se superponen cuando `inicio_A < fin_B` y `inicio_B < fin_A` (`se_superpone_con`). Un mismo usuario no puede tener dos reservas activas superpuestas para el mismo recurso (`409 Conflict`).

### Política 2: Autoconfirmación, Rechazo de Cruce (`409`) y Lista de Espera (`PENDIENTE`)
- **Conflicto con préstamo en curso o reserva confirmada:** Si el rango solicitado (más `dias_habiles_colchon`) se cruza con un préstamo en curso (`POR_ENTREGAR`, `ENTREGADO`, `VENCIDO`, o si existe una devolución vencida pendiente) o con una reserva `CONFIRMADA`, el sistema **rechaza la solicitud con `409 Conflict`**.
- **Horario libre con recurso `DISPONIBLE`:** Si no hay conflictos y el recurso está `DISPONIBLE`, la reserva pasa a `EstadoReserva.CONFIRMADA` inmediatamente al crearse (`201 Created`).
- **Horario libre con recurso `EN_USO`:** Si no hay conflictos con reservas confirmadas ni préstamos en curso pero el recurso figura `EN_USO`, la nueva reserva se guarda en estado `EstadoReserva.PENDIENTE` (en lista de espera) e informa al usuario en pantalla que su solicitud será priorizada según su reputación al liberarse el recurso.

### Política 3: Priorización en Cola de Espera por Reputación
El servicio `AlgoritmoPrioridadService.ordenar_cola_espera(reservas, puntajes_reputacion)`:
1. Filtra únicamente reservas en estado `PENDIENTE` que sigan vigentes (`fecha_fin > ahora`).
2. Ordena aplicando la clave `(-puntaje, fecha_inicio_utc)`:
   - **Criterio 1 (Reputación):** Va primero quien tenga mayor puntaje en `identidad_reputacion` (por ejemplo, un usuario con 850 pts supera a uno con 500 pts aunque haya reservado después). Si un usuario no tiene puntaje registrado, se asume el valor base de `500`.
   - **Criterio 2 (Antigüedad / FIFO):** A igual puntaje de reputación, tiene prioridad quien solicitó el horario más temprano.

### Política 4: Cancelación, Promoción Automática al Liberarse el Recurso y Reglas de Acceso
- Tanto el titular de la reserva como el personal de gestión pueden cancelar una reserva (`PENDIENTE` o `CONFIRMADA`) mediante `cancelar_reserva` (solo cambia esa reserva a `CANCELADA`).
- Cuando un recurso se libera tras devolverse, cancelarse o expirar un préstamo, `PrestamoService` invoca `ReservaService.resolver_pendientes_por_recurso`: el sistema ordena la cola `PENDIENTE` por reputación y promueve automáticamente a los candidatos elegibles sin cruces (o cancela las pendientes si el recurso pasó a `MANTENIMIENTO` o `FUERA_DE_SERVICIO`).
- **Filtro de elegibilidad en promoción (Spec 006):** Durante la promoción automática, el sistema consulta `_es_usuario_elegible(candidata.usuario_id)` y **salta automáticamente** a cualquier candidato que tenga una sanción bloqueante activa no cubierta por excepción académica, promoviendo al siguiente en la lista.
- Solo `GESTOR_ALMACEN` y `ADMINISTRADOR_SISTEMA` pueden confirmar manualmente reservas pendientes o iniciar el préstamo (`POST /reservas/{id}/prestamo`).

### Política 5: Segregación de Funciones, Elegibilidad por Sanciones y Cupo Simultáneo por Reputación (Spec 006)
1. **Segregación de funciones en reservas:**
   - Quienes administran y entregan bienes no pueden auto-solicitarse préstamos: si un usuario autenticado con rol `GESTOR_ALMACEN` o `ADMINISTRADOR_SISTEMA` envía `POST /reservas`, el servidor responde `403 Forbidden` (*"las cuentas de gestión y administración no pueden solicitar reservas ni préstamos para sí mismas"*).
   - En la interfaz `/reservas`, los roles de gestión ven el encabezado «Gestión de reservas» y no visualizan el formulario de solicitud.
2. **Bloqueo por sanción vigente:**
   - Al invocar `crear_reserva`, `confirmar_reserva` o `convertir_a_prestamo`, el sistema verifica `_verificar_elegibilidad_usuario(usuario_id)` consultando a `ReputacionService`. Si el titular tiene una sanción vigente activa no amparada por una excepción académica, la operación se rechaza con `409 Conflict`.
3. **Límite de operaciones simultáneas por nivel de reputación:**
   - En `crear_reserva`, `_verificar_limite_operaciones_simultaneas` consulta el nivel del usuario en `ReputacionService` (`NivelReputacion.limite_operaciones`) y contabiliza:
     `total_en_curso = contar_reservas_activas_usuario(usuario_id) + prestamo_service.contar_prestamos_en_curso(usuario_id)`
   - Si `total_en_curso >= nivel.limite_operaciones` (`BAJO`: 1, `NORMAL`: 2, `BUENO`: 3, `EXCELENTE`: 5), la solicitud se rechaza con `409 Conflict` informando el límite del nivel.


### Política 6: Ventana de Conversión a Préstamo y Estado Operativo del Recurso (Spec 007)
1. **Estado operativo del recurso:**
   - Al procesar `crear_reserva`, `ReservaService` valida el estado del recurso mediante `RecursoApplicationService`.
   - Se admiten recursos en estado `DISPONIBLE` y `EN_USO` (para fechas futuras o lista de espera).
   - Se rechazan reservas para recursos en `MANTENIMIENTO` o `FUERA_DE_SERVICIO` con `409 Conflict` (`"el recurso no admite reservas por encontrarse en mantenimiento o fuera de servicio"`).
2. **Ventana temporal de conversión a préstamo y vencimiento automático (Spec 007 / Spec 010):**
   - La conversión a préstamo en ventanilla (`convertir_a_prestamo`) exige que el instante actual se encuentre dentro del intervalo:
     `fecha_inicio - 1 hora <= ahora <= min(fecha_inicio + 30 minutos, fecha_fin)`
   - Si se intenta iniciar el préstamo antes de 1 hora del inicio pactado se rechaza con `409 Conflict`. Si ya superó `min(fecha_inicio + 30 minutos, fecha_fin)`, se persiste el vencimiento automático de la reserva (`VENCIDA`), se aplica una única sanción `INASISTENCIA_RESERVA` y se rechaza la conversión con `409 Conflict`.
   - **Sincronización automática en consultas y colas de espera (Spec 010):**
     - Una reserva `PENDIENTE` cuya `fecha_fin` ya pasó transiciona automáticamente a `VENCIDA` sin sanción.
     - Una reserva `CONFIRMADA` que supera `min(fecha_inicio + 30 minutos, fecha_fin)` sin convertirse en préstamo transiciona automáticamente a `VENCIDA`, aplica una única sanción `INASISTENCIA_RESERVA` (respetando excepciones académicas vigentes) y **no** promueve automáticamente la cola `PENDIENTE`.

---

## 3. Guía de Código que debes dominar para la exposición

### Capa de Dominio (`contexts/reservas/domain/`)
- **`entities/reserva.py` (`Reserva`)**:
  - `Reserva.crear(...)`: Valida horario hábil institucional (Lunes a Viernes 08:00 a 20:00 en `America/Lima`, inicio máximo 19:30, sin feriados de diciembre 8, 9 y 25), duración mínima (1h) y máxima (7d), e inicializa el estado en `PENDIENTE`. `__post_init__` valida que `fecha_fin > fecha_inicio`.
  - `confirmar(fecha_actual)`: Verifica que esté `PENDIENTE` y vigente en el instante evaluado (`esta_vigente(fecha_actual)`), y cambia el estado a `CONFIRMADA`.
  - `cancelar()`: Impide cancelar una reserva `CANCELADA`, `VENCIDA` o `CONVERTIDA` y pasa el estado a `CANCELADA`.
  - `vencer()`: Pasa de `PENDIENTE` o `CONFIRMADA` a `VENCIDA` (rechaza estados terminales `CANCELADA`, `VENCIDA` y `CONVERTIDA`).
  - `limite_recogida()`: Retorna `min(fecha_inicio + 30 minutos, fecha_fin)` en UTC.
  - `esta_vigente(fecha_actual)`: Comprueba si `fecha_fin >= ahora` y el estado está activo (`PENDIENTE` o `CONFIRMADA`).
  - `se_superpone_con(otra: Reserva) -> bool`: Compara en UTC si dos intervalos `[fecha_inicio, fecha_fin)` se solapan.
- **`services/algoritmo_prioridad_service.py` (`AlgoritmoPrioridadService`)**:
  - `ordenar_cola_espera(reservas, puntajes_reputacion=None)`: Ordena por `(-puntajes.get(r.usuario_id, 500), r.fecha_inicio)`.

### Capa de Aplicación (`contexts/reservas/application/`)
- **`reserva_service.py` (`ReservaService`)**:
  - Desacople DDD mediante `RecursoApplicationService` inyectado como `catalogo_service`.
  - `crear_reserva(datos, ahora=None)`: Valida estado del recurso, ventana de creación (no pasado con 5 min de tolerancia, máx. 30 días de anticipación), conflicto con préstamos en curso (`_verificar_conflicto_prestamos_en_curso`), superposición con reservas confirmadas (con `dias_habiles_colchon`) y confirma (si `DISPONIBLE`) o encola en `PENDIENTE` (si `EN_USO`).
  - `cancelar_reserva(id_reserva)`: Cancela la reserva solicitada.
  - `resolver_pendientes_por_recurso(id_recurso, estado_recurso_actual)`: Invocada desde `PrestamoService` cuando cambia la disponibilidad del recurso; promueve la cola `PENDIENTE` por reputación saltando sancionados o cancela pendientes si el recurso queda inhabilitado.
  - `convertir_a_prestamo(id_reserva, ahora=None)`: Sincroniza vencimientos, valida ventana operativa `inicio - 1h <= ahora <= min(inicio + 30m, fin)` y delega en `PrestamoService`.
  - Sincronización automática en consultas (`obtener_por_usuario`, `obtener_todas`, `obtener_cola_espera`, `contar_reservas_activas_usuario`): transiciona `PENDIENTE → VENCIDA` (sin sanción) y `CONFIRMADA → VENCIDA` (con sanción única `INASISTENCIA_RESERVA`, sin promoción de cola).

### Capa de Presentación y Frontend
- **`presentation/reserva_controller.py`**:
  - Endpoints `/reservas`, `/reservas/usuario/{id_usuario}`, `/reservas/recurso/{id_recurso}/cola`, `PATCH /reservas/{id}/confirmar`, `POST /reservas/{id}/prestamo` y `PATCH /reservas/{id}/cancelar`.
- **`frontend/src/features/reservas/pages/MisReservasPage.jsx`**:
  - Formulario de solicitud (que lee `?recursoId=` si el usuario vino desde el catálogo), alerta informativa cuando una reserva queda en cola de espera por reputación, y tabla de acciones diferenciada por rol (`esGestion`).
  - Opciones de recursos no operativos (`MANTENIMIENTO` / `FUERA_DE_SERVICIO`) deshabilitadas en el selector (`— (No disponible para reservas)`).
  - Validaciones locales antes de envío (duración 1h a 7d, L–V 08:00 a 20:00, inicio máx. 19:30) y texto informativo de políticas operativas.

---

## 4. Limitaciones conocidas

- **Sincronización síncrona sin worker en segundo plano:** el paso a `VENCIDA` (y la sanción `INASISTENCIA_RESERVA` para `CONFIRMADA`) se ejecuta de forma síncrona al consultar reservas/colas o al intentar convertir/operar, no mediante tareas programadas (cron).
- **Sin bloqueo exclusivo de stock por reserva futura:** al crear una reserva se verifica que el recurso no esté en `MANTENIMIENTO` ni `FUERA_DE_SERVICIO`, pero no se cambia el estado del recurso a «reservado» (el catálogo solo tiene `DISPONIBLE`, `EN_USO`, `MANTENIMIENTO` y `FUERA_DE_SERVICIO`).
- **Dependencias de código:** `ReservaService` importa `PrestamoService` y `NivelReputacion`; las referencias de datos siguen siendo solo por ID.
