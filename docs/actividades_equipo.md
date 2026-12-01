# Registro de Actividades del Equipo de Desarrollo

**Proyecto:** Sistema de Gestión de Préstamos de Recursos  
**Universidad Nacional de San Agustín de Arequipa (UNSA)**  
**Escuela Profesional de Ciencia de la Computación (EPCC)**

---

## 1. Distribución General de Responsabilidades

El proyecto fue desarrollado bajo una arquitectura **Domain-Driven Design (DDD)** dividida en cuatro contextos delimitados (*Bounded Contexts*), asignando un módulo completo (backend, frontend, base de datos, políticas y pruebas) a cada integrante del equipo:

| Integrante | Rol / Responsabilidad | Módulo Backend | Módulo Frontend | Esquema BD |
|---|---|---|---|---|
| **Diego Canqui Ecos** | Líder de Proyecto — Identidad, Reputación e Integración | `identidad_reputacion` + `shared/` | `identidad/` + `layout/` | `identidad_reputacion` |
| **Rodrigo Abraham Ramos Mamani** | Responsable de Catálogo e Inventario | `catalogo` | `catalogo/` | `catalogo` |
| **Johan Diego Huamani Sabina** | Responsable de Reservas y Lista de Espera | `reservas` | `reservas/` | `reservas` |
| **Diego Mauricio Villanueva Flores** | Responsable de Préstamos, Ventanilla y Devoluciones | `prestamos` | `prestamos/` | `prestamos` |

---

## 2. Actividades Realizadas por Integrante

### 2.1 Diego Canqui Ecos (Líder de Proyecto — Identidad, Reputación e Integración)
- **Arquitectura e infraestructura base:**
  - Diseño de la arquitectura DDD por capas (`domain`, `application`, `infrastructure`, `presentation`), aislamiento entre contextos y gestión transaccional atómica.
  - Configuración del entorno con Docker, PostgreSQL 16 (cuatro esquemas independientes), scripts de arranque automatizado (`dev.sh`), carga/reseteo de datos (`cargar_datos.sh`) y semilla completa (`db/seed.sql` con 48 alumnos, 5 docentes, 2 administrativos, 20 artículos y 5 préstamos activos).
- **Módulo de Identidad y Reputación (`identidad_reputacion`):**
  - Implementación de registro seguro con validación de contraseñas, hashing `bcrypt`, autenticación JWT (`HS256`), control de acceso por 5 roles y limitación de intentos contra fuerza bruta.
  - Administración jerárquica de usuarios (alta por rol, cambio de rol, activación/desactivación con bloqueo inmediato y eliminación segura con autoprotección administrativa).
  - Desarrollo del motor de reputación dinámica (puntaje 0–1000, niveles `BAJO`/`NORMAL`/`BUENO`/`EXCELENTE` con cupos simultáneos 1/2/3/5, bonificaciones por puntualidad, sanciones con expiración automática y excepciones académicas).
  - Implementación de la bitácora inmutable de movimientos de reputación (`movimientos_reputacion`) y exportación de reportes CSV individual y global con protección contra inyección de fórmulas.
- **Frontend e Integración Final:**
  - Desarrollo de las vistas de inicio de sesión, registro, perfil de reputación, administración de usuarios, layout de navegación segregado por rol y panel maestro-detalle de gestión de alumnos (`/gestion-reputacion`).
  - Integración transversal de los cuatro módulos en la recta final: seguridad por roles en todos los endpoints, sincronización del ciclo de estados de préstamos y reservas, fichas técnicas adaptables, checklists dinámicos, política de día colchón y feriados de diciembre, suite de pruebas automatizadas y documentación final.

---

### 2.2 Rodrigo Abraham Ramos Mamani (Responsable del Módulo Catálogo)
- **Modelado de dominio (`catalogo/domain`):**
  - Diseño e implementación del agregado raíz `Recurso`, el objeto de valor inmutable `FichaTecnica`, la enumeración `EstadoRecurso` (`DISPONIBLE`, `EN_USO`, `MANTENIMIENTO`, `FUERA_DE_SERVICIO`) y la interfaz `RecursoRepository`.
  - Incorporación de ficha técnica adaptable por categoría (atributos opcionales de hardware + campo flexible `especificaciones` en JSON) y parámetro `dias_habiles_colchon` para distinguir préstamos en infraestructura vs. a domicilio.
