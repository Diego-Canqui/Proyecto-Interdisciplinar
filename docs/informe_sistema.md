# Informe del Sistema: Gestión de Préstamos de Recursos

**Universidad Nacional de San Agustín de Arequipa (UNSA)**  
**Escuela Profesional de Ciencia de la Computación (EPCC)**  
**Integrantes:**
- Diego Canqui Ecos (Líder de Proyecto — Identidad y Reputación + Integración)
- Rodrigo Abraham Ramos Mamani (Catálogo de Recursos)
- Johan Diego Huamani Sabina (Gestión de Reservas)
- Diego Mauricio Villanueva Flores (Préstamos, Garantías y Devoluciones)

---

## 1. Descripción General del Sistema

El **Sistema de Gestión de Préstamos de Recursos** es una aplicación web diseñada para administrar de manera integral el inventario de bienes académicos (equipos de cómputo, multimedia, laboratorio y libros), la programación de reservas con lista de espera priorizada, la entrega y recepción física en ventanilla mediante garantías y checklists, y el seguimiento de la reputación de los usuarios dentro de la comunidad universitaria.

### Stack Tecnológico
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt y slowapi.
- **Frontend:** React 18 con Vite y hojas de estilo con tokens de diseño institucional.
- **Base de Datos:** PostgreSQL 16 ejecutado en contenedor Docker, organizado en cuatro esquemas independientes.
- **Calidad y Verificación:** Suite automatizada con Pytest (pruebas unitarias, de integración y end-to-end) y análisis estático con Ruff.

### Datos Configurados para la Demostración
El entorno de base de datos se inicializa de forma reproducible con:
- **48 alumnos** de la clase registrados con correo institucional (`@unsa.edu.pe`).
- **5 docentes** y **2 usuarios de personal administrativo** (además de cuentas base de administrador/gestor y estudiante de prueba).
- **20 artículos** registrados en el catálogo (Cómputo, Multimedia, Laboratorio y Libros).
- **5 artículos prestados actualmente** en estado *En Uso*, con sus respectivas reservas convertidas, préstamos entregados, garantías registradas y checklists iniciales completos.

---

## 2. Arquitectura y Modelo del Sistema

El sistema adopta una arquitectura **Domain-Driven Design (DDD)** dividida en **4 contextos delimitados (*Bounded Contexts*)**, cada uno con su propio esquema aislado en PostgreSQL y estructurado internamente en 4 capas:

1. **Presentation:** controladores REST, validación de datos de entrada y control de acceso por roles y titularidad.
2. **Application:** servicios de aplicación que orquestan los casos de uso y DTOs.
3. **Domain:** entidades, agregados raíz, objetos de valor (*Value Objects*), enumeraciones, servicios de dominio e interfaces de repositorio.
4. **Infrastructure:** modelos ORM y repositorios SQL sobre PostgreSQL.

**Principios clave del modelo:**
- **Aislamiento entre contextos:** los módulos se referencian únicamente por identificador (`usuario_id`, `recurso_id`, `reserva_id`). Toda interacción entre contextos se realiza a través de los servicios de la capa de aplicación, evitando acoplamiento directo o `JOIN` entre esquemas.
- **Integridad transaccional:** cada petición HTTP se ejecuta dentro de una única transacción atómica; si algún paso falla, se revierten todos los cambios.
- **Seguridad:** contraseñas cifradas con *bcrypt*, sesiones mediante tokens JWT (`HS256`), protección contra fuerza bruta y control estricto de roles y titularidad.

---

### 2.1 Evolución del Diagrama de Clases (Antes y Después)

#### Diagrama de Clases — Versión Inicial (Antes)

> **[INSERTAR AQUÍ LA IMAGEN: Diagrama de Clases — Antes]**

---

#### Diagrama de Clases — Versión Final (Después)

> **[INSERTAR AQUÍ LA IMAGEN: Diagrama de Clases — Después]**

