# ─────────────────────────────────────────────────────────────
# SCHEMAS DE HOTEL — HU-016 (CRUD de hoteles)
# ─────────────────────────────────────────────────────────────

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


class HotelCreate(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=150)
    descripcion: str | None = Field(None, max_length=1000)
    direccion: str = Field(..., min_length=3, max_length=200)
    ciudad: str = Field(..., min_length=2, max_length=100)
    pais: str = Field(..., min_length=2, max_length=100)
    telefono: str | None = Field(None, max_length=30)
    propietario_id: int | None = Field(
        None,
        description="Si no se envía, se usa el primer propietario registrado"
    )


class HotelUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=2, max_length=150)
    descripcion: str | None = Field(None, max_length=1000)
    direccion: str | None = Field(None, min_length=3, max_length=200)
    ciudad: str | None = Field(None, min_length=2, max_length=100)
    pais: str | None = Field(None, min_length=2, max_length=100)
    telefono: str | None = Field(None, max_length=30)


class HotelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    descripcion: str | None
    direccion: str
    ciudad: str
    pais: str
    telefono: str | None
    activo: bool
    propietario_id: int
    propietario_nombre: str | None = None


# ── HU-016 v1 ───────────────────────────────────────────────
ESTADOS_HOTEL = {"BORRADOR", "PUBLICADO", "RETIRADO"}


class HotelCreateV1(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=150)
    descripcion: str | None = Field(None, max_length=1000)
    direccion: str = Field(..., min_length=3, max_length=200)
    ciudad: str = Field(..., min_length=2, max_length=100)
    pais: str = Field(default="Colombia", min_length=2, max_length=100)
    telefono: str | None = Field(None, max_length=30)
    estado: str = Field(default="BORRADOR")
    propietario_id: int | None = None

    @field_validator("estado")
    @classmethod
    def estado_valido(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in ESTADOS_HOTEL:
            raise ValueError(f"Estado inválido. Válidos: {', '.join(sorted(ESTADOS_HOTEL))}")
        return v


class HotelUpdateV1(BaseModel):
    nombre: str | None = Field(None, min_length=2, max_length=150)
    descripcion: str | None = Field(None, max_length=1000)
    direccion: str | None = Field(None, min_length=3, max_length=200)
    ciudad: str | None = Field(None, min_length=2, max_length=100)
    pais: str | None = Field(None, min_length=2, max_length=100)
    telefono: str | None = Field(None, max_length=30)
    estado: str | None = None

    @field_validator("estado")
    @classmethod
    def estado_valido(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().upper()
        if v not in ESTADOS_HOTEL:
            raise ValueError(f"Estado inválido. Válidos: {', '.join(sorted(ESTADOS_HOTEL))}")
        return v


class HotelDataV1(BaseModel):
    id: int
    nombre: str
    ciudad: str
    direccion: str | None = None
    pais: str | None = None
    estado: str
    descripcion: str | None = None
    telefono: str | None = None
    activo: bool | None = None


class ApiResponse(BaseModel, Generic[T]):
    mensaje: str
    data: T | None = None
    success: bool = True
