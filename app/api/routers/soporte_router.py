# ─────────────────────────────────────────────────────────────
# ROUTER DE SOPORTE / TICKETS — HU-092
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.schemas.asistencia_schema import ApiResponse, TicketCreateRequest, TicketData
from app.dependencies.auth import get_current_user
from app.repository.database.session import get_db
from app.services.asistencia_service import AsistenciaService

router = APIRouter(prefix="/api/v1/soporte/tickets", tags=["Soporte"])


def _estado_api(estado: str) -> str:
    mapa = {"abierta": "ABIERTO", "en_proceso": "EN_PROCESO", "respondida": "RESPONDIDA", "cerrada": "CERRADA"}
    return mapa.get(estado, estado.upper())


def _categoria_api(solicitud) -> str:
    if solicitud.categoria:
        return solicitud.categoria.upper()
    tipo_map = {"consulta": "CONSULTA", "queja": "CONSULTA", "solicitud": "RESERVA", "incidencia": "CONSULTA"}
    return tipo_map.get(solicitud.tipo, "CONSULTA")


@router.post(
    "",
    response_model=ApiResponse[TicketData],
    status_code=status.HTTP_201_CREATED,
    summary="HU-092: crear solicitud de asistencia",
)
def crear_ticket(
    data: TicketCreateRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    solicitud = AsistenciaService(db).crear_ticket(
        usuario_actual=current_user,
        categoria=data.categoria,
        asunto=data.asunto,
        descripcion=data.descripcion,
        reserva_id=data.reserva_id,
    )
    return ApiResponse(
        mensaje="Solicitud de asistencia creada",
        data=TicketData(
            id=solicitud.id,
            categoria=_categoria_api(solicitud),
            estado=_estado_api(solicitud.estado),
            reserva_id=solicitud.reserva_id,
            asunto=solicitud.asunto,
        ),
        success=True,
    )


@router.get(
    "/{ticket_id}",
    response_model=ApiResponse[TicketData],
    summary="HU-092: consultar ticket de asistencia",
)
def obtener_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    solicitud = AsistenciaService(db).obtener_ticket(ticket_id, current_user)
    return ApiResponse(
        mensaje="Solicitud consultada correctamente",
        data=TicketData(
            id=solicitud.id,
            categoria=_categoria_api(solicitud),
            estado=_estado_api(solicitud.estado),
            reserva_id=solicitud.reserva_id,
            asunto=solicitud.asunto,
        ),
        success=True,
    )