#### Principales mejoras incorporadas en el diseño de clases
- **Ficha técnica adaptable y día colchón (`catalogo`):** `FichaTecnica` volvió opcionales `marca`, `modelo`, `numero_serie` y `color` para soportar material bibliográfico, incorporó `especificaciones` (JSON flexible) y `Recurso` incorporó `dias_habiles_colchon` (0 a 7 días hábiles) para diferenciar préstamos en infraestructura vs. a domicilio.
- **Ciclo de estados depurado (`prestamos` y `reservas`):** el estado inicial del préstamo pasó a `POR_ENTREGAR` (reemplazando `ACTIVO`), se eliminaron por completo las prórrogas/renovaciones, se añadieron `fecha_entrega_real` y `fecha_devolucion_real`, y se incorporó `TipoDanoDevolucion` (`NINGUNO`, `DANO_PARCIAL`, `DANO_TOTAL`) junto con plantillas dinámicas de checklist por categoría.
- **Trazabilidad inmutable de reputación (`identidad_reputacion`):** se agregó la entidad inmutable `MovimientoReputacion` y su enumeración `TipoMovimientoReputacion` para auditar cada variación de puntaje.

---

### 2.2 Evolución del Modelo de Datos / Diagrama Extendido (Antes y Después)

#### Modelo de Datos (Diagrama Extendido) — Versión Inicial (Antes)

> **[INSERTAR AQUÍ LA IMAGEN: Diagrama Extendido / Modelo de Datos — Antes]**

---

#### Modelo de Datos (Diagrama Extendido) — Versión Final (Después)

> **[INSERTAR AQUÍ LA IMAGEN: Diagrama Extendido / Modelo de Datos — Después (`docs/architecture/modelo-datos.png`)]**

#### Estructura de esquemas y tablas en PostgreSQL

| Esquema (Bounded Context) | Tablas | Propósito principal |
|---|---|---|
| `identidad_reputacion` | `usuario`, `perfiles_reputacion`, `sancion`, `excepciones_academicas`, `movimientos_reputacion` | Cuentas, roles, puntaje dinámico, sanciones con vencimiento, excepciones y bitácora auditable |
| `catalogo` | `recursos` | Inventario institucional, ficha técnica adaptable (`especificaciones` JSON), estado operativo y `dias_habiles_colchon` |
| `reservas` | `reservas` | Solicitudes programadas, confirmaciones, lista de espera y trazabilidad de conversión a préstamo |
| `prestamos` | `prestamos`, `garantias`, `checklists` | Préstamos con fechas reales de entrega/devolución, garantías con compromiso firmado e inspecciones inicial y de retorno |

---

## 3. Explicación de los Principales Módulos

### 3.1 Módulo de Identidad y Reputación (`identidad_reputacion`)
Administra el acceso al sistema, la gestión de usuarios y el motor de reputación dinámica que incentiva el uso responsable de los recursos:
- **Autenticación y gestión de usuarios:** registro seguro con validación de contraseñas, inicio de sesión con JWT y control de acceso para 5 roles (*Estudiante*, *Docente*, *Personal Administrativo*, *Gestor de Almacén* y *Administrador del Sistema*). Incluye administración jerárquica de cuentas, cambio de rol, activación/desactivación inmediata y eliminación segura (bloqueada si existen operaciones activas).
- **Motor de reputación dinámica:** cada usuario inicia con 500 puntos (escala 0–1000) y se clasifica en cuatro niveles (*Bajo*, *Normal*, *Bueno* y *Excelente*) que determinan su prioridad en la lista de espera y su cupo máximo de operaciones simultáneas (1, 2, 3 o 5).
- **Bonificaciones, sanciones y excepciones:** premia con +10 puntos la recogida puntual y la devolución puntual sin daños; aplica sanciones tipificadas con fecha de vencimiento obligatoria (*Tardanza*, *Inasistencia a reserva*, *Daño parcial* y *Daño total*) y permite registrar o anular excepciones académicas vigentes que cubren tardanzas e inasistencias (nunca daños).
- **Bitácora de auditoría y CSV:** registra de forma inmutable cada variación real de puntaje con su motivo y recurso asociado, con exportación en formato CSV (individual y global) desde el panel maestro-detalle de gestión (`/gestion-reputacion`).

