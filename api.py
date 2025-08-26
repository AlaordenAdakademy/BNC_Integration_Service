from fastapi import FastAPI, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
import os

from bnc_client.client import BNCClient, BNCAPIError

# --- Inicialización ---
app = FastAPI(
    title="BNC Integration Service",
    description="Un microservicio para interactuar con la API del BNC."
)

# Instancia única del cliente BNC
bnc_client = BNCClient()

# --- Seguridad: Proteger tu API con una clave ---
API_KEY = os.getenv("INTERNAL_API_KEY") # Carga desde .env o usa un default
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def get_api_key(api_key_header: str = Security(api_key_header)):
    if api_key_header == API_KEY:
        return api_key_header
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API Key"
        )

# --- Modelos de Datos (Pydantic) para validar las entradas ---
class ValidateTransactionRequest(BaseModel):
    reference: int
    amount: float = None
    date_movement: str = None

class ValidateP2PRequest(BaseModel):
    phone_number: str
    bank_code: int
    amount: float
    reference: int

# --- Endpoints de la API ---
@app.post("/validate", dependencies=[Security(get_api_key)])
async def validate_transaction_endpoint(request_data: ValidateTransactionRequest):
    """
    Endpoint para validar una transacción por referencia.
    """
    try:
        response = bnc_client.validate_transaction(
            reference=request_data.reference,
            amount=request_data.amount,
            date_movement=request_data.date_movement
        )
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/validate-p2p", dependencies=[Security(get_api_key)])
async def validate_p2p_endpoint(request_data: ValidateP2PRequest):
    """
    Endpoint para validar un Pago Móvil (P2P).
    """
    try:
        response = bnc_client.validate_p2p_payment(
            phone_number=request_data.phone_number,
            bank_code=request_data.bank_code,
            amount=request_data.amount,
            reference=request_data.reference
        )
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        # Lanza una excepción HTTP que n8n entenderá como un error
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/balance", dependencies=[Security(get_api_key)])
async def get_balance_endpoint():
    """
    Endpoint para obtener el saldo actual.
    """
    try:
        response = bnc_client.get_current_balance()
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/history/recent", dependencies=[Security(get_api_key)])
async def get_recent_history_endpoint():
    try:
        response = bnc_client.get_recent_history()
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=500, detail=str(e))
