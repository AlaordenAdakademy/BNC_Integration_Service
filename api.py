import hashlib
import hmac
import os
import threading
import time
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Security, status
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from bnc_client.client import BNCAPIError, BNCClient

_env_mode = os.getenv("BNC_ENVIRONMENT", "development").lower()
_enable_docs = _env_mode != "production" or os.getenv("ENABLE_DOCS", "false").lower() == "true"

app = FastAPI(
    title="BNC Integration Service",
    description="Microservicio centralizado y endurecido para interactuar con la API del BNC (P2P + C2P).",
    docs_url="/docs" if _enable_docs else None,
    redoc_url="/redoc" if _enable_docs else None,
    openapi_url="/openapi.json" if _enable_docs else None,
)

# --- Estado interno thread-safe ---
_client_lock = threading.Lock()
_bnc_client: Optional[BNCClient] = None

_auth_lock = threading.Lock()
_failed_auth_attempts: dict[str, list[float]] = {}
MAX_AUTH_FAILURES_PER_MIN = 10
AUTH_WINDOW_SECONDS = 60

_idem_lock = threading.Lock()
_c2p_idempotency: dict[str, dict[str, Any]] = {}
IDEMPOTENCY_TTL_SECONDS = 600
HMAC_MAX_SKEW_SECONDS = 300


def get_bnc_client() -> BNCClient:
    global _bnc_client
    with _client_lock:
        if _bnc_client is None:
            _bnc_client = BNCClient()
        return _bnc_client


def _get_configured_api_key() -> str:
    return (os.getenv("INTERNAL_API_KEY") or "").strip()


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def get_api_key(
    request: Request,
    provided_key: Optional[str] = Security(api_key_header),
) -> str:
    expected_key = _get_configured_api_key()
    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service authentication not configured",
        )

    ip = _client_ip(request)
    now = time.time()
    with _auth_lock:
        recent = [ts for ts in _failed_auth_attempts.get(ip, []) if now - ts < AUTH_WINDOW_SECONDS]
        if recent:
            _failed_auth_attempts[ip] = recent
        elif ip in _failed_auth_attempts:
            del _failed_auth_attempts[ip]

        if len(recent) >= MAX_AUTH_FAILURES_PER_MIN:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed authentication attempts",
            )

    if provided_key and hmac.compare_digest(provided_key.encode("utf-8"), expected_key.encode("utf-8")):
        return provided_key

    with _auth_lock:
        _failed_auth_attempts.setdefault(ip, []).append(now)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing API Key",
    )


async def verify_signed_request(
    request: Request,
    x_bnc_timestamp: Optional[str] = Header(default=None, alias="X-BNC-Timestamp"),
    x_bnc_signature: Optional[str] = Header(default=None, alias="X-BNC-Signature"),
    api_key: str = Security(get_api_key),
) -> bytes:
    """Verifica firma HMAC-SHA256 y ventana temporal anti-replay para operaciones financieras."""
    if not x_bnc_timestamp or not x_bnc_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-BNC-Timestamp or X-BNC-Signature header",
        )

    try:
        ts = int(x_bnc_timestamp)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-BNC-Timestamp",
        ) from exc

    if abs(time.time() - ts) > HMAC_MAX_SKEW_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Request timestamp expired or outside allowed clock skew",
        )

    raw_body = await request.body()
    signing_payload = f"{ts}.".encode("utf-8") + raw_body
    expected_sig = hmac.new(
        api_key.encode("utf-8"),
        signing_payload,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(x_bnc_signature.strip().lower(), expected_sig.lower()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid HMAC request signature",
        )

    return raw_body


def _prune_idempotency(now: float) -> None:
    expired = [k for k, v in _c2p_idempotency.items() if now - v["ts"] > IDEMPOTENCY_TTL_SECONDS]
    for k in expired:
        del _c2p_idempotency[k]


# --- Modelos de Datos (Pydantic) ---
class ValidateTransactionRequest(BaseModel):
    reference: int
    amount: Optional[float] = None
    date_movement: Optional[str] = None


class ValidateP2PRequest(BaseModel):
    phone_number: str
    bank_code: int
    amount: float
    reference: int


class SendC2PRequest(BaseModel):
    amount: float = Field(..., gt=0)
    debtor_id: str = Field(..., min_length=4)
    debtor_phone: str = Field(..., min_length=7)
    token: str = Field(..., min_length=4)
    debtor_bank_code: int = 191
    terminal: Optional[str] = None
    sw_test: bool = False


class ReverseC2PRequest(BaseModel):
    transaction_id: int
    terminal: Optional[str] = None
    sw_test: bool = False


# --- Endpoints de la API ---
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "BNC_Integration_Service",
        "environment": os.getenv("BNC_ENVIRONMENT", "development"),
        "c2p_enabled": True,
    }