### 3.2 Módulo de Catálogo de Recursos (`catalogo`)
Centraliza el inventario físico de la institución y controla la disponibilidad operativa de cada bien:
- **Ficha técnica adaptable:** soporta atributos técnicos opcionales (*marca*, *modelo*, *número de serie* único, *color*) y un campo flexible de *especificaciones* que se adapta automáticamente a cada categoría (equipos de cómputo, multimedia, laboratorio y libros).
- **Estados operativos y día colchón:** gestiona los estados *Disponible*, *En Uso*, *Mantenimiento* y *Fuera de Servicio*, además del parámetro `dias_habiles_colchon` (0 para equipos de uso en infraestructura y 1+ para libros a domicilio) y el cálculo de la fecha estimada de próxima disponibilidad (`disponible_desde`).
- **Consulta y trazabilidad (`/recursos`):** buscador en tiempo real por nombre, descripción o categoría, formulario de alta/edición adaptable para gestión, cambio de estado operativo e historial completo de préstamos del recurso.

### 3.3 Módulo de Gestión de Reservas (`reservas`)
Coordina la programación de turnos, valida el calendario institucional y gestiona la lista de espera priorizada:
- **Validaciones operativas:** exige horario hábil de lunes a viernes entre 08:00 y 20:00 (hora local `America/Lima`, inicio máximo 19:30, excluyendo los feriados de diciembre 8, 9 y 25), duración de 1 hora a 7 días, anticipación máxima de 30 días, respeto del día colchón, cupo simultáneo por reputación y ausencia de sanciones bloqueantes.
- **Autoconfirmación y lista de espera:** rechaza cruces con reservas confirmadas o préstamos en curso; confirma automáticamente cuando el recurso está *Disponible* y encola en estado *Pendiente* cuando está *En Uso* sin cruce.
- **Algoritmo de prioridad y promoción:** ordena la lista de espera priorizando primero el mayor puntaje de reputación y desempatando por orden de solicitud. Al liberarse un recurso desde préstamos, promueve automáticamente a los candidatos elegibles sin sanciones.
- **Ventana de recogida y vencimiento:** permite convertir una reserva confirmada en préstamo desde 1 hora antes hasta 30 minutos después de la hora de inicio; pasado ese límite, vence automáticamente y aplica sanción por inasistencia.

### 3.4 Módulo de Préstamos, Ventanilla y Devoluciones (`prestamos`)
Controla la entrega física en ventanilla, la custodia del recurso, las inspecciones técnicas y la devolución:
- **Ventanilla de entrega (`/ventanilla`):** al iniciar un préstamo desde una reserva confirmada, este nace en estado *Por Entregar* y marca el recurso *En Uso*. Para completar la entrega física (*Entregado*, registrando `fecha_entrega_real`) exige registrar una **Garantía** con compromiso de responsabilidad firmado y confirmar un **Checklist inicial dinámico** según la categoría del recurso (5 plantillas).
- **Cancelación y expiración en ventanilla:** permite cancelar un préstamo *Por Entregar* dentro de los 30 minutos de tolerancia liberando el recurso sin sanción; si supera los 30 minutos sin entrega física, expira automáticamente a *Cancelado*, libera el recurso y aplica sanción por inasistencia.
- **Devolución diferenciada y garantías:** registra `fecha_devolucion_real`, el checklist de retorno y la evaluación en tres niveles (*Sin daños*, *Daño parcial* o *Daño total* con monto obligatorio). Libera la garantía y devuelve el recurso a *Disponible* si no hubo daños; o retiene la garantía, pasa el recurso a *Mantenimiento* o *Fuera de Servicio* y aplica la sanción automática correspondiente si hubo daños. No existen prórrogas ni renovaciones.

---

## 4. Políticas del Sistema

### 4.1 Políticas de Usuarios, Roles y Control de Acceso

**POL-01. Perfiles de usuario.**  
El sistema distingue cinco roles organizados en dos grupos:
- **Usuarios solicitantes:** *Estudiante*, *Docente* y *Personal Administrativo*. Pueden consultar el catálogo, solicitar y cancelar sus propias reservas, consultar su historial de préstamos e inspecciones y revisar su puntaje de reputación.
- **Personal de gestión:** *Gestor de Almacén* y *Administrador del Sistema*. Administran el inventario, atienden entregas y devoluciones en ventanilla, gestionan la reputación, sanciones y excepciones académicas, y acceden a reportes de auditoría.

**POL-02. Segregación de funciones.**  
Por transparencia y control interno, las cuentas con rol de *Gestor de Almacén* o *Administrador del Sistema* **no pueden solicitar reservas ni préstamos para sí mismas**.

