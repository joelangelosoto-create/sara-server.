"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

app = FastAPI()

# Definimos la estructura de los datos
class VitalSignsInput(BaseModel):
    ritmo_cardiaco: int
    oxigeno: int
    responsable: str  # Agregado para el parche v1.1

class SaraResponse(BaseModel):
    status: str
    mensaje: str
    mensaje_voz: str  # Agregado para el parche v1.1

@app.get("/")
def home():
    return {"message": "SARA Server Online"}

@app.post("/v1/monitor", response_model=SaraResponse)
def monitor_signs(data: VitalSignsInput):
    # Lógica simple de detección
    if data.ritmo_cardiaco > 100 or data.oxigeno < 90:
        msg = f"Alerta médica para {data.responsable}. Signos fuera de rango."
        return SaraResponse(status="ALERTA", mensaje=msg, mensaje_voz=msg)
    
    return SaraResponse(status="NORMAL", mensaje="Signos estables", mensaje_voz="Todo está bien")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)                        ║
╚══════════════════════════════════════════════════════════════════════════════╝

CAMBIOS INCLUIDOS:
  A. VitalSignsInput  → agrega campo  "responsable"
  B. SaraResponse     → agrega campo  "mensaje_voz"
  C. SaraEngine       → agrega método generate_voice_message()
  D. /v1/monitor      → usa responsable + mensaje_voz en evento y respuesta