- **Servicios, persistencia y API (`catalogo/application`, `infrastructure`, `presentation`):**
  - Implementación de `RecursoApplicationService` y `SqlRecursoRepository` en PostgreSQL (búsqueda por nombre, descripción y categoría; consulta de disponibilidad, ficha técnica y actualización de estado operativo).
  - Exposición del controlador REST `/recursos` con cálculo de próxima fecha disponible (`disponible_desde`) para recursos en uso y control de permisos para roles de gestión.
- **Frontend, políticas y pruebas:**
  - Desarrollo de la interfaz principal del catálogo (`/recursos`) con buscador en tiempo real, tarjetas por estado, panel de ficha técnica, alta/edición adaptable por categoría, cambio de estado operativo e historial de préstamos del recurso.
  - Redacción de las políticas del módulo de catálogo y pruebas unitarias y de integración.

---

### 2.3 Johan Diego Huamani Sabina (Responsable del Módulo Reservas)
- **Modelado de dominio (`reservas/domain`):**
  - Diseño e implementación del agregado raíz `Reserva`, la enumeración `EstadoReserva` (`PENDIENTE`, `CONFIRMADA`, `CONVERTIDA`, `CANCELADA`, `VENCIDA`), la validación de horario institucional (lunes a viernes 08:00–20:00 en `America/Lima`, inicio máximo 19:30, sin feriados de diciembre) y el servicio de dominio `AlgoritmoPrioridadService`.
- **Servicios, persistencia y API (`reservas/application`, `infrastructure`, `presentation`):**
  - Implementación de `ReservaService`, `SqlReservaRepository` y controlador REST `/reservas`.
  - Desarrollo de reglas operativas de reserva: duración 1 hora a 7 días, anticipación máxima de 30 días, respeto del día colchón, verificación de conflictos con préstamos en curso y reservas confirmadas, segregación de funciones y cupo simultáneo según reputación.
  - Implementación de autoconfirmación, cola de espera priorizada por puntaje de reputación y antigüedad, promoción automática al liberarse el recurso (`resolver_pendientes_por_recurso`), ventana de recogida/conversión a préstamo y vencimiento automático con sanción por inasistencia.
- **Frontend, políticas y pruebas:**
  - Construcción de la pantalla de reservas (`/reservas`) con validaciones locales, vista diferenciada para solicitantes y personal de gestión, y visualización de estado de cola de espera.
  - Redacción de las políticas operativas de reservas y pruebas unitarias y de API.

---

### 2.4 Diego Mauricio Villanueva Flores (Responsable del Módulo Préstamos y Devoluciones)
- **Modelado de dominio (`prestamos/domain`):**
  - Diseño e implementación de los agregados `Prestamo`, `Garantia` y `Checklist`, el objeto de valor `CompromisoResponsabilidad`, el servicio de plantillas dinámicas `PlantillaChecklist` y las enumeraciones `EstadoPrestamo` (`POR_ENTREGAR`, `ENTREGADO`, `DEVUELTO`, `VENCIDO`, `CANCELADO`), `TipoDanoDevolucion`, `TipoChecklist`, `TipoGarantia` y `EstadoGarantia`.
- **Servicios, persistencia y API (`prestamos/application`, `infrastructure`, `presentation`):**
  - Implementación de `PrestamoService`, repositorios SQL (`SqlPrestamoRepository`, `SqlGarantiaRepository`, `SqlChecklistRepository`) y controlador REST `/prestamos`.
  - Desarrollo del flujo completo de ventanilla: inicio de préstamo desde reserva confirmada, formalización de entrega con garantía/compromiso firmado y checklist inicial dinámico, cancelación en ventanilla, expiración automática por inasistencia y devolución diferenciada (`NINGUNO`, `DANO_PARCIAL`, `DANO_TOTAL`) con registro de fechas reales, liberación/retención de garantía y conexión con catálogo, reservas y reputación.
- **Frontend, políticas y pruebas:**
  - Construcción de las pantallas de **Ventanilla** (`/ventanilla`) e **Historial de Préstamos** (`/historial`) con formularios de entrega, checklists dinámicos por categoría, inspección de retorno con evaluación de daños y visor de garantías/evidencias.
  - Redacción de las políticas de entrega, garantías y devoluciones, y pruebas unitarias y de integración.

---

## 3. Actividades Colaborativas del Equipo

- Definición conjunta del modelo de dominio inicial, evolución al modelo extendido final y validación de los diagramas de clases y base de datos.
- Revisión cruzada de las reglas de negocio y políticas institucionales entre los cuatro módulos.
- Pruebas integrales de extremo a extremo del flujo completo (catálogo → reserva → entrega en ventanilla → devolución → reputación y auditoría CSV) y preparación conjunta de la sustentación del sistema.
