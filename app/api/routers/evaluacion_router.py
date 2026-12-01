# ─────────────────────────────────────────────────────────────
# ROUTER DE EVALUACIONES — HU-076 (CRUD de evaluaciones)
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.schemas.evaluacion_schema import ApiResponse, EvaluacionCreateV1, EvaluacionDataV1, EvaluacionUpdateV1
from app.dependencies.auth import get_current_user
from app.repository.database.session import get_db
from app.services.evaluacion_service import EvaluacionService

router = APIRouter(prefix="/api/v1/evaluaciones", tags=["Evaluaciones"])
router_reservas = APIRouter(prefix="/api/v1/reservas", tags=["Evaluaciones"])


def _map(ev) -> EvaluacionDataV1:
    return EvaluacionDataV1(
        id=ev.id,
        reserva_id=ev.reserva_id,
        usuario_id=ev.usuario_id,
        hotel_id=ev.hotel_id,
        calificacion=ev.puntuacion,
        comentario=ev.comentario,
        estado=getattr(ev, "estado", "PENDIENTE_MODERACION"),
        fecha_creacion=getattr(ev, "fecha_creacion", None),
    )


@router.get("", response_model=ApiResponse[list[EvaluacionDataV1]], summary="HU-076: listar evaluaciones")
def listar(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    items = EvaluacionService(db).listar(current_user)
    return ApiResponse(mensaje="Evaluaciones consultadas correctamente", data=[_map(e) for e in items], success=True)


@router.get("/{evaluacion_id}", response_model=ApiResponse[EvaluacionDataV1], summary="HU-076: consultar evaluación")
def obtener(evaluacion_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    ev = EvaluacionService(db).obtener(evaluacion_id, current_user)
    return ApiResponse(mensaje="Evaluación consultada correctamente", data=_map(ev), success=True)


@router_reservas.post(
    "/{reserva_id}/evaluaciones",
    response_model=ApiResponse[EvaluacionDataV1],
    status_code=status.HTTP_201_CREATED,
    summary="HU-076: crear evaluación de reserva",
)
def crear(reserva_id: int, data: EvaluacionCreateV1, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    ev = EvaluacionService(db).crear(reserva_id, data, current_user)
    return ApiResponse(mensaje="Evaluación registrada y pendiente de moderación", data=_map(ev), success=True)


@router.put("/{evaluacion_id}", response_model=ApiResponse[EvaluacionDataV1], summary="HU-076: actualizar evaluación")
def actualizar(evaluacion_id: int, data: EvaluacionUpdateV1, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    ev = EvaluacionService(db).actualizar(evaluacion_id, data, current_user)
    return ApiResponse(mensaje="Evaluación actualizada correctamente", data=_map(ev), success=True)


@router.delete("/{evaluacion_id}", response_model=ApiResponse[EvaluacionDataV1], summary="HU-076: retirar evaluación")
def eliminar(evaluacion_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    ev = EvaluacionService(db).eliminar(evaluacion_id, current_user)
    return ApiResponse(mensaje="Evaluación retirada correctamente", data=_map(ev), success=True)
