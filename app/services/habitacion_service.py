# ─────────────────────────────────────────────────────────────
# SERVICIO DE HABITACIONES — HU-021 (CRUD de habitaciones)
# ─────────────────────────────────────────────────────────────

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.habitacion_schema import HabitacionCreateV1, HabitacionUpdateV1
from app.repository.database.models import Habitacion, Hotel, TipoHabitacion
from app.repository.habitacion_repository import HabitacionRepository
from app.repository.hotel_repository import HotelRepository
from app.repository.reserva_repository import ReservaRepository


class HabitacionService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = HabitacionRepository(db)
        self.hoteles = HotelRepository(db)
        self.reservas = ReservaRepository(db)

    def _rol(self, usuario) -> str:
        return getattr(getattr(usuario, "rol", None), "nombre", "")

    def _puede_gestionar_hotel(self, usuario, hotel: Hotel) -> bool:
        return self._rol(usuario) == "admin" or hotel.propietario_id == usuario.id

    def _hotel_o_404(self, hotel_id: int) -> Hotel:
        hotel = self.hoteles.get_by_id(hotel_id)
        if not hotel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hotel no encontrado")
        return hotel

    def _habitacion_o_404(self, habitacion_id: int) -> Habitacion:
        hab = self.repo.get_by_id(habitacion_id)
        if not hab:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habitación no encontrada")
        return hab

    def _asegurar_gestor(self, usuario, hotel: Hotel):
        if not self._puede_gestionar_hotel(usuario, hotel):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes permisos para administrar habitaciones de este hotel")

    def _resolver_tipo(self, nombre: str) -> TipoHabitacion:
        nombre = nombre.strip().upper()
        stmt = select(TipoHabitacion).where(func.upper(TipoHabitacion.nombre) == nombre)
        tipo = self.db.scalars(stmt).first()
        if tipo:
            return tipo
        tipo = TipoHabitacion(nombre=nombre, descripcion=None)
        self.db.add(tipo)
        self.db.flush()
        return tipo

    def _siguiente_numero(self, hotel_id: int) -> str:
        stmt = select(func.count(Habitacion.id)).where(Habitacion.hotel_id == hotel_id)
        n = (self.db.scalar(stmt) or 0) + 1
        # ensure uniqueness
        while self.repo.get_by_hotel_y_numero(hotel_id, str(n)):
            n += 1
        return str(n)

    def _estado_respuesta(self, estado: str) -> str:
        e = (estado or "").upper()
        if e == "DISPONIBLE":
            return "ACTIVA"
        return e

    def _estado_db(self, estado: str) -> str:
        return estado.strip().upper()

    def to_data(self, hab: Habitacion) -> dict:
        tipo_nombre = hab.tipo.nombre if getattr(hab, "tipo", None) else None
        return {
            "id": hab.id,
            "hotel_id": hab.hotel_id,
            "tipo": (tipo_nombre or "").upper(),
            "capacidad": hab.capacidad,
            "tarifa_base": hab.precio_base,
            "estado": self._estado_respuesta(hab.estado),
        }

    def listar_por_hotel(self, hotel_id: int, usuario) -> list[dict]:
        hotel = self._hotel_o_404(hotel_id)
        self._asegurar_gestor(usuario, hotel)
        habitaciones = self.repo.list_by_hotel(hotel_id, incluir_todos=True)
        return [self.to_data(h) for h in habitaciones if self._estado_respuesta(h.estado) != "RETIRADA"]

    def obtener(self, habitacion_id: int, usuario) -> dict:
        hab = self._habitacion_o_404(habitacion_id)
        hotel = self._hotel_o_404(hab.hotel_id)
        self._asegurar_gestor(usuario, hotel)
        if self._estado_respuesta(hab.estado) == "RETIRADA":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habitación no encontrada")
        return self.to_data(hab)

    def crear(self, hotel_id: int, data: HabitacionCreateV1, usuario) -> dict:
        hotel = self._hotel_o_404(hotel_id)
        self._asegurar_gestor(usuario, hotel)
        tipo = self._resolver_tipo(data.tipo)
        hab = Habitacion(
            numero=self._siguiente_numero(hotel_id),
            capacidad=data.capacidad,
            precio_base=data.tarifa_base,
            estado=self._estado_db(data.estado),
            hotel_id=hotel_id,
            tipo_id=tipo.id,
        )
        self.repo.add(hab)
        self.repo.commit()
        self.db.refresh(hab)
        return self.to_data(hab)

    def actualizar(self, habitacion_id: int, data: HabitacionUpdateV1, usuario) -> dict:
        hab = self._habitacion_o_404(habitacion_id)
        hotel = self._hotel_o_404(hab.hotel_id)
        self._asegurar_gestor(usuario, hotel)
        if self._estado_respuesta(hab.estado) == "RETIRADA":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habitación no encontrada")

        cambios = data.model_dump(exclude_unset=True)
        if "tipo" in cambios and cambios["tipo"] is not None:
            hab.tipo_id = self._resolver_tipo(cambios["tipo"]).id
        if "capacidad" in cambios and cambios["capacidad"] is not None:
            hab.capacidad = cambios["capacidad"]
        if "tarifa_base" in cambios and cambios["tarifa_base"] is not None:
            hab.precio_base = cambios["tarifa_base"]
        if "estado" in cambios and cambios["estado"] is not None:
            hab.estado = self._estado_db(cambios["estado"])

        self.repo.commit()
        self.db.refresh(hab)
        return self.to_data(hab)

    def eliminar(self, habitacion_id: int, usuario) -> dict:
        hab = self._habitacion_o_404(habitacion_id)
        hotel = self._hotel_o_404(hab.hotel_id)
        self._asegurar_gestor(usuario, hotel)
        if self._estado_respuesta(hab.estado) == "RETIRADA":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habitación no encontrada")
        # Retiro lógico: conserva trazabilidad incluso si tiene reservas
        hab.estado = "RETIRADA"
        self.repo.commit()
        self.db.refresh(hab)
        return self.to_data(hab)
