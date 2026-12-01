# ─────────────────────────────────────────────────────────────
# ROUTER DE INTEGRACIONES — HU-062
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.schemas.pago_schema import ApiResponse, SolicitudProveedorData, SolicitudProveedorRequest
from app.repository.database.session import get_db
from app.services.pago_service import PagoService

router = APIRouter(prefix="/api/v1/integraciones/pagos", tags=["Integraciones Pagos"])


@router.post(
    "/solicitudes",
    response_model=ApiResponse[SolicitudProveedorData],
    status_code=status.HTTP_201_CREATED,
    summary="HU-062: enviar solicitud de pago al proveedor",
)
def enviar_solicitud_proveedor(data: SolicitudProveedorRequest, db: Session = Depends(get_db)):
    pago = PagoService(db).enviar_solicitud_proveedor(
        transaccion_id=data.transaccion_id,
        referencia=data.referencia,
        importe=data.importe,
        moneda=data.moneda,
    )
    return ApiResponse(
        mensaje="Solicitud enviada al proveedor",
        data=SolicitudProveedorData(
            transaccion_id=pago.id,
            referencia_proveedor=pago.referencia_externa,
            estado=pago.estado,
        ),
        success=True,
    )