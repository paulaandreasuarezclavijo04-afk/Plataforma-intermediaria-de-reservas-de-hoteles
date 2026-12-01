# ─────────────────────────────────────────────────────────────
# ROUTER DE RESERVAS — HU-036 (crear), HU-039 (consultar)
# y HU-068 (confirmación de reserva)
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.reserva_schema import (
    ApiResponse,
    CancelarReservaRequest,
    ConfirmacionResponse,
    HabitacionResumenV1,
    ReservaConsultaData,
    ReservaCreate,
    ReservaCreateV1,
    ReservaDetalle,
    ReservaListData,
    ReservaResponse,
    ReservaV1Data,
)
from app.dependencies.auth import get_current_user
from app.repository.database.session import get_db
from app.services.reserva_service import ReservaService

router = APIRouter(prefix="/api/reservas", tags=["Reservas"])
router_v1 = APIRouter(prefix="/api/v1/reservas", tags=["Reservas"])


@router.get(
    "",
    response_model=list[ReservaDetalle],
    summary="HU-039: listar reservas (por usuario, hotel o estado)"
)
def listar(
    usuario_id: int | None = Query(None),
    hotel_id: int | None = Query(None),
    estado: str | None = Query(
        None,
        description="pendiente | confirmada | completada | cancelada"
    ),
    db: Session = Depends(get_db)
):
    return ReservaService(db).listar(
        usuario_id=usuario_id,
        hotel_id=hotel_id,
        estado=estado
    )


@router.post(
    "",
    response_model=ReservaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="HU-036: crear reserva (con control de disponibilidad)"
)
def crear(data: ReservaCreate, db: Session = Depends(get_db)):
    return ReservaService(db).crear(data)


@router.get(
    "/{reserva_id}",
    response_model=ReservaDetalle,
    summary="HU-039: consultar reserva con sus pagos"
)
def obtener(reserva_id: int, db: Session = Depends(get_db)):
    servicio = ReservaService(db)
    reserva = servicio.obtener(reserva_id)
    notificacion = servicio.obtener_confirmacion(reserva_id)

    detalle = ReservaDetalle.model_validate(reserva)
    if notificacion:
        detalle.confirmacion = {
            "asunto": notificacion.asunto,
            "contenido": notificacion.contenido,
            "fecha": notificacion.fecha_envio.isoformat()
            if notificacion.fecha_envio else None,
        }
    return detalle


@router.post(
    "/{reserva_id}/confirmar",
    response_model=ReservaResponse,
    summary="HU-068: confirmar reserva y generar la notificación"
)
def confirmar(reserva_id: int, db: Session = Depends(get_db)):
    reserva, _ = ReservaService(db).confirmar(reserva_id)
    return reserva


@router.get(
    "/{reserva_id}/confirmacion",
    response_model=ConfirmacionResponse,
    summary="HU-068: consultar la confirmación enviada"
)
def obtener_confirmacion(reserva_id: int, db: Session = Depends(get_db)):
    servicio = ReservaService(db)
    reserva = servicio.obtener(reserva_id)
    notificacion = servicio.obtener_confirmacion(reserva_id)
    return ConfirmacionResponse(
        reserva_id=reserva.id,
        estado=reserva.estado,
        notificacion_id=notificacion.id if notificacion else None,
        asunto=notificacion.asunto if notificacion else None,
        contenido=notificacion.contenido if notificacion else None,
        fecha=notificacion.fecha_envio if notificacion else None
    )
#
#
# @router.post(
#     "/{reserva_id}/cancelar",
#     response_model=ReservaResponse,
#     summary="Cancelar reserva (con reembolso automático)"
# )
# def cancelar(
#     reserva_id: int,
#     data: CancelarReservaRequest | None = None,
#     db: Session = Depends(get_db)
# ):
#     motivo = data.motivo if data else None
#     return ReservaService(db).cancelar(reserva_id, motivo)
#
#
# @router.post(
#     "/{reserva_id}/completar",
#     response_model=ReservaResponse,
#     summary="Marcar estancia completada (habilita evaluar)"
# )
# def completar(reserva_id: int, db: Session = Depends(get_db)):
#     return ReservaService(db).completar(reserva_id)


@router_v1.post(
    "",
    response_model=ApiResponse[ReservaV1Data],
    status_code=status.HTTP_201_CREATED,
    summary="HU-036: crear reserva",
)
def crear_reserva_v1(
    data: ReservaCreateV1,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    reserva = ReservaService(db).crear_v1(current_user, data)
    habitacion = reserva.habitacion
    hotel = habitacion.hotel if habitacion else None
    return ApiResponse(
        mensaje="Reserva creada; pendiente de pago",
        data=ReservaV1Data(
            id=reserva.id,
            estado=reserva.estado,
            hotel=getattr(hotel, "nombre", None),
            habitacion_id=reserva.habitacion_id,
            habitacion=getattr(habitacion, "numero", None),
            fecha_entrada=reserva.fecha_entrada,
            fecha_salida=reserva.fecha_salida,
            huespedes=reserva.huespedes,
            total=reserva.total,
        ),
        success=True,
    )


def _map_reserva_v1(reserva) -> ReservaConsultaData:
    hab = getattr(reserva, "habitacion", None)
    hotel = getattr(hab, "hotel", None) if hab else None
    return ReservaConsultaData(
        id=reserva.id,
        estado=reserva.estado,
        hotel=getattr(hotel, "nombre", None),
        habitacion=HabitacionResumenV1(
            id=hab.id,
            numero=getattr(hab, "numero", None),
            hotel_id=getattr(hab, "hotel_id", None),
            hotel=getattr(hotel, "nombre", None),
        ) if hab else None,
        fecha_entrada=reserva.fecha_entrada,
        fecha_salida=reserva.fecha_salida,
        huespedes=reserva.huespedes,
        total=reserva.total,
    )


@router_v1.get(
    "",
    response_model=ApiResponse[ReservaListData],
    summary="HU-039: consultar listado de reservas",
)
def listar_v1(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    items, total = ReservaService(db).listar_v1(current_user, limit=limit, offset=offset)
    return ApiResponse(
        mensaje="Reservas consultadas correctamente",
        data=ReservaListData(
            items=[_map_reserva_v1(r) for r in items],
            total=total,
            limit=limit,
            offset=offset,
        ),
        success=True,
    )


@router_v1.get(
    "/{reserva_id}",
    response_model=ApiResponse[ReservaConsultaData],
    summary="HU-039: consultar reserva por id",
)
def obtener_v1(
    reserva_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    reserva = ReservaService(db).obtener_v1(reserva_id, current_user)
    return ApiResponse(
        mensaje="Reserva consultada correctamente",
        data=_map_reserva_v1(reserva),
        success=True,
    )
