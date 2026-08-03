"""
Welli · Lead Scoring API
========================
Un solo endpoint: POST /score

Auth minima real: API key por header `X-API-Key`. Nada abierto.

Logica del score:
Se apoya en lo que salio en analysis/eda.py + icp.sql:
  - especialidad: fertilidad/bariatrica/estetica rinden mejor -> tier alto
  - num_sedes: relacion monotona con buen desempeno -> mas sedes, mas puntos
  - ciudad: Bogota/Medellin/Cali (tier-1) rinden algo mejor -> ajuste fino
  - antiguedad NO se usa: un lead nuevo no tiene antiguedad todavia,
    y el EDA mostro correlacion ~0 con conversion de todos modos.
  - NINGUN campo de `creditos` (mora, volumen, tasa_conversion) se usa aca:
    seria leakage, un lead no tiene creditos.

El resto del score viene de los campos "extra" que el propio aliado entrega
en el formulario (mecanismo de enriquecimiento de la hipotesis): uso de CRM,
cantidad de doctores, volumen mensual estimado -- son proxies de madurez
operativa, la misma senal que "num_sedes" ya demostro que funciona.
"""
import os
import secrets

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

load_dotenv()  # lee api/.env si existe -- para cambiar la key basta con editarlo y reiniciar

API_KEY = os.environ.get("WELLI_API_KEY", "dev-local-key-change-me")

app = FastAPI(title="Welli Lead Scoring API", version="1.0.0")

# CORS abierto solo para que el formulario (localhost:5173 en dev) pueda
# llamar al API. En produccion se restringe a los dominios reales.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST"],
    allow_headers=["*"],
)

ESPECIALIDADES_TIER_ALTO = {"fertilidad", "bariatrica", "estetica"}
ESPECIALIDADES_TIER_MEDIO = {"ortopedia", "oftalmologia", "odontologia", "ginecologia"}
# el resto (veterinaria, medicina_general, otro) = tier bajo

CIUDADES_TIER_1 = {"bogota", "medellin", "cali"}


class AliadoLead(BaseModel):
    # Disponibles desde que el lead entra -- lo unico que puede usar un
    # scoring de un prospecto sin historial.
    especialidad: str
    ciudad: str
    num_sedes: int = Field(ge=1, le=200)

    # Enriquecimiento: el propio aliado los llena en el formulario web.
    # Todos opcionales -- si no responde, no se le castiga, solo no suma.
    usa_crm: bool | None = None
    cantidad_doctores: int | None = Field(default=None, ge=0, le=500)
    volumen_mensual_pacientes: int | None = Field(default=None, ge=0)
    especialidades_secundarias: list[str] = Field(default_factory=list)

    @field_validator("especialidad", "ciudad")
    @classmethod
    def normaliza(cls, v: str) -> str:
        return v.strip().lower()


class ScoreBreakdown(BaseModel):
    especialidad: float
    num_sedes: float
    ciudad: float
    enriquecimiento: float


class ScoreResponse(BaseModel):
    score: int
    grade: str
    breakdown: ScoreBreakdown
    explicacion: str


def score_especialidad(especialidad: str) -> float:
    if especialidad in ESPECIALIDADES_TIER_ALTO:
        return 30.0
    if especialidad in ESPECIALIDADES_TIER_MEDIO:
        return 18.0
    return 8.0


def score_num_sedes(num_sedes: int) -> float:
    if num_sedes >= 5:
        return 25.0
    if num_sedes >= 3:
        return 20.0
    if num_sedes == 2:
        return 14.0
    return 8.0


def score_ciudad(ciudad: str) -> float:
    return 15.0 if ciudad in CIUDADES_TIER_1 else 7.0


def score_enriquecimiento(lead: AliadoLead) -> float:
    puntos = 0.0
    if lead.usa_crm:
        puntos += 8.0
    if lead.cantidad_doctores is not None:
        # hasta 12 pts, satura en 10+ doctores
        puntos += min(lead.cantidad_doctores, 10) * 1.2
    if lead.volumen_mensual_pacientes is not None:
        # hasta 10 pts, satura en 300+ pacientes/mes
        puntos += min(lead.volumen_mensual_pacientes, 300) / 300 * 10
    return round(min(puntos, 30.0), 1)


def grade_from_score(score: int) -> str:
    if score >= 75:
        return "A"
    if score >= 55:
        return "B"
    if score >= 35:
        return "C"
    return "D"


@app.post("/score", response_model=ScoreResponse)
def score_lead(lead: AliadoLead, x_api_key: str | None = Header(default=None)):
    if not x_api_key or not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="API key invalida o ausente")

    b = ScoreBreakdown(
        especialidad=score_especialidad(lead.especialidad),
        num_sedes=score_num_sedes(lead.num_sedes),
        ciudad=score_ciudad(lead.ciudad),
        enriquecimiento=score_enriquecimiento(lead),
    )
    total = round(b.especialidad + b.num_sedes + b.ciudad + b.enriquecimiento)
    grade = grade_from_score(total)

    explicacion = (
        f"Especialidad '{lead.especialidad}' aporta {b.especialidad} pts, "
        f"{lead.num_sedes} sede(s) aporta {b.num_sedes} pts, "
        f"ciudad '{lead.ciudad}' aporta {b.ciudad} pts, "
        f"info enriquecida aporta {b.enriquecimiento} pts -> grade {grade}."
    )

    return ScoreResponse(score=total, grade=grade, breakdown=b, explicacion=explicacion)


@app.get("/health")
def health():
    return {"status": "ok"}