Aplica cada bloque de "REEMPLAZAR" directamente en sara_server.py.
"""

# ═════════════════════════════════════════════════════════════════════════════
# CAMBIO A — Modelo VitalSignsInput
# Agrega el campo "responsable" que viene desde el cliente.
# ─────────────────────────────────────────────────────────────────────────────
# REEMPLAZAR el bloque completo de VitalSignsInput con:

class VitalSignsInput(BaseModel):
    """
    Payload que envía cada dispositivo al endpoint /v1/monitor.

    Ejemplo de JSON enviado por un dispositivo:
    {
        "ID_dispositivo":          "UCI-BED-03",
        "ritmo_cardiaco":          112,
        "oxigeno_spO2":            91.5,
        "frecuencia_respiratoria": 24,
        "temperatura":             38.9,
        "responsable":             "Dr. Juan"
    }
    """
    ID_dispositivo:            str   = Field(...,  example="UCI-BED-03")
    ritmo_cardiaco:            float = Field(...,  ge=0,  le=300, description="lpm")
    oxigeno_spO2:              float = Field(...,  ge=0,  le=100, description="%")
    frecuencia_respiratoria:   float = Field(...,  ge=0,  le=60,  description="rpm")
    temperatura:               float = Field(...,  ge=30, le=45,  description="grados C")
    responsable:               str   = Field("Sin especificar", example="Dr. Juan")


# ═════════════════════════════════════════════════════════════════════════════
# CAMBIO B — Modelo SaraResponse
# Agrega el campo "mensaje_voz" generado 100% en el servidor.
# ─────────────────────────────────────────────────────────────────────────────
# REEMPLAZAR el bloque completo de SaraResponse con:

class SaraResponse(BaseModel):
    """Respuesta estructurada del motor SARA."""
    evento_id:      str
    timestamp:      str
    dispositivo:    str
    estado:         str          # "Normal" | "Posible Anomalia" | "Alta Probabilidad de Riesgo"
    certeza:        float        # 0.0 – 1.0
    observaciones:  list[str]
    mensaje_voz:    str          # <-- NUEVO: listo para reproducir en el cliente
    almacenado:     bool
    signos_vitales: dict


# ═════════════════════════════════════════════════════════════════════════════
# CAMBIO C — SaraEngine: método generate_voice_message()
# Agrega este método DENTRO de la clase SaraEngine,
# justo después de _compute_deviation_score().
# ─────────────────────────────────────────────────────────────────────────────
# AGREGAR dentro de class SaraEngine:

    @staticmethod
    def generate_voice_message(estado: str, dispositivo: str, responsable: str) -> str:
        """
        Genera el mensaje de voz según el estado clínico.
        Toda la lógica permanece en el servidor; el cliente solo reproduce el texto.

        Principios del mensaje:
          - Lenguaje profesional en español
          - No afirma diagnósticos definitivos
          - Varía el tono según la gravedad
          - Incluye ID del dispositivo y responsable
        """
        if estado == "Normal":
            return (
                f"Sistema SARA. Dispositivo {dispositivo}. "
                f"Paciente estable. Signos vitales dentro de parámetros normales. "
                f"Sin acción requerida, {responsable}."
            )
        elif estado == "Posible Anomalia":
            return (
                f"Atención, {responsable}. Dispositivo {dispositivo}. "
                f"Posible anomalía detectada en signos vitales. "
                f"Se recomienda monitoreo continuo e intervención preventiva."
            )
        else:  # Alta Probabilidad de Riesgo
            return (
                f"Alerta crítica. {responsable}, verificar inmediatamente. "
                f"Dispositivo {dispositivo}. "
                f"Alta probabilidad de riesgo en paciente. "
                f"Se requiere atención médica urgente."
            )


# ═════════════════════════════════════════════════════════════════════════════
# CAMBIO D — Ruta /v1/monitor
# Integra responsable y mensaje_voz en el flujo completo.
# ─────────────────────────────────────────────────────────────────────────────
# REEMPLAZAR el bloque completo de la función monitor_vitals con:

@app.post("/v1/monitor", response_model=SaraResponse, tags=["Monitoreo"])
async def monitor_vitals(
    payload: VitalSignsInput,
    current_user: TokenData = Depends(require_device),
):
    """
    Endpoint principal de SARA v1.1.

    Flujo:
      1. Recibe signos vitales + responsable desde el cliente
      2. SaraEngine analiza y clasifica
      3. SaraEngine genera el mensaje_voz (lógica 100% en servidor)
      4. Persiste evento solo si estado != Normal
      5. Devuelve respuesta completa incluyendo mensaje_voz listo para TTS
    """
    analysis     = sara_engine.analyze(payload)
    mensaje_voz  = sara_engine.generate_voice_message(
        estado       = analysis["estado"],
        dispositivo  = payload.ID_dispositivo,
        responsable  = payload.responsable,
    )
    evento_id  = str(uuid.uuid4())
    timestamp  = datetime.now(timezone.utc).isoformat()
    almacenado = analysis["estado"] != "Normal"

    event_record = {
        "evento_id":      evento_id,
        "timestamp":      timestamp,
        "dispositivo":    payload.ID_dispositivo,
        "responsable":    payload.responsable,          # <-- NUEVO
        "estado":         analysis["estado"],
        "certeza":        analysis["certeza"],
        "observaciones":  analysis["observaciones"],
        "mensaje_voz":    mensaje_voz,                  # <-- NUEVO
        "reglas_activas": analysis.get("reglas_activas", []),
        "almacenado":     almacenado,
        "signos_vitales": {
            "ritmo_cardiaco":          payload.ritmo_cardiaco,
            "oxigeno_spO2":            payload.oxigeno_spO2,
            "frecuencia_respiratoria": payload.frecuencia_respiratoria,
            "temperatura":             payload.temperatura,
        },
        "reportado_por":  current_user.username,
    }

    if almacenado:
        event_store.save(event_record)

    return SaraResponse(
        evento_id      = evento_id,
        timestamp      = timestamp,
        dispositivo    = payload.ID_dispositivo,
        estado         = analysis["estado"],
        certeza        = analysis["certeza"],
        observaciones  = analysis["observaciones"],
        mensaje_voz    = mensaje_voz,                   # <-- NUEVO
        almacenado     = almacenado,
        signos_vitales = event_record["signos_vitales"],
    )
