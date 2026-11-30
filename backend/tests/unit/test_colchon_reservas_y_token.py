"""Pruebas unitarias para el colchón de días hábiles entre reservas y claims de JWT."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import jwt
import pytest

from prestamos_recursos.config import settings
from prestamos_recursos.contexts.catalogo.domain.entities.recurso import Recurso
from prestamos_recursos.contexts.catalogo.domain.enums.estado_recurso import EstadoRecurso
from prestamos_recursos.contexts.catalogo.domain.value_objects.ficha_tecnica import FichaTecnica
from prestamos_recursos.contexts.identidad_reputacion.application.autenticacion_service import (
    AutenticacionService,
)
from prestamos_recursos.contexts.identidad_reputacion.domain.entities.usuario import Usuario
from prestamos_recursos.contexts.identidad_reputacion.domain.enums.rol_usuario import RolUsuario
from prestamos_recursos.contexts.reservas.application.dto.reserva_dto import CrearReservaDTO
from prestamos_recursos.contexts.reservas.application.reserva_service import ReservaService
from prestamos_recursos.contexts.reservas.domain.entities.reserva import Reserva
from prestamos_recursos.contexts.reservas.domain.enums.estado_reserva import EstadoReserva
from prestamos_recursos.shared.calendario import (
    es_dia_habil,
    es_feriado,
    obtener_nombre_feriado,
    sumar_dias_habiles,
)

pytestmark = pytest.mark.unit


class TestSumarDiasHabiles:
    def test_cero_dias_no_modifica_fecha(self):
        fecha = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)  # Vie 15:00 Lima
        assert sumar_dias_habiles(fecha, 0, zona_horaria="America/Lima") == fecha

    def test_lunes_normal_mas_un_dia_habil_es_martes(self):
        lunes = datetime(2026, 12, 14, 20, 0, tzinfo=UTC)  # Lun 15:00 Lima
        esperado = datetime(2026, 12, 15, 20, 0, tzinfo=UTC)  # Mar 15:00 Lima
        assert sumar_dias_habiles(lunes, 1, zona_horaria="America/Lima") == esperado

    def test_lunes_7_diciembre_salta_feriados_8_y_9_hasta_jueves_10(self):
        lunes_7 = datetime(2026, 12, 7, 20, 0, tzinfo=UTC)  # Lun 07/12 15:00 Lima
        jueves_10 = datetime(2026, 12, 10, 20, 0, tzinfo=UTC)  # Jue 10/12 15:00 Lima
        assert sumar_dias_habiles(lunes_7, 1, zona_horaria="America/Lima") == jueves_10

    def test_jueves_24_diciembre_salta_navidad_y_fin_de_semana_hasta_lunes_28(self):
        jueves_24 = datetime(2026, 12, 24, 20, 0, tzinfo=UTC)  # Jue 24/12 15:00 Lima
        lunes_28 = datetime(2026, 12, 28, 20, 0, tzinfo=UTC)  # Lun 28/12 15:00 Lima
        assert sumar_dias_habiles(jueves_24, 1, zona_horaria="America/Lima") == lunes_28

    @pytest.mark.parametrize(
        ("dia", "nombre_esperado"),
        [
            (8, "Inmaculada Concepción"),
            (9, "Batalla de Ayacucho"),
            (25, "Navidad"),
        ],
    )
    def test_feriados_diciembre_no_son_habiles(self, dia, nombre_esperado):
        fecha = datetime(2026, 12, dia, 15, 0, tzinfo=UTC)
        assert es_feriado(fecha)
        assert not es_dia_habil(fecha)
        assert obtener_nombre_feriado(fecha) == nombre_esperado

    def test_viernes_mas_un_dia_habil_salta_fin_de_semana(self):
        viernes = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)  # Vie 15:00 Lima
        lunes = datetime(2026, 12, 7, 20, 0, tzinfo=UTC)  # Lun 15:00 Lima
        assert sumar_dias_habiles(viernes, 1, zona_horaria="America/Lima") == lunes

    def test_jueves_mas_dos_dias_habiles_cae_lunes(self):
        jueves = datetime(2026, 12, 3, 20, 0, tzinfo=UTC)  # Jue 15:00 Lima
        lunes = datetime(2026, 12, 7, 20, 0, tzinfo=UTC)  # Lun 15:00 Lima
        assert sumar_dias_habiles(jueves, 2, zona_horaria="America/Lima") == lunes


class TestFeriadosEnReserva:
    @pytest.mark.parametrize("dia", [8, 9, 25])
    def test_reserva_en_feriado_diciembre_es_rechazada(self, dia):
        with pytest.raises(ValueError, match="feriados"):
            Reserva.crear(
                usuario_id=uuid4(),
                recurso_id=uuid4(),
                fecha_inicio=datetime(2026, 12, dia, 15, 0, tzinfo=UTC),  # 10:00 Lima
                fecha_fin=datetime(2026, 12, dia, 18, 0, tzinfo=UTC),  # 13:00 Lima
                zona_horaria="America/Lima",
            )


class TestRecursoColchon:
    @staticmethod
    def _ficha_valida() -> FichaTecnica:
        return FichaTecnica(
            marca="Lego",
            modelo="EV3",
            numero_serie="SN-ROB-001",
            color="Blanco",
            estado_fisico="Excelente",
            foto_url="",
        )

    def test_colchon_por_defecto_es_cero(self):
        recurso = Recurso(
            id=uuid4(),
            nombre="Clean Code",
            descripcion="Libro",
            categoria="Libro",
            estado=EstadoRecurso.DISPONIBLE,
            ficha_tecnica=self._ficha_valida(),
        )
        assert recurso.dias_habiles_colchon == 0

    def test_colchon_valido_entre_cero_y_siete(self):
        recurso = Recurso(
            id=uuid4(),
            nombre="Robot EV3",
            descripcion="Kit robótica",
            categoria="Laboratorio",
            estado=EstadoRecurso.DISPONIBLE,
            ficha_tecnica=self._ficha_valida(),
            dias_habiles_colchon=1,
        )
        assert recurso.dias_habiles_colchon == 1

    @pytest.mark.parametrize("valor_invalido", [-1, 8, True])
    def test_colchon_invalido_lanza_error(self, valor_invalido):
        with pytest.raises((ValueError, TypeError), match="colchón"):
            Recurso(
                id=uuid4(),
                nombre="Robot EV3",
                descripcion="Kit robótica",
                categoria="Laboratorio",
                estado=EstadoRecurso.DISPONIBLE,
                ficha_tecnica=self._ficha_valida(),
                dias_habiles_colchon=valor_invalido,
            )


class TestSuperposicionConColchon:
    def test_sin_colchon_permite_reservas_pegadas(self):
        recurso_id = uuid4()
        r1 = Reserva(
            id=uuid4(),
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 4, 15, 0, tzinfo=UTC),  # Vie 10:00 Lima
            fecha_fin=datetime(2026, 12, 4, 20, 0, tzinfo=UTC),  # Vie 15:00 Lima
            estado=EstadoReserva.CONFIRMADA,
        )
        r2 = Reserva(
            id=uuid4(),
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 4, 20, 0, tzinfo=UTC),  # Vie 15:00 Lima
            fecha_fin=datetime(2026, 12, 4, 22, 0, tzinfo=UTC),  # Vie 17:00 Lima
            estado=EstadoReserva.PENDIENTE,
        )
        assert not r2.se_superpone_con(r1, dias_habiles_colchon=0, zona_horaria="America/Lima")

    def test_con_colchon_bloquea_hasta_siguiente_dia_habil_saltando_fin_de_semana(self):
        recurso_id = uuid4()
        r_viernes = Reserva(
            id=uuid4(),
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 4, 15, 0, tzinfo=UTC),  # Vie 10:00 Lima
            fecha_fin=datetime(2026, 12, 4, 20, 0, tzinfo=UTC),  # Vie 15:00 Lima
            estado=EstadoReserva.CONFIRMADA,
        )
        r_lunes_temprano = Reserva(
            id=uuid4(),
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 7, 15, 0, tzinfo=UTC),  # Lun 10:00 Lima
            fecha_fin=datetime(2026, 12, 7, 18, 0, tzinfo=UTC),  # Lun 13:00 Lima
            estado=EstadoReserva.PENDIENTE,
        )
        r_lunes_despues = Reserva(
            id=uuid4(),
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 7, 20, 0, tzinfo=UTC),  # Lun 15:00 Lima
            fecha_fin=datetime(2026, 12, 7, 22, 0, tzinfo=UTC),  # Lun 17:00 Lima
            estado=EstadoReserva.PENDIENTE,
        )

        assert r_lunes_temprano.se_superpone_con(
            r_viernes, dias_habiles_colchon=1, zona_horaria="America/Lima"
        )
        assert not r_lunes_despues.se_superpone_con(
            r_viernes, dias_habiles_colchon=1, zona_horaria="America/Lima"
        )


class TestReservaServiceColchon:
    @staticmethod
    def _crear_servicio(colchon: int, reservas_existentes=None, prestamos_en_curso=None):
        repo = MagicMock()
        repo.obtener_activas_por_recurso.return_value = list(reservas_existentes or [])
        repo.obtener_por_usuario.return_value = []

        prestamo_service = MagicMock()
        prestamo_service.contar_prestamos_en_curso.return_value = 0
        prestamo_service.obtener_prestamos_en_curso_por_recurso.return_value = list(
            prestamos_en_curso or []
        )

        catalogo_service = MagicMock()
        catalogo_service.obtener_por_id.return_value = SimpleNamespace(
            estado=EstadoRecurso.DISPONIBLE,
            nombre="Robot EV3",
            dias_habiles_colchon=colchon,
        )

        return ReservaService(
            reserva_repository=repo,
            prestamo_service=prestamo_service,
            reputacion_service=None,
            catalogo_service=catalogo_service,
        )

    def test_rechaza_reserva_dentro_del_colchon_de_reserva_confirmada(self):
        recurso_id = uuid4()
        ahora = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)  # Jue 10:00 Lima
        reserva_a = Reserva(
            id=uuid4(),
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 4, 15, 0, tzinfo=UTC),  # Vie 10:00 Lima
            fecha_fin=datetime(2026, 12, 4, 20, 0, tzinfo=UTC),  # Vie 15:00 Lima
            estado=EstadoReserva.CONFIRMADA,
        )
        service = self._crear_servicio(colchon=1, reservas_existentes=[reserva_a])

        datos_b_temprano = CrearReservaDTO(
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 7, 15, 0, tzinfo=UTC),  # Lun 10:00 Lima
            fecha_fin=datetime(2026, 12, 7, 18, 0, tzinfo=UTC),  # Lun 13:00 Lima
        )
        with pytest.raises(ValueError, match=r"07/12/2026 a las 15:00.*1 día hábil"):
            service.crear_reserva(datos_b_temprano, ahora=ahora)

        datos_b_ok = CrearReservaDTO(
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 7, 20, 0, tzinfo=UTC),  # Lun 15:00 Lima
            fecha_fin=datetime(2026, 12, 7, 22, 0, tzinfo=UTC),  # Lun 17:00 Lima
        )
        creada = service.crear_reserva(datos_b_ok, ahora=ahora)
        assert creada.estado == EstadoReserva.CONFIRMADA

    def test_rechaza_reserva_dentro_del_colchon_de_prestamo_en_curso(self):
        recurso_id = uuid4()
        ahora = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)  # Jue 10:00 Lima
        prestamo_en_curso = SimpleNamespace(
            fecha_inicio=datetime(2026, 12, 3, 14, 0, tzinfo=UTC),
            fecha_fin=datetime(2026, 12, 4, 20, 0, tzinfo=UTC),  # Vie 15:00 Lima
        )
        service = self._crear_servicio(colchon=1, prestamos_en_curso=[prestamo_en_curso])

        datos_b = CrearReservaDTO(
            usuario_id=uuid4(),
            recurso_id=recurso_id,
            fecha_inicio=datetime(2026, 12, 7, 16, 0, tzinfo=UTC),  # Lun 11:00 Lima
            fecha_fin=datetime(2026, 12, 7, 19, 0, tzinfo=UTC),  # Lun 14:00 Lima
        )
        with pytest.raises(ValueError, match=r"07/12/2026 a las 15:00.*1 día hábil"):
            service.crear_reserva(datos_b, ahora=ahora)


class TestTokenIncluyeIdentidad:
    def test_jwt_incluye_nombre_y_correo(self):
        usuario = Usuario(
            id=uuid4(),
            nombre="Jhair Alejandro Torres",
            correo="jtorres@unsa.edu.pe",
            telefono="951000043",
            password_hash="hash",
            estado=True,
            roles=[RolUsuario.ESTUDIANTE],
        )
        servicio = AutenticacionService(MagicMock())
        token = servicio._generar_token(usuario)
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])

        assert payload["sub"] == str(usuario.id)
        assert payload["nombre"] == "Jhair Alejandro Torres"
        assert payload["correo"] == "jtorres@unsa.edu.pe"
        assert payload["roles"] == ["ESTUDIANTE"]