@app.post("/validate", dependencies=[Security(get_api_key)])
async def validate_transaction_endpoint(request_data: ValidateTransactionRequest):
    """Endpoint para validar una transacción por referencia."""
    try:
        response = get_bnc_client().validate_transaction(
            reference=request_data.reference,
            amount=request_data.amount,
            date_movement=request_data.date_movement,
        )
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/validate-p2p", dependencies=[Security(get_api_key)])
async def validate_p2p_endpoint(request_data: ValidateP2PRequest):
    """Endpoint para validar un Pago Móvil (P2P)."""
    try:
        response = get_bnc_client().validate_p2p_payment(
            phone_number=request_data.phone_number,
            bank_code=request_data.bank_code,
            amount=request_data.amount,
            reference=request_data.reference,
        )
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/send-c2p", dependencies=[Depends(verify_signed_request)])
async def send_c2p_endpoint(
    request_data: SendC2PRequest,
    x_idempotency_key: Optional[str] = Header(default=None, alias="X-Idempotency-Key"),
):
    """Emite un cobro C2P protegido por HMAC, timestamp anti-replay e idempotencia anti-doble-débito."""
    idem_key = (x_idempotency_key or "").strip() or hashlib.sha256(
        f"{request_data.debtor_phone}|{request_data.amount:.2f}|{request_data.token}".encode("utf-8")
    ).hexdigest()

    now = time.time()
    with _idem_lock:
        _prune_idempotency(now)
        if idem_key in _c2p_idempotency:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={
                    "status": "DUPLICATE",
                    "message": "Cobro C2P duplicado bloqueado por idempotencia.",
                    "data": _c2p_idempotency[idem_key].get("data"),
                },
            )
        _c2p_idempotency[idem_key] = {"state": "in_progress", "ts": now, "data": None}

    try:
        response = get_bnc_client().send_c2p_request(
            amount=request_data.amount,
            debtor_id=request_data.debtor_id,
            debtor_phone=request_data.debtor_phone,
            token=request_data.token,
            terminal=request_data.terminal,
            debtor_bank_code=request_data.debtor_bank_code,
            sw_test=request_data.sw_test,
        )
        with _idem_lock:
            _c2p_idempotency[idem_key] = {"state": "completed", "ts": time.time(), "data": response}
        return {"status": "OK", "message": "Cobro C2P procesado exitosamente", "data": response}
    except BNCAPIError as e:
        with _idem_lock:
            _c2p_idempotency.pop(idem_key, None)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        with _idem_lock:
            _c2p_idempotency.pop(idem_key, None)
        raise HTTPException(status_code=500, detail=f"Error interno en cobro C2P: {e}")


@app.post("/reverse-c2p", dependencies=[Depends(verify_signed_request)])
async def reverse_c2p_endpoint(request_data: ReverseC2PRequest):
    """Reversa una transacción C2P protegida por HMAC."""
    try:
        response = get_bnc_client().reverse_c2p_request(
            transaction_id=request_data.transaction_id,
            terminal=request_data.terminal,
            sw_test=request_data.sw_test,
        )
        return {"status": "OK", "message": "Reverso C2P procesado", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/balance", dependencies=[Security(get_api_key)])
async def get_balance_endpoint():
    """Endpoint para obtener el saldo actual."""
    try:
        response = get_bnc_client().get_current_balance()
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/history/recent", dependencies=[Security(get_api_key)])
async def get_recent_history_endpoint():
    """Consulta el historial de movimientos recientes."""
    try:
        response = get_bnc_client().get_recent_history()
        return {"status": "success", "data": response}
    except BNCAPIError as e:
        raise HTTPException(status_code=500, detail=str(e))
