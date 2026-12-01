# ─────────────────────────────────────────────────────────────
# SCHEMAS DE HABITACIÓN — HU-021 (CRUD de habitaciones)
# ─────────────────────────────────────────────────────────────

from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")

ESTADOS_HABITACION = {"ACTIVA", "INACTIVA", "MANTENIMIENTO", "RETIRADA"}


class HabitacionCreateV1(BaseModel):
    tipo: str = Field(..., min_length=2, max_length=100)
    capacidad: int = Field(..., ge=1)
    tarifa_base: Decimal = Field(..., gt=0)
    estado: str = Field(default="ACTIVA")

    @field_validator("tipo")
    @classmethod
    def tipo_limpio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tipo es requerido")
        return v.upper()

    @field_validator("estado")
    @classmethod
    def estado_valido(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in ESTADOS_HABITACION - {"RETIRADA"}:
            raise ValueError("Estado inválido: ACTIVA | INACTIVA | MANTENIMIENTO")
        return v


class HabitacionUpdateV1(BaseModel):
    tipo: str | None = Field(None, min_length=2, max_length=100)
    capacidad: int | None = Field(None, ge=1)
    tarifa_base: Decimal | None = Field(None, gt=0)
    estado: str | None = None

    @field_validator("tipo")
    @classmethod
    def tipo_limpio(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Tipo es requerido")
        return v.upper()

    @field_validator("estado")
    @classmethod
    def estado_valido(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().upper()
        if v not in ESTADOS_HABITACION:
            raise ValueError("Estado inválido: ACTIVA | INACTIVA | MANTENIMIENTO | RETIRADA")
        return v


class HabitacionDataV1(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    hotel_id: int
    tipo: str
    capacidad: int
    tarifa_base: Decimal
    estado: str


class ApiResponse(BaseModel, Generic[T]):
    mensaje: str
    data: T | None = None
    success: bool = True
