# ─────────────────────────────────────────────────────────────
# SCHEMAS DE EVALUACIÓN — HU-076 (CRUD de evaluaciones)
# ─────────────────────────────────────────────────────────────

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class EvaluacionCreateV1(BaseModel):
    calificacion: int = Field(..., ge=1, le=5, description="Rango permitido: 1 a 5")
    comentario: str | None = Field(None, max_length=2000)


class EvaluacionUpdateV1(BaseModel):
    calificacion: int | None = Field(None, ge=1, le=5, description="Rango permitido: 1 a 5")
    comentario: str | None = Field(None, max_length=2000)


class EvaluacionDataV1(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reserva_id: int
    usuario_id: int
    hotel_id: int
    calificacion: int
    comentario: str | None = None
    estado: str
    fecha_creacion: datetime | None = None


class ApiResponse(BaseModel, Generic[T]):
    mensaje: str
    data: T | None = None
    success: bool = True
