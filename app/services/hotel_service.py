# ─────────────────────────────────────────────────────────────
# SERVICIO DE HOTELES — HU-016 (CRUD de hoteles)
# ─────────────────────────────────────────────────────────────

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.schemas.hotel_schema import HotelCreate, HotelCreateV1, HotelUpdate, HotelUpdateV1
from app.repository.database.models import Hotel, Usuario
from app.repository.hotel_repository import HotelRepository
from app.repository.usuario_repository import UsuarioRepository


class HotelService:

    def __init__(self, db: Session):
        self.db = db
        self.repo = HotelRepository(db)
        self.usuarios = UsuarioRepository(db)

    # ── Consultas ───────────────────────────────────────────
    def listar(
        self,
        ciudad: str | None = None,
        pais: str | None = None,
        nombre: str | None = None,
        incluir_inactivos: bool = False
    ) -> list[Hotel]:
        return self.repo.list_filtrado(
            ciudad=ciudad,
            pais=pais,
            nombre=nombre,
            incluir_inactivos=incluir_inactivos
        )

    def obtener(self, hotel_id: int, incluir_inactivo: bool = False) -> Hotel:
        hotel = self.repo.get_by_id(hotel_id)
        if not hotel or (not hotel.activo and not incluir_inactivo):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Hotel no encontrado"
            )
        return hotel

    # ── Crear ───────────────────────────────────────────────
    def crear(self, data: HotelCreate) -> Hotel:
        propietario = self._resolver_propietario(data.propietario_id)

        hotel = Hotel(
            nombre=data.nombre.strip().title(),
            descripcion=data.descripcion,
            direccion=data.direccion.strip(),
            ciudad=data.ciudad.strip().title(),
            pais=data.pais.strip().title(),
            telefono=data.telefono,
            activo=True,
            propietario_id=propietario.id
        )
        self.repo.add(hotel)
        self.repo.commit()
        self.repo.flush()
        return hotel

    # ── Actualizar ──────────────────────────────────────────
    def actualizar(self, hotel_id: int, data: HotelUpdate) -> Hotel:
        hotel = self.obtener(hotel_id, incluir_inactivo=True)
        cambios = data.model_dump(exclude_unset=True)

        for campo, valor in cambios.items():
            if valor is None and campo != "descripcion":
                continue
            if isinstance(valor, str):
                valor = valor.strip()
                if campo in ("nombre", "ciudad", "pais"):
                    valor = valor.title()
            setattr(hotel, campo, valor)

        self.repo.commit()
        self.repo.flush()
        return hotel

    # ── Eliminar (borrado lógico) ───────────────────────────
    def eliminar(self, hotel_id: int) -> Hotel:
        hotel = self.obtener(hotel_id, incluir_inactivo=True)
        if not hotel.activo:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El hotel ya está desactivado"
            )
        hotel.activo = False
        self.repo.commit()
        self.repo.flush()
        return hotel

    # ── HU-016 v1 ───────────────────────────────────────────
    def _rol(self, usuario) -> str:
        return getattr(getattr(usuario, "rol", None), "nombre", "")

    def _asegurar_gestor(self, usuario):
        if self._rol(usuario) not in {"admin", "propietario"}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes permisos para modificar hoteles")

    def _asegurar_gestor_hotel(self, usuario, hotel: Hotel):
        rol = self._rol(usuario)
        if rol == "admin":
            return
        if rol == "propietario" and hotel.propietario_id == usuario.id:
            return
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes permisos para modificar este hotel")

    def listar_v1(self):
        return self.repo.list_filtrado(incluir_inactivos=True)

    def obtener_v1(self, hotel_id: int) -> Hotel:
        hotel = self.repo.get_by_id(hotel_id)
        if not hotel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hotel no encontrado")
        return hotel

    def crear_v1(self, data: HotelCreateV1, usuario_actual) -> Hotel:
        self._asegurar_gestor(usuario_actual)
        propietario_id = data.propietario_id or (usuario_actual.id if self._rol(usuario_actual) == "propietario" else None)
        propietario = self._resolver_propietario(propietario_id)
        estado = data.estado.upper()
        if estado == "PUBLICADO":
            # requisitos mínimos ya validados por schema; asegurar no vacío
            pass
        hotel = Hotel(
            nombre=data.nombre.strip().title(),
            descripcion=data.descripcion,
            direccion=data.direccion.strip(),
            ciudad=data.ciudad.strip().title(),
            pais=data.pais.strip().title(),
            telefono=data.telefono,
            activo=estado != "RETIRADO",
            estado=estado,
            propietario_id=propietario.id,
        )
        self.repo.add(hotel)
        self.repo.commit()
        self.repo.flush()
        return hotel

    def actualizar_v1(self, hotel_id: int, data: HotelUpdateV1, usuario_actual) -> Hotel:
        hotel = self.obtener_v1(hotel_id)
        self._asegurar_gestor_hotel(usuario_actual, hotel)
        cambios = data.model_dump(exclude_unset=True)
        if "estado" in cambios and cambios["estado"]:
            cambios["estado"] = cambios["estado"].upper()
            if cambios["estado"] == "RETIRADO":
                cambios["activo"] = False
            elif cambios["estado"] in {"BORRADOR", "PUBLICADO"}:
                cambios["activo"] = True
        for campo, valor in cambios.items():
            if valor is None and campo not in {"descripcion", "telefono"}:
                continue
            if isinstance(valor, str) and campo in {"nombre", "ciudad", "pais", "direccion"}:
                valor = valor.strip()
                if campo in {"nombre", "ciudad", "pais"}:
                    valor = valor.title()
            setattr(hotel, campo, valor)
        self.repo.commit()
        self.repo.flush()
        return hotel

    def eliminar_v1(self, hotel_id: int, usuario_actual) -> Hotel:
        hotel = self.obtener_v1(hotel_id)
        self._asegurar_gestor_hotel(usuario_actual, hotel)
        # retiro lógico, conserva trazabilidad
        hotel.activo = False
        hotel.estado = "RETIRADO"
        self.repo.commit()
        self.repo.flush()
        return hotel

    # ── Auxiliares ──────────────────────────────────────────
    def _resolver_propietario(self, propietario_id: int | None) -> Usuario:
        if propietario_id:
            propietario = self.usuarios.get_by_id(propietario_id)
            if not propietario:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="El propietario indicado no existe"
                )
            return propietario

        propietarios = self.usuarios.list_all(
            activo=True, rol="propietario", limit=1
        )
        if not propietarios:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "No hay usuarios con rol 'propietario'; "
                    "crea uno primero o envía propietario_id"
                )
            )
        return propietarios[0]