**POL-03. Jerarquía en la administración de cuentas.**  
- El *Gestor de Almacén* solo puede registrar cuentas de usuarios solicitantes (*Estudiante*, *Docente* o *Personal Administrativo*).
- El *Administrador del Sistema* es el único autorizado para asignar cualquiera de los cinco roles, modificar roles existentes, activar o desactivar cuentas y eliminar usuarios.
- **Autoprotección administrativa:** ningún administrador puede retirarse su propio rol, desactivar su propia cuenta ni eliminarse a sí mismo.

**POL-04. Bloqueo de cuentas inactivas y eliminación segura.**  
- Toda cuenta desactivada queda bloqueada de inmediato, impidiendo tanto nuevos inicios de sesión como el uso de sesiones activas previas.
- Solo se permite eliminar un usuario si **no posee reservas activas** (*Pendiente* o *Confirmada*) **ni préstamos en curso** (*Por Entregar*, *Entregado* o *Vencido*).

**POL-05. Seguridad de credenciales y privacidad.**  
- Las contraseñas deben tener al menos 8 caracteres e incluir mayúscula, minúscula y dígito; se almacenan únicamente mediante cifrado irreversible y nunca se muestran ni transmiten en texto plano.
- Los accesos de registro e inicio de sesión cuentan con límites de intentos para prevenir accesos no autorizados.
- Cada usuario solicitante accede únicamente a su propia información (reservas, préstamos, inspecciones y reputación).

---

### 4.2 Políticas de Catálogo e Inventario de Recursos

**POL-06. Ficha técnica adaptable por categoría.**  
Todo recurso registrado en el catálogo debe contar con una ficha técnica que documente su estado físico y especificaciones acordes a su naturaleza:
- **Equipos y materiales (Cómputo, Multimedia, Laboratorio):** registran datos de identificación técnica como marca, modelo, número de serie (único cuando aplica), color y especificaciones técnicas (procesador, memoria, entradas, etc.).
- **Material bibliográfico (Libros):** registra especificaciones bibliográficas (autor, editorial, ISBN, edición) sin exigir atributos propios de hardware.

**POL-07. Estados operativos del inventario.**  
Cada recurso se encuentra siempre en uno de cuatro estados:
1. **Disponible:** en almacén y apto para reserva inmediata y préstamo.
2. **En Uso:** actualmente asignado a un préstamo pendiente de entrega o en custodia de un usuario.
3. **Mantenimiento:** temporalmente no disponible por revisión técnica o reparación (por ejemplo, tras un daño parcial).
4. **Fuera de Servicio:** dado de baja o con daño irreparable.

**POL-08. Modalidad de uso y día colchón.**  
El sistema regula un margen de días hábiles posteriores a cada préstamo o reserva (*día colchón*, configurable entre 0 y 7 días hábiles):
- **Recursos de uso en infraestructura** (equipos de cómputo, multimedia y laboratorio): operan con **0 días de colchón**, ya que permanecen dentro del campus y se inspeccionan en ventanilla al momento de devolverse.
- **Recursos de préstamo a domicilio** (libros y material llevable): operan con **1 o más días hábiles de colchón** (1 día hábil por defecto en el catálogo institucional) tras la fecha de fin, excluyendo fines de semana y feriados, para cubrir recepción, verificación y reposición.

**POL-09. Trazabilidad del recurso.**  
Cuando un recurso está *En Uso*, el sistema informa su fecha estimada de próxima disponibilidad considerando el día colchón y el calendario hábil. El personal de gestión puede consultar el historial completo de préstamos asociados a cada recurso.

---

### 4.3 Políticas de Reservas y Lista de Espera

**POL-10. Horario de atención y calendario institucional.**  
- Las fechas de inicio y fin de toda reserva deben ubicarse estrictamente de **lunes a viernes, entre las 08:00 y las 20:00** (hora local `America/Lima`).
- La **hora máxima de inicio** permitida es las **19:30**, con el fin de garantizar la ventana mínima de 30 minutos para la recogida antes del cierre.
- Se excluyen fines de semana y los feriados institucionales de diciembre (**8 de diciembre** – Inmaculada Concepción, **9 de diciembre** – Batalla de Ayacucho y **25 de diciembre** – Navidad).
- Se permiten reservas que abarquen varios días (por ejemplo, de viernes a lunes), siempre que tanto la hora de inicio como la de devolución caigan dentro del horario hábil.

