"""Utilidades puras de calendario hábil (lunes a viernes, excluyendo feriados)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

# Feriados nacionales de diciembre (Perú): (mes, día) -> nombre
FERIADOS_DICIEMBRE: dict[tuple[int, int], str] = {
    (12, 8): "Inmaculada Concepción",
    (12, 9): "Batalla de Ayacucho",
    (12, 25): "Navidad",
}


def obtener_nombre_feriado(fecha: date | datetime) -> str | None:
    """Retorna el nombre del feriado si ``fecha`` corresponde a un feriado configurado."""
    fecha_solo = fecha.date() if isinstance(fecha, datetime) else fecha
    return FERIADOS_DICIEMBRE.get((fecha_solo.month, fecha_solo.day))


def es_feriado(fecha: date | datetime) -> bool:
    """Indica si ``fecha`` cae en un feriado no laborable."""
    return obtener_nombre_feriado(fecha) is not None


def es_dia_habil(fecha: date | datetime) -> bool:
    """Indica si ``fecha`` es un día hábil (lunes a viernes y no feriado)."""
    fecha_solo = fecha.date() if isinstance(fecha, datetime) else fecha
    return fecha_solo.weekday() < 5 and not es_feriado(fecha_solo)


def sumar_dias_habiles(
    fecha: datetime,
    dias_habiles: int,
    zona_horaria: str | None = None,
) -> datetime:
    """Suma ``dias_habiles`` (lunes a viernes, sin feriados) a ``fecha`` conservando la hora local.

    Si ``dias_habiles <= 0``, retorna la fecha sin cambios. Si se indica ``zona_horaria``,
    el avance de días se calcula en esa zona para saltar fines de semana y feriados según
    el calendario local de ventanilla.
    """
    if dias_habiles <= 0:
        return fecha

    tz_original = fecha.tzinfo
    fecha_utc = fecha.replace(tzinfo=UTC) if tz_original is None else fecha.astimezone(UTC)

    if zona_horaria:
        zona = ZoneInfo(zona_horaria)
        actual = fecha_utc.astimezone(zona)
    else:
        actual = fecha_utc

    restantes = dias_habiles
    while restantes > 0:
        actual = actual + timedelta(days=1)
        if es_dia_habil(actual):
            restantes -= 1

    resultado_utc = actual.astimezone(UTC)
    if tz_original is None:
        return resultado_utc.replace(tzinfo=None)
    return resultado_utc.astimezone(tz_original)
