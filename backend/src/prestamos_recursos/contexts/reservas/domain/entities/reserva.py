from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from prestamos_recursos.contexts.reservas.domain.enums.estado_reserva import EstadoReserva
from prestamos_recursos.shared.base_entity import BaseEntity
from prestamos_recursos.shared.calendario import obtener_nombre_feriado, sumar_dias_habiles

DURACION_MINIMA_RESERVA = timedelta(hours=1)
DURACION_MAXIMA_RESERVA = timedelta(days=7)
HORA_APERTURA_VENTANILLA = time(8, 0, 0)
HORA_MAXIMA_INICIO_RESERVA = time(19, 30, 0)
HORA_CIERRE_VENTANILLA = time(20, 0, 0)
_ESTADOS_QUE_OCUPAN_RECURSO = {EstadoReserva.PENDIENTE, EstadoReserva.CONFIRMADA}


@dataclass(kw_only=True)
class Reserva(BaseEntity):
    """«Aggregate Root» Reserva."""

    usuario_id: UUID
    recurso_id: UUID
    fecha_inicio: datetime
    fecha_fin: datetime
    estado: EstadoReserva = EstadoReserva.PENDIENTE

    def __post_init__(self) -> None:
        if self.fecha_fin <= self.fecha_inicio:
            raise ValueError("la fecha de fin debe ser posterior a la fecha de inicio")

    @classmethod
    def _validar_horario_atencion(
        cls, fecha: datetime, zona_horaria: str | None = None
    ) -> None:
        fecha_ref = cls._a_utc(fecha).astimezone(ZoneInfo(zona_horaria)) if zona_horaria else fecha
        nombre_feriado = obtener_nombre_feriado(fecha_ref)
        if nombre_feriado:
            raise ValueError(
                f"no hay atención en ventanilla en feriados "
                f"({fecha_ref.strftime('%d/%m')} - {nombre_feriado}); elige un día hábil"
            )
        hora_nominal = fecha_ref.time().replace(tzinfo=None)
        if (
            fecha_ref.weekday() >= 5
            or hora_nominal < HORA_APERTURA_VENTANILLA
            or hora_nominal > HORA_CIERRE_VENTANILLA
        ):
            raise ValueError(
                "el horario de atención para entregas y devoluciones es de lunes a viernes de 08:00 a 20:00"
            )

    @classmethod
    def _validar_hora_maxima_inicio(
        cls, fecha_inicio: datetime, zona_horaria: str | None = None
    ) -> None:
        fecha_ref = (
            cls._a_utc(fecha_inicio).astimezone(ZoneInfo(zona_horaria))
            if zona_horaria
            else fecha_inicio
        )
        hora_nominal = fecha_ref.time().replace(tzinfo=None)
        if hora_nominal > HORA_MAXIMA_INICIO_RESERVA:
            raise ValueError(
                "la hora máxima de inicio de una reserva es a las 19:30 "
                "(para garantizar los 30 minutos de recogida antes del cierre a las 20:00)"
            )

    @classmethod
    def crear(
        cls,
        usuario_id: UUID,
        recurso_id: UUID,
        fecha_inicio: datetime,
        fecha_fin: datetime,
        zona_horaria: str | None = None,
    ) -> Reserva:
        duracion = cls._a_utc(fecha_fin) - cls._a_utc(fecha_inicio)
        if duracion <= timedelta(0):
            raise ValueError("la fecha de fin debe ser posterior a la fecha de inicio")
        if duracion < DURACION_MINIMA_RESERVA:
            raise ValueError("la duración mínima de una reserva es de 1 hora")
        if duracion > DURACION_MAXIMA_RESERVA:
            raise ValueError("la duración máxima de una reserva es de 7 días")

        cls._validar_horario_atencion(fecha_inicio, zona_horaria=zona_horaria)
        cls._validar_horario_atencion(fecha_fin, zona_horaria=zona_horaria)
        cls._validar_hora_maxima_inicio(fecha_inicio, zona_horaria=zona_horaria)

        return cls(
            usuario_id=usuario_id,
            recurso_id=recurso_id,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
        )

    def cancelar(self) -> None:
        if self.estado in {
            EstadoReserva.CANCELADA,
            EstadoReserva.VENCIDA,
            EstadoReserva.CONVERTIDA,
        }:
            raise ValueError("la reserva no se puede cancelar en su estado actual")
        self.estado = EstadoReserva.CANCELADA

    def confirmar(self, fecha_actual: datetime | None = None) -> None:
        if self.estado != EstadoReserva.PENDIENTE:
            raise ValueError("solo una reserva pendiente puede confirmarse")
        if not self.esta_vigente(fecha_actual):
            raise ValueError("no se puede confirmar una reserva vencida")
        self.estado = EstadoReserva.CONFIRMADA

    def convertir_a_prestamo(self) -> None:
        if self.estado != EstadoReserva.CONFIRMADA:
            raise ValueError("solo una reserva confirmada puede convertirse en préstamo")
        self.estado = EstadoReserva.CONVERTIDA

    def limite_recogida(self) -> datetime:
        """Retorna el instante límite en UTC para recoger el recurso reservado."""
        return min(
            self._a_utc(self.fecha_inicio) + timedelta(minutes=30),
            self._a_utc(self.fecha_fin),
        )

    def vencer(self) -> None:
        """Marca una reserva pendiente o confirmada como vencida."""
        if self.estado in {
            EstadoReserva.CANCELADA,
            EstadoReserva.VENCIDA,
            EstadoReserva.CONVERTIDA,
        }:
            raise ValueError("la reserva no se puede vencer en su estado actual")
        self.estado = EstadoReserva.VENCIDA

    def esta_vigente(self, fecha_actual: datetime | None = None) -> bool:
        fecha_actual = fecha_actual or datetime.now(tz=self.fecha_fin.tzinfo)
        return (
            self.estado in {EstadoReserva.PENDIENTE, EstadoReserva.CONFIRMADA}
            and self.fecha_fin >= fecha_actual
        )

    def se_superpone_con(
        self,
        otra: Reserva,
        *,
        dias_habiles_colchon: int = 0,
        zona_horaria: str | None = None,
    ) -> bool:
        """Indica si dos reservas activas ocupan el mismo recurso al mismo tiempo.

        Los horarios que no especifican zona se interpretan como UTC. Si una
        reserva termina justo cuando empieza la otra y no hay colchón, no se
        considera cruce. Cuando ``dias_habiles_colchon > 0``, cada reserva
        ocupa además ese margen hábil (lunes a viernes) tras su ``fecha_fin``.
        """
        if self.recurso_id != otra.recurso_id:
            return False
        if (
            self.estado not in _ESTADOS_QUE_OCUPAN_RECURSO
            or otra.estado not in _ESTADOS_QUE_OCUPAN_RECURSO
        ):
            return False

        inicio = self._a_utc(self.fecha_inicio)
        fin = self._a_utc(self.fecha_fin)
        otro_inicio = self._a_utc(otra.fecha_inicio)
        otro_fin = self._a_utc(otra.fecha_fin)
        if dias_habiles_colchon > 0:
            fin = sumar_dias_habiles(fin, dias_habiles_colchon, zona_horaria=zona_horaria)
            otro_fin = sumar_dias_habiles(
                otro_fin, dias_habiles_colchon, zona_horaria=zona_horaria
            )
        return inicio < otro_fin and otro_inicio < fin

    @staticmethod
    def _a_utc(fecha: datetime) -> datetime:
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=UTC)
        return fecha.astimezone(UTC)
