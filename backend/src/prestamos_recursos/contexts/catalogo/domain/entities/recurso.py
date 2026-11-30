from __future__ import annotations

from dataclasses import dataclass

from prestamos_recursos.contexts.catalogo.domain.enums.estado_recurso import EstadoRecurso
from prestamos_recursos.contexts.catalogo.domain.value_objects.ficha_tecnica import FichaTecnica
from prestamos_recursos.shared.base_entity import BaseEntity


@dataclass(kw_only=True)
class Recurso(BaseEntity):
    """«Aggregate Root» Recurso."""

    nombre: str
    descripcion: str
    categoria: str
    estado: EstadoRecurso
    ficha_tecnica: FichaTecnica
    dias_habiles_colchon: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.dias_habiles_colchon, int) or isinstance(
            self.dias_habiles_colchon, bool
        ):
            raise TypeError("Los días hábiles de colchón deben ser un número entero.")
        if self.dias_habiles_colchon < 0 or self.dias_habiles_colchon > 7:
            raise ValueError("Los días hábiles de colchón deben estar entre 0 y 7.")

    def marcar_disponible(self) -> None:
        """Marca el recurso como disponible si cumple con las condiciones."""
        if self.estado == EstadoRecurso.FUERA_DE_SERVICIO:
            raise ValueError("No se puede marcar como disponible un recurso fuera de servicio.")
        self.estado = EstadoRecurso.DISPONIBLE

    def marcar_no_disponible(self) -> None:
        """Marca el recurso como en uso."""
        self.estado = EstadoRecurso.EN_USO

    def actualizar_estado(self, nuevo_estado: EstadoRecurso) -> None:
        """Actualiza el estado del recurso con validación de dominio."""
        if not isinstance(nuevo_estado, EstadoRecurso):
            raise TypeError("El estado debe ser una instancia de EstadoRecurso.")
        self.estado = nuevo_estado
