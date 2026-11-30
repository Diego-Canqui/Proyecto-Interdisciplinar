"""Utilidades puras de calendario hábil (lunes a viernes)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo


def sumar_dias_habiles(
    fecha: datetime,
    dias_habiles: int,
    zona_horaria: str | None = None,
) -> datetime:
    """Suma ``dias_habiles`` (lunes a viernes) a ``fecha`` conservando la hora local.

    Si ``dias_habiles <= 0``, retorna la fecha normalizada a UTC (o sin cambios si es naive
    y no se indicó zona horaria). Si se indica ``zona_horaria``, el avance de días se calcula
    en esa zona para saltar sábados y domingos según el calendario local de ventanilla.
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
        if actual.weekday() < 5:  # 0=Lunes .. 4=Viernes
            restantes -= 1

    resultado_utc = actual.astimezone(UTC)
    if tz_original is None:
        return resultado_utc.replace(tzinfo=None)
    return resultado_utc.astimezone(tz_original)
