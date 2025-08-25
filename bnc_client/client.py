# Archivo: bnc_client/client.py

import logging
import os
import json
import requests
from datetime import datetime, time
from dotenv import load_dotenv

from .crypto_utils import calculate_sha256, encrypt_aes, decrypt_aes

# Cargar variables de entorno desde el archivo .env
load_dotenv()

CACHE_FILE_PATH = "bnc_session.json"
BNC_URL_PRODUCTION = "https://servicios.bncenlinea.com:16000/api"
BNC_URL_DEVELOPMENT = "https://servicios.bncenlinea.com:16500/api"

# Seleccionar la URL base según la variable de entorno
# Si BNC_ENVIRONMENT no está definida, se usará 'development' por defecto.
ENVIRONMENT = os.getenv("BNC_ENVIRONMENT", "development")

if ENVIRONMENT == "production":
    BASE_URL = BNC_URL_PRODUCTION
    logging.info("Ejecutando en modo PRODUCCIÓN.")
else:
    BASE_URL = BNC_URL_DEVELOPMENT
    logging.info("Ejecutando en modo DESARROLLO.")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class BNCAPIError(Exception):
    """
    Excepción personalizada para errores de la API del BNC.
    """
    def __init__(self, message, status_code=None, raw_response_text=None):
        super().__init__(message)
        self.status_code = status_code
        self.raw_response_text = raw_response_text

    def __str__(self):
        # Hacemos que la representación en string de la excepción sea más informativa
        if self.status_code:
            return f"[Status {self.status_code}] {super().__str__()}"
        return super().__str__()

