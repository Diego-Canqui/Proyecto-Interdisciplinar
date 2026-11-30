# Contexto 2: Catálogo de Recursos (`catalogo`)

**Responsable:** Integrante 2 (Rodrigo)  
**Backend:** `backend/src/prestamos_recursos/contexts/catalogo/`  
**Frontend:** `frontend/src/features/catalogo/`  
**Schema BD:** `catalogo`

---

## 1. Qué se implementó en este contexto

1. **Gestión completa de recursos (`Recurso`):**
   - Creación de nuevos recursos institucionales (equipos de cómputo, multimedia, laboratorio y libros).
   - Búsqueda por texto libre (`filtro`) que filtra por nombre, descripción o categoría.
   - Actualización de los datos del recurso y su ficha técnica (`PUT /recursos/{id_recurso}`).
2. **Ficha Técnica adaptable como Value Object (`FichaTecnica`, Spec 009):**
   - Cada recurso almacena atributos físicos opcionales (`marca`, `modelo`, `numero_serie` con restricción `UNIQUE` nullable, `color`), atributos requeridos (`estado_fisico`, `foto_url`) y un campo JSON flexible **`especificaciones`** adaptado a la categoría (por ejemplo, Autor/Editorial/ISBN/Edición para libros; Procesador/RAM/Almacenamiento para cómputo).
   - Endpoint específico para consultar la ficha técnica detallada (`GET /recursos/{id_recurso}/ficha-tecnica`), que además expone **`disponible_desde`** cuando el recurso está `EN_USO` (calculado con `dias_habiles_colchon` y feriados).
3. **Control de Disponibilidad y Estados Operativos (`EstadoRecurso`):**
   - Consulta de disponibilidad inmediata (`GET /recursos/{id_recurso}/disponibilidad`).
   - Cambio de estado operativo (`PATCH /recursos/{id_recurso}/estado`) entre `DISPONIBLE`, `EN_USO`, `MANTENIMIENTO` y `FUERA_DE_SERVICIO`.
4. **Interfaz de usuario (`/recursos`):**
   - Buscador con filtro en tiempo real, listado de tarjetas con insignias de color según el estado, vista maestro-detalle con pestañas (**Ficha técnica** e **Historial de préstamos del recurso** para gestión, vía `GET /prestamos/recursos/{id_recurso}/historial`), formulario de alta/edición adaptable por categoría (ocultando marca/modelo/serie/color para libros), selector de cambio de estado para gestión y enlace directo para reservar (`/reservas?recursoId=...`) exclusivo para solicitantes (Spec 006).


---

## 2. Políticas y Reglas de Negocio del Módulo

### Política 1: Integridad de Datos y Ficha Técnica Adaptable (Spec 009)
- Ningún recurso puede crearse sin una `FichaTecnica` válida (`ficha_tecnica.es_valida()`, validada en `RecursoApplicationService.crear_recurso`; si no lo es, el endpoint responde `400`).
- En la ficha técnica:
  - Son **obligatorios**: `estado_fisico` (no vacío) y `especificaciones` (objeto `dict` persistido como JSON en `catalogo.recursos`; `foto_url` también es requerido en DTO/BD, pudiendo ser cadena vacía).
  - Son **opcionales**: `marca`, `modelo`, `numero_serie` y `color` (`str | None = None`, normalizando cadenas vacías a `None`), pensados para que categorías como **Libro** no exijan datos de hardware.
- El `numero_serie` conserva restricción `UNIQUE` nullable en `catalogo.recursos` para impedir duplicar el mismo bien físico cuando aplica.
- **Política de día colchón (`dias_habiles_colchon`, rango `0..7`, por defecto `0` en dominio):**
  - `0`: recursos de alto valor (cómputo, multimedia, laboratorio) cuyo préstamo es de **uso exclusivo dentro de la infraestructura** de la institución (sin día colchón).
  - `1+`: recursos de **préstamo a domicilio** (como los libros en `db/seed.sql`, configurados con `1`), que reservan un margen de días hábiles (lunes a viernes, excluyendo feriados de diciembre: 8, 9 y 25 de diciembre) tras cada préstamo o reserva.
