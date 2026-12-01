# ─────────────────────────────────────────────────────────────
# SERVICIO DE PAGOS — HU-062 (enviar solicitud de pago)
# y HU-052 (procesar pago con pasarela simulada)
# ─────────────────────────────────────────────────────────────

import os
import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.schemas.pago_schema import ProcesarPagoRequest, SolicitudPagoCreate
from app.repository.database.models import Pago, Reserva
from app.repository.notificacion_repository import NotificacionRepository
from app.repository.pago_repository import PagoRepository
from app.repository.reserva_repository import ReservaRepository


class PagoService:

    def __init__(self, db: Session):
        self.db = db
        self.repo = PagoRepository(db)
        self.reservas = ReservaRepository(db)

    # ── HU-062: solicitud de pago ───────────────────────────
    def solicitar(self, data: SolicitudPagoCreate) -> Pago:
        reserva = self._reserva(data.reserva_id)

        if reserva.estado in ("cancelada", "completada"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"No se puede pagar una reserva '{reserva.estado}'"
            )

        activo = self.repo.get_activo(reserva.id)
        if activo and activo.estado == "pagado":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La reserva ya está pagada"
            )
        if activo and activo.estado == "pendiente":
            return activo  # ya hay una solicitud en curso

        pago = Pago(
            monto=reserva.total,
            moneda="COP",
            metodo=data.metodo,
            estado="pendiente",
            referencia_externa=None,
            fecha_pago=None,
            reserva_id=reserva.id
        )
        self.repo.add(pago)
        self.repo.commit()
        self.repo.flush()
        return pago

    # ── HU-062: enviar solicitud al proveedor (integración) ──
    def enviar_solicitud_proveedor(self, transaccion_id: int, referencia: str, importe, moneda: str) -> Pago:
        pago = self._pago(transaccion_id)

        if pago.estado not in ("pendiente", "PENDIENTE"):
            # Idempotencia: si ya se envió y tiene referencia, devolverla
            if pago.referencia_externa and pago.estado in ("PENDIENTE", "pendiente", "ENVIADO", "ENVIADA"):
                return pago
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La transacción no está en un estado válido para enviar solicitud",
            )

        if Decimal(str(importe)) != Decimal(str(pago.monto)):
            # no revelar detalles internos excesivos; pero validar consistencia
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El importe no coincide con la transacción")
        if str(moneda).upper() != str(pago.moneda).upper():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La moneda no coincide con la transacción")

        # Idempotencia/reintento: si ya tiene referencia externa, no duplicar
        if pago.referencia_externa:
            return pago

        proveedor_api_key = os.getenv("PAGO_PROVEEDOR_API_KEY", "simulado")
        proveedor_url = os.getenv("PAGO_PROVEEDOR_URL", "https://proveedor.example/pagos")
        timeout_seg = int(os.getenv("PAGO_PROVEEDOR_TIMEOUT", "10"))

        # Simulación controlada del proveedor
        ref_norm = referencia.strip().upper()
        if ref_norm.startswith("BADCREDS"):
            # No registrar credenciales
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Error de autenticación con el proveedor de pagos")
        if ref_norm.startswith("TIMEOUT"):
            # Queda pendiente de conciliación
            pago.estado = "PENDIENTE"
            self.db.commit()
            self.db.refresh(pago)
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Tiempo de espera agotado con el proveedor. Transacción pendiente de conciliación")
        if ref_norm.startswith("INVALIDRESP"):
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Respuesta inválida del proveedor de pagos")

        # "Envío" simulado exitoso
        _ = (proveedor_api_key, proveedor_url, timeout_seg)  # usados desde config segura, no loguear
        referencia_proveedor = f"PAY-{uuid.uuid4().hex[:10].upper()}"
        pago.referencia_externa = referencia_proveedor
        pago.estado = "PENDIENTE"
        self.db.commit()
        self.db.refresh(pago)
        return pago

    # ── HU-052: procesar pago ───────────────────────────────
    def procesar(
        self,
        pago_id: int,
        data: ProcesarPagoRequest
    ) -> Pago:
        pago = self._pago(pago_id)

        if pago.estado == "pagado":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El pago ya fue procesado"
            )
        if pago.estado == "reembolsado":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El pago fue reembolsado"
            )

        reserva = self._reserva(pago.reserva_id)

        if reserva.estado == "cancelada":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La reserva fue cancelada"
            )

        # ── Pasarela SIMULADA: tarjeta terminada en 0000 falla ──
        tarjeta = (data.numero_tarjeta or "").strip()
        if tarjeta.endswith("0000"):
            pago.estado = "fallido"
            self.repo.commit()
            self.repo.flush()
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Pago rechazado por la pasarela simulada"
            )

        pago.estado = "pagado"
        pago.referencia_externa = f"SIM-{uuid.uuid4().hex[:10].upper()}"
        pago.fecha_pago = datetime.utcnow()

        # Confirmar la reserva y enviar la confirmación (HU-068)
        reserva.estado = "confirmada"
        hotel_nombre = "el hotel"
        detalle = self.reservas.get_detalle(reserva.id)
        if detalle and detalle.habitacion:
            hotel = self.reservas.get_hotel(detalle.habitacion.hotel_id)
            if hotel:
                hotel_nombre = hotel.nombre

        self._notificar_confirmacion(reserva, hotel_nombre)

        self.repo.commit()
        self.repo.flush()
        return pago

    # ── Reembolso ───────────────────────────────────────────
    def reembolsar(self, pago_id: int, motivo: str | None = None) -> Pago:
        pago = self._pago(pago_id)

        if pago.estado == "reembolsado":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El pago ya fue reembolsado"
            )
        if pago.estado != "pagado":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Solo se pueden reembolsar pagos realizados"
            )

        reserva = self._reserva(pago.reserva_id)
        if reserva.estado != "cancelada":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Primero se debe cancelar la reserva para reembolsar"
            )

        pago.estado = "reembolsado"
        pago.fecha_pago = datetime.utcnow()

        self.repo.commit()
        self.repo.flush()
        return pago

    # ── Consultas ───────────────────────────────────────────
    def obtener(self, pago_id: int) -> Pago:
        return self._pago(pago_id)

    def listar_por_reserva(self, reserva_id: int) -> list[Pago]:
        self._reserva(reserva_id)
        return self.repo.list_by_reserva(reserva_id)

    # ── HU-052 v1: iniciar pago con proveedor externo ───────
    def iniciar_pago(self, reserva_id: int, metodo_pago: str, idempotency_key: str, usuario_actual) -> Pago:
        existente = self.repo.get_by_idempotency_key(idempotency_key)
        if existente:
            if existente.reserva_id != reserva_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="La clave de idempotencia ya fue usada para otra reserva",
                )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un pago iniciado con esta clave de idempotencia",
            )

        reserva = self._reserva(reserva_id)

        if reserva.usuario_id != usuario_actual.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para pagar esta reserva",
            )

        if reserva.estado in ("cancelada", "completada"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"No se puede pagar una reserva '{reserva.estado}'",
            )

        # Si ya está pagada/confirmada con pago realizado, no duplicar
        pago_pagado = next((p for p in reserva.pagos if p.estado in ("pagado", "PAGADO")), None)
        if reserva.estado in ("confirmada", "pagada") or pago_pagado:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La reserva ya tiene un pago confirmado",
            )

        # Idempotencia por reserva: si ya hay pago pendiente para esta reserva, rechazar
        pendiente = next((p for p in reserva.pagos if p.estado in ("pendiente", "PENDIENTE") and p.idempotency_key), None)
        if pendiente:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un pago pendiente para esta reserva",
            )

        # Simulación de integración con proveedor externo
        referencia = f"PROV-{uuid.uuid4().hex[:12].upper()}"
        url_proveedor = f"https://proveedor.example/pago/{referencia.lower()}"

        # Simulación controlada
        metodo_norm = metodo_pago.strip().upper()
        proveedor_rechaza = metodo_norm == "PROVEEDOR_RECHAZO"
        proveedor_timeout = metodo_norm == "PROVEEDOR_TIMEOUT"

        try:
            estado_pago = "RECHAZADO" if proveedor_rechaza else "PENDIENTE"
            pago = Pago(
                monto=reserva.total,
                moneda="COP",
                metodo=metodo_pago,
                estado=estado_pago,
                referencia_externa=referencia,
                idempotency_key=idempotency_key,
                url_proveedor=url_proveedor,
                fecha_creacion=datetime.utcnow(),
                fecha_pago=None,
                reserva_id=reserva.id,
            )
            self.repo.add(pago)
            self.repo.commit()
            self.repo.flush()
            if proveedor_timeout:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Tiempo de espera agotado con el proveedor. Pago pendiente de conciliación.",
                )
            return pago
        except HTTPException:
            raise
        except Exception:
            self.db.rollback()
            existente = self.repo.get_by_idempotency_key(idempotency_key)
            if existente:
                return existente
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo iniciar el pago con el proveedor",
            )

    # ── Auxiliares ──────────────────────────────────────────
    def _pago(self, pago_id: int) -> Pago:
        pago = self.repo.get_by_id(pago_id)
        if not pago:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Pago no encontrado"
            )
        return pago

    def _reserva(self, reserva_id: int) -> Reserva:
        reserva = self.reservas.get_by_id(reserva_id)
        if not reserva:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reserva no encontrada"
            )
        return reserva

    def _notificar_confirmacion(self, reserva: Reserva, hotel_nombre: str) -> None:
        notificaciones = NotificacionRepository(self.db)
        notificaciones.crear(
            usuario_id=reserva.usuario_id,
            tipo="confirmacion_reserva",
            asunto=f"Reserva #{reserva.id} confirmada",
            contenido=(
                f"Tu pago por {reserva.total} COP fue aprobado. "
                f"Reserva #{reserva.id} en {hotel_nombre}: "
                f"entrada {reserva.fecha_entrada:%d/%m/%Y}, "
                f"salida {reserva.fecha_salida:%d/%m/%Y}, "
                f"{reserva.huespedes} huésped(es)."
            ),
            reserva_id=reserva.id
        )