class BNCClient:
    def __init__(self):
        self.client_guid = os.getenv("BNC_CLIENT_GUID")
        self.master_key = os.getenv("BNC_MASTER_KEY")
        self.account_number = os.getenv("BNC_ACCOUNT_NUMBER")
        self.client_id = os.getenv("BNC_CLIENT_ID")
        
        if not all([self.client_guid, self.master_key, self.account_number, self.client_id]):
            raise ValueError(
                "Asegúrese de que todas las variables de entorno BNC_* estén definidas en el archivo .env: "
                "BNC_CLIENT_GUID, BNC_MASTER_KEY, BNC_ACCOUNT_NUMBER, BNC_CLIENT_ID"
            )
        
        self.working_key = None
        self.key_expiry = None
        logging.info("BNCClient inicializado.")

        # Intentamos cargar la clave desde la caché al inicializar
        self._load_key_from_cache()
        logging.info("BNCClient inicializado.")

    def _load_key_from_cache(self):
        """Intenta cargar la working_key desde un archivo de caché."""
        try:
            if os.path.exists(CACHE_FILE_PATH):
                with open(CACHE_FILE_PATH, 'r') as f:
                    cache_data = json.load(f)
                    expiry_str = cache_data.get("key_expiry")
                    # Convertimos la fecha guardada de string a objeto datetime
                    expiry_dt = datetime.fromisoformat(expiry_str)

                    # Si la clave aún es válida, la cargamos
                    if expiry_dt > datetime.now():
                        self.working_key = cache_data.get("working_key")
                        self.key_expiry = expiry_dt
                        logging.info(f"Clave de trabajo cargada desde la caché. Válida hasta: {self.key_expiry}")
                    else:
                        logging.info("La clave de trabajo en caché ha expirado.")
        except (IOError, json.JSONDecodeError, TypeError) as e:
            logging.info(f"No se pudo leer el archivo de caché, se solicitará una nueva clave. Error: {e}")
            # Si hay algún error, simplemente ignoramos la caché

    def _save_key_to_cache(self):
        """Guarda la working_key y su fecha de expiración en el archivo de caché."""
        if self.working_key and self.key_expiry:
            cache_data = {
                "working_key": self.working_key,
                # Guardamos la fecha en formato ISO 8601, que es un estándar
                "key_expiry": self.key_expiry.isoformat()
            }
            try:
                with open(CACHE_FILE_PATH, 'w') as f:
                    json.dump(cache_data, f)
                logging.info("Clave de trabajo guardada en caché.")
            except IOError as e:
                logging.info(f"Error al guardar la clave en caché: {e}")
    
    def _get_working_key(self):
        """Se autentica para obtener una nueva clave de trabajo y la guarda en caché."""
        logging.info("Solicitando nueva clave de trabajo...")
        endpoint = "/Auth/LogOn"
        url = f"{BASE_URL}{endpoint}"
        
        payload_data = {"ClientGUID": self.client_guid}
        payload_str = json.dumps(payload_data)

        encrypted_value = encrypt_aes(payload_str, self.master_key)
        validation_hash = calculate_sha256(payload_str)
        
        request_body = {
            "ClientGUID": self.client_guid,
            "Reference": "",
            "Value": encrypted_value,
            "Validation": validation_hash,
            "swTestOperation": False
        }
        
        try:
            response = requests.post(url, json=request_body, timeout=30, verify=False)
            response.raise_for_status()
            
            response_data = response.json()
            if response_data.get("status") != "OK":
                raise BNCAPIError(f"Error en la autenticación: {response_data.get('message')}")
            
            decrypted_value_str = decrypt_aes(response_data["value"], self.master_key)
            decrypted_data = json.loads(decrypted_value_str)
            
            self.working_key = decrypted_data.get("WorkingKey")
            self.key_expiry = datetime.combine(datetime.now().date(), time.max)
            
            logging.info(f"Nueva clave de trabajo obtenida. Válida hasta: {self.key_expiry}")

            # Guardar la nueva clave en la caché
            self._save_key_to_cache()

        except requests.exceptions.RequestException as e:
            raise BNCAPIError(f"Error de comunicación durante la autenticación: {e}")
    
    def _ensure_working_key(self):
        """Asegura que tengamos una clave de trabajo válida, solicitándola si es necesario."""
        if not self.working_key or (self.key_expiry and datetime.now() >= self.key_expiry):
            logging.info("Clave de trabajo no válida o expirada.")
            self._get_working_key()

    def _make_request(self, endpoint: str, payload_data: dict, reference: str = "") -> dict:
        """
        Método genérico para realizar peticiones a la API usando la clave de trabajo.
        """
        self._ensure_working_key()
        
        url = f"{BASE_URL}{endpoint}"
        payload_str = json.dumps(payload_data)
        
        # Cifrado y hash con la CLAVE DE TRABAJO
        encrypted_value = encrypt_aes(payload_str, self.working_key)
        validation_hash = calculate_sha256(payload_str)

        request_body = {
            "ClientGUID": self.client_guid,
            "Reference": reference,
            "Value": encrypted_value,
            "Validation": validation_hash,
            "swTestOperation": False
        }
        
        try:
            response = requests.post(url, json=request_body, timeout=15)
            response.raise_for_status()

            response_data = response.json()
            if response_data.get("status") != "OK":
                error_msg = f"La API del BNC devolvió un error: {response_data.get('message')}"
                logging.error(error_msg)
                # --- MODIFICACIÓN: Pasamos el texto crudo a la excepción ---
                raise BNCAPIError(error_msg, raw_response_text=response.text)

            # Descifrado de la respuesta con la CLAVE DE TRABAJO
            decrypted_value_str = decrypt_aes(response_data["value"], self.working_key)
            return json.loads(decrypted_value_str)

        except requests.exceptions.HTTPError as e:
            error_msg = f"Error HTTP al comunicarse con {endpoint}."
            logging.error(error_msg)
            # Pasamos el mensaje, el status_code y el cuerpo de la respuesta a nuestra excepción
            raise BNCAPIError(error_msg, status_code=e.response.status_code, raw_response_text=e.response.text)
        
        except json.JSONDecodeError as e:
            error_msg = f"La respuesta de {endpoint} no es un JSON válido."
            logging.error(error_msg)
            # También pasamos el texto crudo aquí
            raise BNCAPIError(error_msg, raw_response_text=response.text)
            
        except requests.exceptions.RequestException as e:
            error_msg = f"Error de comunicación general en {endpoint}: {e}"
            logging.critical(error_msg)
            raise BNCAPIError(error_msg) # Aquí no hay response, así que no pasamos más datos

    # == MÉTODOS DE CONSULTA (YA IMPLEMENTADOS O SIMILARES) ==

    def get_current_balance(self) -> dict:
        """Consulta el saldo actual de la cuenta principal afiliada a la API."""
        logging.info("Consultando saldo actual...")
        endpoint = "/Position/Current"
        payload = {"ClientID": self.client_id}
        reference = f"balance_query_{int(datetime.now().timestamp())}"
        return self._make_request(endpoint, payload, reference)

    def get_recent_history(self) -> dict:
        """Consulta el historial de movimientos de los últimos 3 días."""
        logging.info("Consultando historial de movimientos recientes...")
        endpoint = "/Position/History"
        payload = {"ClientID": self.client_id, "AccountNumber": self.account_number}
        reference = f"history_query_{int(datetime.now().timestamp())}"
        return self._make_request(endpoint, payload, reference)

    def get_history_by_date(self, start_date: str, end_date: str) -> dict:
        """
        Consulta el historial de movimientos en un rango de fechas.
        Las fechas deben estar en formato 'YYYY-MM-DD'.
        """
        logging.info(f"Consultando historial desde {start_date} hasta {end_date}...")
        endpoint = "/Position/HistoryByDate"
        # La API espera el formato "yyyy/M/dThh:mm:ss", aquí asumimos el día completo.
        start_dt_str = f"{start_date.replace('-', '/')}T00:00:00"
        end_dt_str = f"{end_date.replace('-', '/')}T23:59:59"
        
        payload = {
            "ClientID": self.client_id,
            "AccountNumber": self.account_number,
            "StartDate": start_dt_str,
            "EndDate": end_dt_str,
        }
        reference = f"history_date_query_{int(datetime.now().timestamp())}"
        return self._make_request(endpoint, payload, reference)

    def validate_transaction(self, reference: int, amount: float = None, date_movement: str = None) -> dict:
        """
        Consulta una transacción específica por su referencia.
        'date_movement' debe estar en formato 'YYYY-MM-DD'.
        """
        logging.info(f"Validando transacción con referencia {reference}...")
        endpoint = "/Position/Validate"
        
        payload = {
            "ClientID": self.client_id,
            "AccountNumber": self.account_number,
            "Reference": reference,
        }
        if amount:
            payload["Amount"] = amount
        if date_movement:
            payload["DateMovement"] = f"{date_movement.replace('-', '/')}T00:00:00"
            
        return self._make_request(endpoint, payload, str(reference))
    
    def validate_p2p_payment(self, phone_number: str, bank_code: int, amount: float, reference: int) -> dict:
        """Valida un pago móvil P2P ya realizado por un cliente."""
        logging.info(f"Validando pago P2P con referencia {reference}...")
        endpoint = "/Position/ValidateP2P"
        payload = {
            "AccountNumber": self.account_number, "ClientID": self.client_id,
            "PhoneNumber": phone_number, "BankCode": int(bank_code),
            "Amount": amount, "Reference": reference,
        }
        return self._make_request(endpoint, payload, str(reference))

    def get_bank_list(self) -> dict:
        """Obtiene la lista de bancos activos."""
        logging.info("Obteniendo lista de bancos...")
        endpoint = "/Services/Banks"
        payload = {} # El payload es un objeto JSON vacío
        reference = f"banks_query_{int(datetime.now().timestamp())}"
        return self._make_request(endpoint, payload, reference)

    # == MÉTODOS DE OPERACIONES (EMISIONES Y TRANSACCIONES) ==

    def send_p2p_payment(self, amount: float, beneficiary_id: str, beneficiary_name: str, 
                         beneficiary_phone: str, description: str, 
                         beneficiary_bank_code: int = 191) -> dict:
        """Emite un Pago Móvil (P2P) desde la cuenta de la empresa."""
        logging.info(f"Enviando pago P2P a {beneficiary_name}...")
        endpoint = "/MobPayment/SendP2P"
        
        payload = {
            "Amount": amount,
            "BeneficiaryBankCode": beneficiary_bank_code,
            "BeneficiaryCellPhone": beneficiary_phone,
            "BeneficiaryID": beneficiary_id,
            "BeneficiaryName": beneficiary_name,
            "Description": description,
        }
        reference = f"p2p_send_{int(datetime.now().timestamp())}"
        return self._make_request(endpoint, payload, reference)

    def send_c2p_request(self, amount: float, debtor_id: str, debtor_phone: str, 
                        token: str, terminal: str, debtor_bank_code: int = 191) -> dict:
        """Emite una solicitud de cobro (C2P) a un cliente."""
        logging.info(f"Enviando solicitud C2P a {debtor_id}...")
        endpoint = "/MobPayment/SendC2P"
        
        payload = {
            "Amount": amount,
            "DebtorBankCode": debtor_bank_code,
            "DebtorCellPhone": debtor_phone,
            "DebtorID": debtor_id,
            "Terminal": terminal,
            "Token": token,
        }
        reference = f"c2p_req_{int(datetime.now().timestamp())}"
        return self._make_request(endpoint, payload, reference)

    def send_pos_virtual_transaction(self, amount: float, card_number: str, expiration_date: str, 
                                     cardholder_name: str, account_type: int, cvv: int, card_pin: int, 
                                     cardholder_id: int, affiliation_number: int, 
                                     card_type: int = 3, tx_identifier: str = "TxDefault") -> dict:
        """
        Procesa una transacción de Punto de Venta (POS) Virtual.
        'expiration_date' debe estar en formato 'MMYYYY'.
        """
        logging.info(f"Procesando pago con tarjeta para {cardholder_name}...")
        endpoint = "/Transaction/Send"
        
        payload = {
            "TransactionIdentifier": tx_identifier,
            "Amount": amount,
            "idCardType": card_type,
            "CardNumber": card_number,
            "dtExpiration": expiration_date,
            "CardHolderName": cardholder_name,
            "AccountType": account_type,
            "CVV": cvv,
            "CardPIN": card_pin,
            "CardHolderID": cardholder_id,
            "AffiliationNumber": affiliation_number,
        }
        reference = f"pos_tx_{int(datetime.now().timestamp())}"
        return self._make_request(endpoint, payload, reference)