**POL-11. Duración y anticipación de reservas.**  
- **Duración mínima:** 1 hora.
- **Duración máxima:** 7 días calendario.
- **Anticipación:** no se admiten reservas en fechas pasadas (con una tolerancia técnica de 5 minutos) y la anticipación máxima permitida es de **30 días** respecto a la fecha de inicio.

**POL-12. Disponibilidad y prohibición de cruces.**  
- No se permiten reservas sobre recursos en estado *Mantenimiento* o *Fuera de Servicio*.
- Se rechaza toda solicitud cuyo rango horario (incluyendo el día colchón) se cruce con una reserva *Confirmada* o con un préstamo en curso.
- Un mismo usuario no puede registrar dos reservas activas superpuestas para el mismo recurso.

**POL-13. Autoconfirmación y lista de espera priorizada.**  
- Si no existen conflictos de horario y el recurso está *Disponible*, la reserva se **confirma automáticamente**.
- Si no existen conflictos con reservas confirmadas ni préstamos en curso, pero el recurso figura actualmente *En Uso*, la solicitud ingresa a la **lista de espera** en estado *Pendiente*.
- La lista de espera se ordena priorizando primero el **mayor puntaje de reputación** del solicitante y desempatando por **antigüedad de la solicitud** (orden de llegada).

**POL-14. Promoción automática al liberarse el recurso.**  
Cuando un recurso queda nuevamente *Disponible* tras la devolución, cancelación o expiración de un préstamo, el sistema evalúa automáticamente la lista de espera ordenada por reputación y promueve a los candidatos elegibles sin sanciones vigentes ni cruces de horario. Si el recurso pasa a *Mantenimiento* o *Fuera de Servicio*, las reservas pendientes se cancelan automáticamente.

**POL-15. Ventana de recogida y vencimiento automático.**  
- Una reserva *Confirmada* solo puede convertirse en préstamo en ventanilla desde **1 hora antes** del inicio pactado hasta **30 minutos después** (sin superar la fecha de fin).
- Si el solicitante no se presenta dentro de ese plazo, la reserva pasa automáticamente a estado *Vencida* y genera una sanción única por **inasistencia a reserva**.
- Las reservas *Pendientes* cuya fecha de fin haya transcurrido pasan a *Vencida* sin generar sanción.

---

### 4.4 Políticas de Préstamos, Ventanilla y Devoluciones

**POL-16. Ciclo de estados del préstamo.**  
Todo préstamo transita por los estados: *Por Entregar* (iniciado desde una reserva confirmada, recurso reservado en uso), *Entregado* (bien en custodia física del usuario), *Devuelto* (recepcionado e inspeccionado en almacén), *Vencido* (entregado que superó su fecha límite sin devolución) o *Cancelado* (anulado o expirado antes de la entrega física).

**POL-17. Requisitos obligatorios para la entrega física.**  
Ningún recurso puede entregarse en ventanilla sin cumplir dos requisitos simultáneos:
1. **Garantía y compromiso de responsabilidad:** registro de una garantía institucional (*Carné Universitario*, *Documento de Identidad*, *Depósito Económico* u *Otro*) acompañada de un compromiso de responsabilidad firmado y validado por el operador testigo.
2. **Checklist de inspección inicial:** verificación del estado físico del recurso mediante una plantilla dinámica adaptada a su categoría (electrónica/cómputo, audio/video, libros, laboratorio o genérica), con observaciones y evidencia fotográfica.

**POL-18. Cancelación y expiración antes de la entrega.**  
- Mientras el préstamo está *Por Entregar* y dentro de los 30 minutos de tolerancia, el gestor puede cancelarlo en ventanilla si el usuario desiste, liberando el recurso a *Disponible* sin sanción.
- Si transcurren más de **30 minutos** desde la hora de inicio pactada (o se supera la hora de fin) sin concretarse la entrega física, el préstamo expira automáticamente a *Cancelado*, libera el recurso (si sigue *En Uso*) y aplica una sanción única por **inasistencia**.

**POL-19. Prohibición de prórrogas y renovaciones.**  
El sistema **no permite prórrogas ni renovaciones** de préstamos. Todo recurso debe devolverse dentro del plazo pactado originalmente para garantizar la rotación equitativa entre la comunidad académica.

