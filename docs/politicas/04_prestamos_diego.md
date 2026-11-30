# Contexto 4: Gestión de Préstamos, Garantías y Checklists (`prestamos`)

**Responsable:** Integrante 4 (Diego Villanueva)  
**Backend:** `backend/src/prestamos_recursos/contexts/prestamos/`  
**Frontend:** `frontend/src/features/prestamos/`  
**Schema BD:** `prestamos`

---

## 1. Qué se implementó en este contexto

1. **Creación de Préstamo desde Reserva Confirmada (`solicitar_prestamo`):**
   - Verificación en el catálogo de que el recurso exista y su estado sea `DISPONIBLE`.
   - Creación del agregado `Prestamo` en estado `POR_ENTREGAR` y actualización automática del recurso en el catálogo a `EN_USO`.
2. **Flujo de Entrega Física, Cancelación en Ventanilla y Expiración (`Garantia` + `Checklist` de salida, Spec 006 / Spec 010):**
   - Mientras el préstamo está en estado `POR_ENTREGAR` (aún en ventanilla y no entregado físicamente), el gestor puede formalizar la entrega o **cancelar el préstamo en ventanilla** (`POST /prestamos/{id}/cancelar`) si el solicitante no asiste o desiste (dentro del límite de recogida), pasando el préstamo a `CANCELADO` y liberando el recurso a `DISPONIBLE` en el catálogo sin penalizar la reputación. Si supera `min(fecha_inicio + 30 minutos, fecha_fin)` sin entrega física, al consultarse o intentarse mutar expira automáticamente a `CANCELADO`, libera el recurso solo si está `EN_USO` y aplica una única sanción `INASISTENCIA_RESERVA`.
   - Registro de la garantía institucional (`CARNET_UNIVERSITARIO`, `DOCUMENTO_IDENTIDAD`, `DEPOSITO_ECONOMICO`, `OTRO`) junto con el Value Object `CompromisoResponsabilidad` (contenido del acuerdo, firma, fecha y nombre del testigo/operador).
   - Registro y confirmación del `Checklist` técnico de salida (`ESTADO_INICIAL`) con **plantillas dinámicas por categoría de recurso** (Spec 009, 5 plantillas: electrónica/cómputo, audio/video, libros, laboratorio y genérica, expuestas en `GET /prestamos/{id_prestamo}/checklist-plantilla` y consumidas en `VentanillaPage.jsx`), observaciones y evidencia fotográfica.
   - Transición del préstamo a `ENTREGADO` registrando **`fecha_entrega_real`**, y premio automático en la reputación del usuario si recogió puntualmente.

3. **Flujo de Devolución Diferenciada con Inspección de Retorno (`procesar_devolucion_detallada`, Spec 009):**
   - Registro de **`fecha_devolucion_real`** y cálculo automático de puntualidad exacta (`es_devolucion_puntual`) y días de retraso respecto a `fecha_fin`.
   - Registro del `Checklist` de retorno (`ESTADO_DEVOLUCION`) indicando observaciones, fotos y evaluación diferenciada de daños (`TipoDanoDevolucion`: `NINGUNO`, `DANO_PARCIAL` o `DANO_TOTAL` con `monto_dano > 0` obligatorio).
   - Integración directa con `catalogo`, `reservas` e `identidad_reputacion`: actualiza el recurso (`DISPONIBLE`, `MANTENIMIENTO` o `FUERA_DE_SERVICIO`), libera o retiene la garantía, notifica la disponibilidad a `ReservaService.resolver_pendientes_por_recurso` y premia o sanciona al usuario según puntualidad y tipo de daño.
4. **Consulta de Inspecciones (`consultar_inspecciones`):**
   - Endpoint y modal en la UI para que tanto el estudiante como el gestor puedan consultar la garantía y los checklists inicial y de retorno de cualquier préstamo.

---

## 2. Políticas y Reglas de Negocio del Módulo

### Política 1: Ciclo de Estados del Préstamo (`EstadoPrestamo`)
Un préstamo pasa por los siguientes estados:
- **`POR_ENTREGAR`**: Creado a partir de una reserva confirmada; el recurso ya está reservado como `EN_USO` esperando la formalización en ventanilla.
- **`ENTREGADO`**: El usuario ya dejó su garantía y el gestor confirmó el checklist de salida; el bien está físicamente en custodia del usuario.
- **`DEVUELTO`**: El bien fue recibido de vuelta en almacén y pasó la inspección de retorno.
- **`VENCIDO`**: Préstamo que ya estaba `ENTREGADO` y superó su `fecha_fin` sin haber sido devuelto (sincronizado automáticamente al consultarse).
- **`CANCELADO`**: Cancelado en ventanilla mientras estaba en estado `POR_ENTREGAR`, o expirado automáticamente por inasistencia tras superar `min(fecha_inicio + 30 minutos, fecha_fin)` sin entrega física.

