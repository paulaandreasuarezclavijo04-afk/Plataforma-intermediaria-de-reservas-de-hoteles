# ─────────────────────────────────────────────────────────────
# SERVICIO DE EVALUACIONES — HU-076 (CRUD de evaluaciones)
# ─────────────────────────────────────────────────────────────

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.schemas.evaluacion_schema import EvaluacionCreateV1, EvaluacionUpdateV1
from app.repository.database.models import Evaluacion
from app.repository.evaluacion_repository import EvaluacionRepository
from app.repository.reserva_repository import ReservaRepository


class EvaluacionService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = EvaluacionRepository(db)
        self.reservas = ReservaRepository(db)

    def _rol(self, usuario) -> str:
        return getattr(getattr(usuario, "rol", None), "nombre", "")

    def _es_staff(self, usuario) -> bool:
        return self._rol(usuario) in {"admin", "soporte"}

    def _get(self, evaluacion_id: int) -> Evaluacion:
        ev = self.repo.get_by_id(evaluacion_id)
        if not ev or getattr(ev, "estado", "") == "RETIRADA":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluación no encontrada")
        return ev

    def listar(self, usuario_actual) -> list[Evaluacion]:
        if self._es_staff(usuario_actual):
            return [e for e in self.repo.list_all() if getattr(e, "estado", "") != "RETIRADA"]
        return [e for e in self.repo.list_all(usuario_id=usuario_actual.id) if getattr(e, "estado", "") != "RETIRADA"]

    def obtener(self, evaluacion_id: int, usuario_actual) -> Evaluacion:
        ev = self._get(evaluacion_id)
        if ev.usuario_id != usuario_actual.id and not self._es_staff(usuario_actual):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluación no encontrada")
        return ev

    def crear(self, reserva_id: int, data: EvaluacionCreateV1, usuario_actual) -> Evaluacion:
        reserva = self.reservas.get_detalle(reserva_id)
        if not reserva:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva no encontrada")
        if reserva.usuario_id != usuario_actual.id and not self._es_staff(usuario_actual):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes permisos para evaluar esta reserva")
        if reserva.estado != "completada":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Solo se pueden evaluar reservas finalizadas/completadas")
        if self.repo.get_by_reserva(reserva.id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esta reserva ya fue evaluada")
        hotel_id = reserva.habitacion.hotel_id if reserva.habitacion else None
        if not hotel_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La reserva no tiene hotel asociado")

        ev = Evaluacion(
            puntuacion=data.calificacion,
            comentario=(data.comentario.strip() if data.comentario else None),
            estado="PENDIENTE_MODERACION",
            usuario_id=reserva.usuario_id,
            hotel_id=hotel_id,
            reserva_id=reserva.id,
        )
        self.repo.add(ev)
        self.repo.commit()
        self.db.refresh(ev)
        return ev

    def actualizar(self, evaluacion_id: int, data: EvaluacionUpdateV1, usuario_actual) -> Evaluacion:
        ev = self._get(evaluacion_id)
        if ev.usuario_id != usuario_actual.id and not self._es_staff(usuario_actual):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes permisos para modificar esta evaluación")
        if data.calificacion is not None:
            ev.puntuacion = data.calificacion
        if data.comentario is not None:
            ev.comentario = data.comentario.strip() if data.comentario else None
        self.repo.commit()
        self.db.refresh(ev)
        return ev

    def eliminar(self, evaluacion_id: int, usuario_actual) -> Evaluacion:
        ev = self._get(evaluacion_id)
        if ev.usuario_id != usuario_actual.id and not self._es_staff(usuario_actual):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes permisos para retirar esta evaluación")
        # retiro lógico para trazabilidad
        ev.estado = "RETIRADA"
        self.repo.commit()
        self.db.refresh(ev)
        return ev
