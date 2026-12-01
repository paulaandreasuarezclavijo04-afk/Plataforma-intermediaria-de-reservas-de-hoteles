# ─────────────────────────────────────────────────────────────
# ROUTER DE HABITACIONES — HU-021 (CRUD de habitaciones)
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.schemas.habitacion_schema import ApiResponse, HabitacionCreateV1, HabitacionDataV1, HabitacionUpdateV1
from app.dependencies.auth import get_current_user
from app.repository.database.session import get_db
from app.services.habitacion_service import HabitacionService

router_hoteles = APIRouter(prefix="/api/v1/hoteles", tags=["Habitaciones"])
router = APIRouter(prefix="/api/v1/habitaciones", tags=["Habitaciones"])


@router_hoteles.get(
    "/{hotel_id}/habitaciones",
    response_model=ApiResponse[list[HabitacionDataV1]],
    summary="HU-021: listar habitaciones de un hotel",
)
def listar_por_hotel(hotel_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    data = HabitacionService(db).listar_por_hotel(hotel_id, current_user)
    return ApiResponse(mensaje="Habitaciones consultadas correctamente", data=data, success=True)


@router_hoteles.post(
    "/{hotel_id}/habitaciones",
    response_model=ApiResponse[HabitacionDataV1],
    status_code=status.HTTP_201_CREATED,
    summary="HU-021: crear habitación",
)
def crear(hotel_id: int, payload: HabitacionCreateV1, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    data = HabitacionService(db).crear(hotel_id, payload, current_user)
    return ApiResponse(mensaje="Habitación creada correctamente", data=data, success=True)


@router.get(
    "/{habitacion_id}",
    response_model=ApiResponse[HabitacionDataV1],
    summary="HU-021: consultar habitación",
)
def obtener(habitacion_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    data = HabitacionService(db).obtener(habitacion_id, current_user)
    return ApiResponse(mensaje="Habitación consultada correctamente", data=data, success=True)


@router.put(
    "/{habitacion_id}",
    response_model=ApiResponse[HabitacionDataV1],
    summary="HU-021: actualizar habitación",
)
def actualizar(habitacion_id: int, payload: HabitacionUpdateV1, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    data = HabitacionService(db).actualizar(habitacion_id, payload, current_user)
    return ApiResponse(mensaje="Habitación actualizada correctamente", data=data, success=True)


@router.delete(
    "/{habitacion_id}",
    response_model=ApiResponse[HabitacionDataV1],
    summary="HU-021: retirar habitación",
)
def eliminar(habitacion_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    data = HabitacionService(db).eliminar(habitacion_id, current_user)
    return ApiResponse(mensaje="Habitación retirada correctamente", data=data, success=True)
