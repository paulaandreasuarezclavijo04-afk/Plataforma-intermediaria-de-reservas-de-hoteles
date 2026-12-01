# ─────────────────────────────────────────────────────────────
# ROUTER DE HOTELES — HU-016 (CRUD de hoteles)
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.hotel_schema import (
    ApiResponse,
    HotelCreate,
    HotelCreateV1,
    HotelDataV1,
    HotelResponse,
    HotelUpdate,
    HotelUpdateV1,
)
from app.dependencies.auth import get_current_user
from app.repository.database.session import get_db
from app.services.hotel_service import HotelService

router = APIRouter(prefix="/api/hoteles", tags=["Hoteles"])
router_v1 = APIRouter(prefix="/api/v1/hoteles", tags=["Hoteles"])


@router.get(
    "",
    response_model=list[HotelResponse],
    summary="HU-016: buscar hoteles por ciudad, país o nombre"
)
def listar(
    ciudad: str | None = Query(None),
    pais: str | None = Query(None),
    nombre: str | None = Query(None),
    incluir_inactivos: bool = Query(False),
    db: Session = Depends(get_db)
):
    return HotelService(db).listar(
        ciudad=ciudad,
        pais=pais,
        nombre=nombre,
        incluir_inactivos=incluir_inactivos
    )


@router.get(
    "/{hotel_id}",
    response_model=HotelResponse,
    summary="HU-016: consultar hotel"
)
def obtener(hotel_id: int, db: Session = Depends(get_db)):
    return HotelService(db).obtener(hotel_id)


@router.post(
    "",
    response_model=HotelResponse,
    status_code=status.HTTP_201_CREATED,
    summary="HU-016: crear hotel"
)
def crear(data: HotelCreate, db: Session = Depends(get_db)):
    return HotelService(db).crear(data)


@router.put(
    "/{hotel_id}",
    response_model=HotelResponse,
    summary="HU-016: actualizar hotel"
)
def actualizar(
    hotel_id: int,
    data: HotelUpdate,
    db: Session = Depends(get_db)
):
    return HotelService(db).actualizar(hotel_id, data)


@router.delete(
    "/{hotel_id}",
    response_model=HotelResponse,
    summary="HU-016: desactivar hotel (borrado lógico)"
)
def eliminar(hotel_id: int, db: Session = Depends(get_db)):
    return HotelService(db).eliminar(hotel_id)


def _map_hotel_v1(h) -> HotelDataV1:
    return HotelDataV1(
        id=h.id,
        nombre=h.nombre,
        ciudad=h.ciudad,
        direccion=h.direccion,
        pais=h.pais,
        estado=getattr(h, "estado", "PUBLICADO" if h.activo else "RETIRADO"),
        descripcion=h.descripcion,
        telefono=h.telefono,
        activo=h.activo,
    )


@router_v1.get("", response_model=ApiResponse[list[HotelDataV1]], summary="HU-016: listar hoteles")
def listar_v1(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    hoteles = HotelService(db).listar_v1()
    return ApiResponse(mensaje="Hoteles consultados correctamente", data=[_map_hotel_v1(h) for h in hoteles], success=True)


@router_v1.get("/{hotel_id}", response_model=ApiResponse[HotelDataV1], summary="HU-016: consultar hotel")
def obtener_v1(hotel_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    h = HotelService(db).obtener_v1(hotel_id)
    return ApiResponse(mensaje="Hotel consultado correctamente", data=_map_hotel_v1(h), success=True)


@router_v1.post("", response_model=ApiResponse[HotelDataV1], status_code=status.HTTP_201_CREATED, summary="HU-016: crear hotel")
def crear_v1(data: HotelCreateV1, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    h = HotelService(db).crear_v1(data, current_user)
    return ApiResponse(mensaje="Hotel creado correctamente", data=_map_hotel_v1(h), success=True)


@router_v1.put("/{hotel_id}", response_model=ApiResponse[HotelDataV1], summary="HU-016: actualizar hotel")
def actualizar_v1(hotel_id: int, data: HotelUpdateV1, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    h = HotelService(db).actualizar_v1(hotel_id, data, current_user)
    return ApiResponse(mensaje="Hotel actualizado correctamente", data=_map_hotel_v1(h), success=True)


@router_v1.delete("/{hotel_id}", response_model=ApiResponse[HotelDataV1], summary="HU-016: retirar hotel (lógico)")
def eliminar_v1(hotel_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    h = HotelService(db).eliminar_v1(hotel_id, current_user)
    return ApiResponse(mensaje="Hotel retirado correctamente", data=_map_hotel_v1(h), success=True)
