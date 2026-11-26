"""Pruebas de seguridad HMAC, autenticación fail-closed e idempotencia C2P."""
import hashlib
import hmac
import json
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import api  # noqa: E402


class _FakeBNCClient:
    def __init__(self):
        self.c2p_calls = 0

    def send_c2p_request(self, amount, debtor_id, debtor_phone, token, terminal=None, debtor_bank_code=191, sw_test=False):
        self.c2p_calls += 1
        return {"Reference": f"REF-{self.c2p_calls}", "Amount": amount, "swTestOperation": sw_test}

    def reverse_c2p_request(self, transaction_id, terminal=None, sw_test=False):
        return {"Reversed": True, "IdTransaction": transaction_id}


def _sign(secret: str, payload: dict, ts: int | None = None) -> tuple[bytes, dict[str, str]]:
    ts_val = str(ts if ts is not None else int(time.time()))
    body_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), f"{ts_val}.".encode("utf-8") + body_bytes, hashlib.sha256).hexdigest()
    return body_bytes, {
        "Content-Type": "application/json",
        "X-API-Key": secret,
        "X-BNC-Timestamp": ts_val,
        "X-BNC-Signature": sig,
    }


def _reset_api_state():
    api._failed_auth_attempts.clear()
    api._c2p_idempotency.clear()


def test_fail_closed_when_internal_key_unset(monkeypatch):
    _reset_api_state()
    monkeypatch.delenv("INTERNAL_API_KEY", raising=False)
    client = TestClient(api.app)
    resp = client.get("/balance", headers={"X-API-Key": "anything"})
    assert resp.status_code == 503


def test_wrong_api_key_rejected(monkeypatch):
    _reset_api_state()
    monkeypatch.setenv("INTERNAL_API_KEY", "super-secret-key")
    client = TestClient(api.app)
    resp = client.get("/balance", headers={"X-API-Key": "wrong"})
    assert resp.status_code == 401


def test_c2p_requires_valid_hmac_and_fresh_timestamp(monkeypatch):
    _reset_api_state()
    secret = "super-secret-key"
    monkeypatch.setenv("INTERNAL_API_KEY", secret)
    fake_client = _FakeBNCClient()
    monkeypatch.setattr(api, "get_bnc_client", lambda: fake_client)

    client = TestClient(api.app)
    payload = {
        "amount": 150.0,
        "debtor_id": "V12345678",
        "debtor_phone": "584121234567",
        "token": "99887766",
        "debtor_bank_code": 134,
        "sw_test": True,
    }

    # Sin firma HMAC
    r_no_sig = client.post("/send-c2p", json=payload, headers={"X-API-Key": secret})
    assert r_no_sig.status_code == 401

    # Timestamp expirado (>300s)
    body_old, hdrs_old = _sign(secret, payload, ts=int(time.time()) - 600)
    r_old = client.post("/send-c2p", content=body_old, headers=hdrs_old)
    assert r_old.status_code == 401

    # Firma manipulada
    body_bad, hdrs_bad = _sign(secret, payload)
    hdrs_bad["X-BNC-Signature"] = "0" * 64
    r_bad = client.post("/send-c2p", content=body_bad, headers=hdrs_bad)
    assert r_bad.status_code == 401
    assert fake_client.c2p_calls == 0


def test_c2p_success_and_idempotency_blocks_double_debit(monkeypatch):
    _reset_api_state()
    secret = "super-secret-key"
    monkeypatch.setenv("INTERNAL_API_KEY", secret)
    fake_client = _FakeBNCClient()
    monkeypatch.setattr(api, "get_bnc_client", lambda: fake_client)

    client = TestClient(api.app)
    payload = {
        "amount": 250.5,
        "debtor_id": "V12345678",
        "debtor_phone": "584121234567",
        "token": "11223344",
        "debtor_bank_code": 105,
        "sw_test": True,
    }

    body, hdrs = _sign(secret, payload)
    hdrs["X-Idempotency-Key"] = "flow_tok_abc_1"
    r1 = client.post("/send-c2p", content=body, headers=hdrs)
    assert r1.status_code == 200
    assert r1.json()["status"] == "OK"
    assert r1.json()["data"]["Reference"] == "REF-1"
    assert fake_client.c2p_calls == 1

    # Reintento con misma llave de idempotencia -> 409 Conflict sin re-cobrar
    body2, hdrs2 = _sign(secret, payload)
    hdrs2["X-Idempotency-Key"] = "flow_tok_abc_1"
    r2 = client.post("/send-c2p", content=body2, headers=hdrs2)
    assert r2.status_code == 409
    assert r2.json()["status"] == "DUPLICATE"
    assert fake_client.c2p_calls == 1