- **Cálculo de `disponible_desde`:** En `GET /recursos` y `GET /recursos/{id}/ficha-tecnica`, cuando un recurso está `EN_USO`, el controlador consulta a `PrestamoService.obtener_disponible_desde_recurso` y suma `dias_habiles_colchon` en zona `America/Lima` (saltando fines de semana y feriados) para informar la próxima fecha disponible.
- **Criterios de inspección por categoría (Spec 009):** Los checklists dinámicos de entrega ya están implementados en el contexto `prestamos` (`plantilla_checklist.py`, 5 plantillas según la categoría del recurso expuesta por `RecursoApplicationService`).

### Política 2: Ciclo de Estados Operativos (`EstadoRecurso`)
Todo recurso se encuentra siempre en uno de estos 4 estados:
- **`DISPONIBLE`**: El recurso está en almacén y en condiciones óptimas para ser reservado y prestado.
- **`EN_USO`**: El recurso tiene un préstamo activo/entregado en curso.
- **`MANTENIMIENTO`**: El recurso no puede prestarse porque está en revisión técnica (por ejemplo, cuando en la devolución de un préstamo se reportan daños físicos).
- **`FUERA_DE_SERVICIO`**: El recurso fue dado de baja o presenta daño irreparable.

### Política 3: Regla de Disponibilidad y Conexión con Préstamos y Reservas (Spec 007)
- Un recurso solo reporta `disponible = True` en `GET /recursos/{id}/disponibilidad` cuando su estado es exactamente `EstadoRecurso.DISPONIBLE` (`estado == DISPONIBLE`). `PrestamoService.solicitar_prestamo` también exige `DISPONIBLE` al iniciar el préstamo.
- **Validación del estado operativo al reservar (Spec 007):**
  - Al solicitar una reserva, `ReservaService` consulta a `RecursoApplicationService`. Se admiten solicitudes de reserva si el recurso está en **`DISPONIBLE`** o **`EN_USO`** (en este último caso para fechas futuras o cola de espera).
  - Si el recurso está en **`MANTENIMIENTO`** o **`FUERA_DE_SERVICIO`**, el sistema rechaza la reserva con `409 Conflict` (`"el recurso no admite reservas por encontrarse en mantenimiento o fuera de servicio"`).
- **Ventana de inicio de préstamo:** La conversión de reserva confirmada en préstamo se realiza dentro de la ventana `fecha_inicio - 1 hora <= ahora <= min(fecha_inicio + 30 minutos, fecha_fin)` (`409 Conflict` fuera de ventana).
- **Transiciones automáticas desde el contexto `prestamos`:**
  - Cuando un gestor convierte una reserva en préstamo (`PrestamoService.solicitar_prestamo`), verifica que el recurso esté en catálogo y lo pasa a **`EN_USO`**.
  - Cuando se procesa la devolución (`PrestamoService.procesar_devolucion_detallada`):
    - Si `tipo_dano == NINGUNO`: el recurso vuelve a **`DISPONIBLE`** y la garantía asociada se libera automáticamente (`LIBERADA` con `fecha_liberacion`).
    - Si `tipo_dano == DANO_PARCIAL`: el recurso pasa automáticamente a **`MANTENIMIENTO`** y la garantía queda retenida (`RETENIDA`).
    - Si `tipo_dano == DANO_TOTAL`: el recurso pasa automáticamente a **`FUERA_DE_SERVICIO`** y la garantía queda retenida (`RETENIDA`).
  - Cuando un préstamo en estado `POR_ENTREGAR` (aún no entregado físicamente) es cancelado en ventanilla (`PrestamoService.cancelar_prestamo`), el recurso vuelve automáticamente de `EN_USO` a **`DISPONIBLE`** sin penalizar la reputación (Spec 006). Si el préstamo `POR_ENTREGAR` expira automáticamente por inasistencia (Spec 010), pasa a `CANCELADO` y solo libera el recurso a **`DISPONIBLE`** si este se encuentra en `EN_USO` (sin sobrescribir `MANTENIMIENTO` ni `FUERA_DE_SERVICIO`).

---

## 3. Guía de Código que debes dominar para la exposición