### Política 2: Requisitos de Entrega Física, Cancelación en Ventanilla y Expiración (Spec 006 / Spec 010)
- Solo un préstamo en estado `POR_ENTREGAR` puede iniciar y completar el proceso de entrega o ser cancelado en ventanilla.
- **Cancelación de préstamo en ventanilla (`POST /prestamos/{id}/cancelar`):**
  - Si el prestatario no se presenta o desiste de recoger el recurso dentro del límite de recogida, el personal de gestión ejecuta la cancelación.
  - El préstamo pasa a estado `CANCELADO` y el recurso en el catálogo pasa automáticamente de `EN_USO` a **`DISPONIBLE`** sin aplicar sanciones en reputación.
  - Si el préstamo ya está en estado `ENTREGADO`, `DEVUELTO`, `VENCIDO` o `CANCELADO`, o si ya expiró su límite de recogida (caso en el que primero se sincroniza la expiración con sanción `INASISTENCIA_RESERVA`), la operación se rechaza con `409 Conflict`.
- **Expiración automática por inasistencia (`POR_ENTREGAR → CANCELADO`):**
  - El límite de recogida es `min(fecha_inicio + 30 minutos, fecha_fin)`.
  - Si se supera dicho límite sin entrega física, al consultar o intentar mutar el préstamo pasa automáticamente a `CANCELADO`, libera el recurso a `DISPONIBLE` únicamente si se encuentra en `EN_USO` (sin sobrescribir `MANTENIMIENTO` ni `FUERA_DE_SERVICIO`) y aplica una única sanción `INASISTENCIA_RESERVA` (respetando excepciones académicas vigentes).
- **Formalización de entrega (`completar_entrega`):**
  - Para marcar un préstamo como `ENTREGADO` es obligatorio:
    1. Que exista un `Checklist` de tipo `ESTADO_INICIAL` confirmado (`checklist.completo == True`).
    2. Que exista una `Garantia` asociada en estado `REGISTRADA` con un `CompromisoResponsabilidad` válido (`contenido` y `firma_url` no vacíos validados en dominio, y `testigo` no vacío validado en los DTOs del controlador).
  - **Premio por recogida puntual:** Si la fecha de entrega es menor o igual a la fecha de inicio pactada (`hoy.date() <= fecha_inicio.date()` en UTC), se invoca `reputacion_service.premiar_entrega_puntual(usuario_id)` (+10 pts).

### Política 3: Recepción Física, Retrasos, Daños Diferenciados y Ciclo de Vida de la Garantía (Spec 007 / Spec 009)
- Solo el personal de gestión (`GESTOR_ALMACEN` y `ADMINISTRADOR_SISTEMA`) puede registrar la devolución (`POST /prestamos/{id}/devolucion`).
- **Segregación de acciones en UI (Spec 006 / Spec 010):** En la pantalla `/ventanilla` (y en el listado de préstamos), el botón «📥 Registrar Devolución» únicamente se muestra cuando el préstamo se encuentra en estado `ENTREGADO` o `VENCIDO`. Para préstamos en estado `POR_ENTREGAR` («Por entregar»), se muestran exclusivamente «📋 Realizar Entrega» y «✕ Cancelar Préstamo». En `/historial`, el filtro «En curso» incluye `POR_ENTREGAR`, `ENTREGADO` y `VENCIDO`.
- Un préstamo ya `DEVUELTO` o `CANCELADO` no puede volver a devolverse (responde `409 Conflict`).
- Al procesar la devolución (`procesar_devolucion_detallada`):
  1. **Fechas reales, puntualidad y retraso:** Se persiste `fecha_devolucion_real` en `prestamos.prestamos`. El retraso en días se calcula como `max(0, (fecha_devolucion.date() - fecha_fin.date()).days)` en UTC; la puntualidad exacta (`es_devolucion_puntual`) exige `fecha_devolucion_real <= fecha_fin` en UTC.
  2. **Estado del recurso y ciclo de vida de la garantía según `TipoDanoDevolucion`:**
     - `NINGUNO`: el recurso vuelve a **`DISPONIBLE`** y la garantía pasa automáticamente a **`LIBERADA`** registrando `fecha_liberacion`.
     - `DANO_PARCIAL`: el recurso pasa automáticamente a **`MANTENIMIENTO`** y la garantía queda **`RETENIDA`** (`fecha_liberacion = None`).
     - `DANO_TOTAL` (exige `monto_dano > 0`; responde `422 Unprocessable Entity` si falta o es `<= 0`): el recurso pasa automáticamente a **`FUERA_DE_SERVICIO`** y la garantía queda **`RETENIDA`**.
  3. **Impacto en reputación (`identidad_reputacion`):**
     - Si `tipo_dano == DANO_PARCIAL`: aplica sanción **`DANO_PARCIAL`** (−30 pts, deuda $50, 30 días de bloqueo).
     - Si `tipo_dano == DANO_TOTAL`: aplica automáticamente sanción **`DANO_TOTAL`** (−100 pts, deuda = `monto_dano`, 60 días de bloqueo).
     - Si `dias_retraso > 0`: aplica sanción **`TARDANZA`** (−10 pts, deuda $0; gracia de 1 día sin bloqueo; desde 2 días, 1 día de bloqueo por día de retraso).
     - Si `es_devolucion_puntual == True` (`fecha_devolucion_real <= fecha_fin`) y `tipo_dano == NINGUNO`: premia al usuario con **`premiar_devolucion_puntual`** (**+10 puntos**, tope 1000). Si se devuelve el mismo día calendario pero después de la hora `fecha_fin` (`dias_retraso == 0`, `puntual == False`), no hay sanción de tardanza pero tampoco bono de +10 pts.