**POL-20. Devolución, inspección de retorno y gestión de garantías.**  
Al recibir un recurso en ventanilla se registra la fecha real de devolución, el checklist de retorno y la evaluación diferenciada del estado físico:
- **Sin daños:** el préstamo pasa a *Devuelto*, el recurso vuelve a *Disponible* y la garantía se **libera** registrando su fecha de liberación.
- **Daño parcial:** el recurso pasa a *Mantenimiento*, la garantía queda **retenida** y se aplica sanción automática por *Daño Parcial*.
- **Daño total:** requiere registrar el monto económico del daño; el recurso pasa a *Fuera de Servicio*, la garantía queda **retenida** y se aplica sanción automática por *Daño Total*.

---

### 4.5 Políticas de Reputación Dinámica, Sanciones y Auditoría

**POL-21. Escala de reputación, niveles y límite de operaciones simultáneas.**  
Todo usuario inicia con **500 puntos** dentro de una escala acotada de **0 a 1000 puntos**. El nivel resultante determina la prioridad en la lista de espera y el cupo máximo de operaciones simultáneas (sumando reservas activas y préstamos en curso):

| Nivel de Reputación | Rango de Puntos | Cupo Máximo Simultáneo |
|---|---|---|
| **Excelente** | 800 – 1000 | 5 operaciones |
| **Bueno** | 600 – 799 | 3 operaciones |
| **Normal** | 300 – 599 | 2 operaciones |
| **Bajo** | 0 – 299 | 1 operación |

El nivel de reputación **nunca bloquea por sí solo** el acceso a préstamos; únicamente determina prioridad y cupo.

**POL-22. Bonificaciones por cumplimiento.**  
- **Recogida puntual:** **+10 puntos** (tope 1000) cuando el usuario recoge el recurso en o antes de la fecha de inicio pactada.
- **Devolución puntual y sin daños:** **+10 puntos** (tope 1000) cuando el recurso se devuelve **en o antes de la hora exacta de fin pactada** y sin daños. Si se devuelve el mismo día después de la hora límite, no se aplica sanción de tardanza, pero tampoco se otorga la bonificación.

**POL-23. Régimen de sanciones y bloqueos temporales.**  
Toda sanción registrada posee una fecha de finalización obligatoria y deja de bloquear automáticamente una vez vencida:

| Tipo de Falta | Descuento | Cargo / Multa | Duración del Bloqueo |
|---|---|---|---|
| **Tardanza** | −10 pts | Sin multa ($0) | 1 día de gracia (solo descuenta puntos); desde 2 días de retraso, **1 día de bloqueo por cada día de retraso** |
| **Inasistencia a reserva** | −15 pts | Sin multa ($0) | **3 días** |
| **Daño parcial** | −30 pts | $50 | **30 días** |
| **Daño total** | −100 pts | Monto del daño registrado | **60 días** |

Mientras un usuario mantenga una sanción bloqueante vigente, no puede registrar nuevas reservas ni recibir nuevos préstamos.

**POL-24. Excepciones académicas.**  
El personal de gestión puede registrar (y anular si corresponde) excepciones académicas justificadas por un periodo definido (`fecha de fin >= fecha de inicio`). Mientras una excepción esté vigente, **ampara al usuario frente a bloqueos por tardanza o inasistencia**, permitiéndole seguir operando; sin embargo, **nunca cubre sanciones derivadas de daño parcial o daño total**.

**POL-25. Bitácora inmutable de trazabilidad y auditoría.**  
Cada variación real de puntaje (bonificaciones, sanciones o saldo inicial heredado) queda registrada de forma permanente en una bitácora de movimientos con fecha, tipo de evento, puntaje anterior, puntaje nuevo y recurso asociado. El personal de gestión puede consultar dicha bitácora por usuario y exportar reportes en formato CSV (individual o global) con medidas de seguridad contra inyección de fórmulas.

**POL-26. Integridad transaccional.**  
Todas las operaciones que involucran múltiples módulos (como formalizar una entrega, procesar una devolución con actualización de inventario, gestión de garantía y cálculo de reputación) se ejecutan de manera atómica: si cualquier paso falla, la operación completa se revierte para evitar inconsistencias en los datos.