### Capa de Dominio (`contexts/catalogo/domain/`)
- **`entities/recurso.py` (`Recurso`)**:
  - Dataclass del Aggregate Root con `nombre`, `descripcion`, `categoria`, `estado` y `ficha_tecnica`.
  - `marcar_disponible()`: Pone el recurso en `DISPONIBLE`; lanza `ValueError` si está `FUERA_DE_SERVICIO`.
  - `marcar_no_disponible()`: Pone el recurso en `EN_USO`.
  - `actualizar_estado(nuevo_estado: EstadoRecurso)`: Valida (`TypeError`) que sea un `EstadoRecurso` y actualiza la entidad.
  - La validación de que `nombre`, `categoria` y la ficha sean válidos se hace en `RecursoApplicationService.crear_recurso` (con `FichaTecnica.es_valida()`).
- **`value_objects/ficha_tecnica.py` (`FichaTecnica`)**:
  - Value Object inmutable (`@dataclass(frozen=True)`) con `marca`, `modelo`, `numero_serie` y `color` opcionales (normalizados a `None`), `estado_fisico`, `foto_url` y `especificaciones: dict`. Su método `es_valida()` exige `estado_fisico` no vacío y `especificaciones` de tipo `dict`.
- **`enums/estado_recurso.py` (`EstadoRecurso`)**:
  - Define los 4 estados: `DISPONIBLE`, `EN_USO`, `MANTENIMIENTO`, `FUERA_DE_SERVICIO`.
- **`repositories/recurso_repository.py` (`RecursoRepository`)**:
  - Contrato abstracto del repositorio (`guardar`, `obtener_por_id`, `buscar`, `actualizar_estado`).

### Capa de Aplicación (`contexts/catalogo/application/`)
- **`services.py` (`RecursoApplicationService`)**:
  - `crear_recurso(...)`: Construye el Value Object `FichaTecnica`, valida `es_valida()`, instancia la entidad `Recurso` en estado `DISPONIBLE` y la guarda en el repositorio.
  - `buscar(filtro)`: Devuelve la lista de `RecursoDTO` que coinciden con el término buscado.
  - `consultar_disponibilidad(id_recurso)` y `obtener_ficha_tecnica(id_recurso)`.
  - `actualizar_recurso(...)` y `actualizar_estado(id_recurso, nuevo_estado)`.

### Capa de Infraestructura (`contexts/catalogo/infrastructure/`)
- **`models/recurso_model.py` (`RecursoModel`)**: Modelo SQLAlchemy mapeado a la tabla `catalogo.recursos`.
- **`repositories/sql_recurso_repository.py` (`SqlRecursoRepository`)**: Implementa las consultas SQL (incluyendo `ILIKE` para búsqueda por nombre, descripción o categoría) usando `session.flush()` conforme a la política de transacciones D13.

### Capa de Presentación y Frontend
- **`presentation/recurso_controller.py`**:
  - `GET /recursos` (búsqueda), `POST /recursos` (crear), `GET /recursos/{id}/disponibilidad`, `GET /recursos/{id}/ficha-tecnica`, `PUT /recursos/{id}` y `PATCH /recursos/{id}/estado`.
- **`frontend/src/features/catalogo/pages/BuscarRecursosPage.jsx`** y **`components/HistorialRecursoPanel.jsx`**:
  - Carga el catálogo y el perfil del usuario. Si el usuario tiene rol `GESTOR_ALMACEN` o `ADMINISTRADOR_SISTEMA`, habilita el formulario **"Registrar nuevo recurso"** (con `especificaciones` sugeridas por categoría y ocultación de marca/modelo/serie/color para `Libro`), el selector **"Cambiar estado operativo"** y la pestaña **Historial de préstamos** del recurso (`GET /prestamos/recursos/{id}/historial`), y oculta el bloque de solicitud de reserva por segregación de funciones. Para usuarios con rol solicitante (`!esGestion`), muestra el botón «Solicitar Reserva de este Recurso» que redirige a `/reservas?recursoId=...` cuando el recurso está en `DISPONIBLE` o `EN_USO` (indicando `disponible_desde` si está en uso), y muestra alerta de aviso si está en `MANTENIMIENTO` o `FUERA_DE_SERVICIO` (Spec 007 / Spec 009).