### Política 4: Ausencia de Prórrogas y Renovaciones (Spec 010)
- No existen prórrogas ni renovaciones de préstamos: todo préstamo debe devolverse dentro del plazo pactado (`fecha_fin`) o pasar a `VENCIDO` si ya fue entregado.
- Se eliminaron por completo los métodos de dominio (`solicitar_prorroga`, `renovar`), el servicio `renovar_prestamo` y el endpoint `POST /prestamos/{id}/renovar`.

### Política 5: Horario de Atención y Ventana de Conversión (Spec 007 / Spec 010)
- **Horario de atención institucional:** El horario institucional configurado es lunes a viernes de **08:00 a 20:00** en zona **`America/Lima`** (`config.zona_horaria_negocio`), validado estrictamente al crear reservas en `reservas`; en ventanilla de `prestamos` no se bloquea por hora el registro de entregas o devoluciones.
- **Ventana operativa de conversión:** Un préstamo solo puede iniciarse a partir de una reserva confirmada dentro del intervalo `fecha_inicio - 1 hora <= ahora <= min(fecha_inicio + 30 minutos, fecha_fin)` (`409 Conflict` fuera de dicha ventana).


---

## 3. Guía de Código que debes dominar para la exposición

### Capa de Dominio (`contexts/prestamos/domain/`)
- **`entities/prestamo.py` (`Prestamo`)**:
  - `marcar_entregado(fecha_entrega=None)`: Pasa de `POR_ENTREGAR` a `ENTREGADO` y persiste `fecha_entrega_real`.
  - `vencer(fecha_actual=None)`: Exige estado `ENTREGADO` y cambia a `VENCIDO` (rechaza `POR_ENTREGAR`, `DEVUELTO`, `CANCELADO` y `VENCIDO`).
  - `cancelar(motivo)`: Exige estrictamente estado `POR_ENTREGAR`; pasa a `CANCELADO` (Spec 006). Si ya fue entregado o devuelto, lanza `ValueError`.
  - `limite_recogida()`: Retorna `min(fecha_inicio + 30 minutos, fecha_fin)` en UTC.
  - `calcular_dias_retraso(fecha_referencia)`, `es_devolucion_puntual(fecha_devolucion)` y `devolver(fecha_devolucion)`: Cambia el estado a `DEVUELTO`, persiste `fecha_devolucion_real` y retorna los días de mora.
- **`services/plantilla_checklist.py`** y **`enums/tipo_dano_devolucion.py` (`TipoDanoDevolucion`)**:
  - Define las 5 plantillas dinámicas de checklist por categoría de recurso y los 3 niveles de daño (`NINGUNO`, `DANO_PARCIAL`, `DANO_TOTAL`).
- **`entities/garantia.py` (`Garantia`)** y **`value_objects/compromiso_responsabilidad.py` (`CompromisoResponsabilidad`)**:
  - Validan la firma, el testigo y gestionan el ciclo de vida de la garantía (`PENDIENTE` → `REGISTRADA` → `LIBERADA` / `RETENIDA`): nace con `fecha_registro`, pasa a `LIBERADA` con `fecha_liberacion` mediante `liberar()` cuando no hay daños, o a `RETENIDA` (`fecha_liberacion = None`) mediante `retener()` ante daños físicos (Spec 007).
- **`entities/checklist.py` (`Checklist`)**:
  - `agregar_item(observaciones, fotos_urls)` y `confirmar()` (`completo = True`). Soporta `TipoChecklist.ESTADO_INICIAL` y `TipoChecklist.ESTADO_DEVOLUCION`.

### Capa de Aplicación (`contexts/prestamos/application/`)
- **`prestamo_service.py` (`PrestamoService`)**:
  - Desacoplamiento DDD con `catalogo_service: RecursoApplicationService` inyectado para validar y transicionar estados en catálogo.
  - `solicitar_prestamo(...)`: Valida existencia en catálogo, guarda el `Prestamo` en `POR_ENTREGAR` y cambia el recurso a `EN_USO`.
  - `cancelar_prestamo(id_prestamo, motivo)`: Sincroniza expiración; si sigue `POR_ENTREGAR`, cancela, guarda el cambio y libera automáticamente el recurso en catálogo a `DISPONIBLE` sin sancionar la reputación (Spec 006 / Spec 010).
  - `contar_prestamos_en_curso(id_usuario)`: Sincroniza estados y cuenta cuántos préstamos del usuario se encuentran en estado `POR_ENTREGAR`, `ENTREGADO` o `VENCIDO` para el límite de operaciones simultáneas y la eliminación segura de usuarios (Spec 006 / Spec 010).
  - Sincronización automática en consultas y mutaciones sensibles: `POR_ENTREGAR → CANCELADO` tras `limite_recogida()` (libera recurso solo si `EN_USO` y aplica sanción única `INASISTENCIA_RESERVA`) y `ENTREGADO → VENCIDO` tras `fecha_fin`.
  - `completar_entrega(...)` (y los pasos `iniciar_entrega`, `agregar_item_checklist`, `confirmar_entrega`, `finalizar_entrega`): Ejecutan el ciclo completo de garantía + checklist inicial y premian puntualidad (+10 pts).
  - `obtener_plantilla_checklist(id_prestamo)`: Resuelve la plantilla dinámica según la categoría del recurso vía `RecursoApplicationService`.
  - `procesar_devolucion_detallada(id_prestamo, observaciones_retorno, fotos_urls, tipo_dano, monto_dano)`: Registra la devolución y `fecha_devolucion_real`, guarda el checklist de retorno, actualiza el estado del recurso (`DISPONIBLE`, `MANTENIMIENTO` o `FUERA_DE_SERVICIO`), libera o retiene la garantía, notifica a `ReservaService` y llama a `ReputacionService` (Spec 007 / Spec 009).
  - `consultar_inspecciones(id_prestamo)`: Devuelve el resumen de garantía (incluyendo `fecha_liberacion`), checklist inicial y checklist de devolución.

### Capa de Infraestructura (`contexts/prestamos/infrastructure/`)
- **`repositories/sql_checklist_repository.py`**, **`sql_garantia_repository.py`** y **`sql_prestamo_repository.py`**:
  - Implementan `session.flush()` (D13) y aseguran la copia de listas en colecciones mutables (como `fotos_urls`) para garantizar la persistencia íntegra de inspecciones y garantías en PostgreSQL y SQLite (Spec 006).

### Capa de Presentación y Frontend
- **`presentation/prestamo_controller.py`**:
  - Endpoints bajo `/prestamos`: `GET /prestamos` (listado global para gestión), `GET /{id_prestamo}/checklist-plantilla` (plantilla dinámica por categoría), `/entrega/completar`, `/inspeccion`, `/devolucion` (protegido con `require_roles`), `POST /{id_prestamo}/cancelar` (cancelación en ventanilla para gestión, Spec 006), `/usuarios/{id}/historial` (titular o gestión) y `GET /recursos/{id_recurso}/historial` (solo gestión).
- **`frontend/src/features/prestamos/pages/VentanillaPage.jsx` y `HistorialPage.jsx`**:
  - Ventanilla de préstamos con acciones segregadas por estado (en `POR_ENTREGAR` muestra «📋 Realizar Entrega» y «✕ Cancelar Préstamo»; en `ENTREGADO` y `VENCIDO` muestra «📥 Registrar Devolución»), filtro por estado incluyendo `POR_ENTREGAR` («Por entregar») y `CANCELADO`, filtro «En curso» en `/historial` incluyendo `POR_ENTREGAR`, `ENTREGADO` y `VENCIDO`, desplazamiento automático (`scrollIntoView`) al abrir paneles, formulario modal de **Inspección de Salida (checklist dinámico) y Garantía**, formulario de **Inspección de Retorno con selección de tipo de daño (`NINGUNO`, `DANO_PARCIAL`, `DANO_TOTAL` + monto)**, y visor de **Checklist y Garantía** mostrando `Fecha liberación` si fue liberada (Spec 007 / Spec 009 / Spec 010).

---

## 4. Trabajo futuro y limitaciones conocidas

- **Persistencia estructurada de ítems del checklist:** aunque el checklist de salida ya se genera dinámicamente en 5 plantillas según la categoría del recurso, los ítems verificados se persisten consolidados como texto en `Checklist.observaciones`.
- **Cálculo de retraso en UTC:** `calcular_dias_retraso` compara fechas calendario en UTC; una devolución cercana a la medianoche local puede contabilizar un día adicional.
