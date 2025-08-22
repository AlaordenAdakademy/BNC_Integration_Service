# Archivo: bnc_client/crypto_utils.py

import hashlib
import base64
from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Util.Padding import pad, unpad
from Crypto.Hash import SHA1

# --- Parámetros cruciales replicados de la implementación .NET del BNC ---
SALT = b'Ivan Medvedev' 
ITERATIONS = 1000
KEY_SIZE_BYTES = 32
IV_SIZE_BYTES = 16


def calculate_sha256(payload_string: str) -> str:
    """
    Calcula el hash SHA256 de un string y lo devuelve en formato hexadecimal.
    """
    return hashlib.sha256(payload_string.encode('utf-8')).hexdigest()


def _derive_key_iv(password: str) -> tuple[bytes, bytes]:
    """
    Deriva la clave de cifrado y el Vector de Inicialización (IV) a partir de una contraseña.
    """
    derived_bytes = PBKDF2(
        password, 
        SALT, 
        dkLen=KEY_SIZE_BYTES + IV_SIZE_BYTES, 
        count=ITERATIONS, 
        hmac_hash_module=SHA1
    )
    key = derived_bytes[:KEY_SIZE_BYTES]
    iv = derived_bytes[KEY_SIZE_BYTES:]
    return key, iv


def encrypt_aes(plaintext_str: str, key_str: str) -> str:
    """
    Cifra un string usando AES/CBC/PKCS7, replicando la lógica del BNC.
    """
    key, iv = _derive_key_iv(key_str)
    cipher = AES.new(key, AES.MODE_CBC, iv)
    
    plaintext_bytes = plaintext_str.encode('utf-16-le')
    
    padded_bytes = pad(plaintext_bytes, AES.block_size)
    ciphertext_bytes = cipher.encrypt(padded_bytes)
    
    return base64.b64encode(ciphertext_bytes).decode('utf-8')


def decrypt_aes(base64_ciphertext: str, key_str: str) -> str:
    """
    Descifra un string en Base64 que fue cifrado con la lógica del BNC.
    """
    key, iv = _derive_key_iv(key_str)
    cipher = AES.new(key, AES.MODE_CBC, iv)
    
    ciphertext_bytes = base64.b64decode(base64_ciphertext)
    decrypted_padded_bytes = cipher.decrypt(ciphertext_bytes)
    
    decrypted_bytes = unpad(decrypted_padded_bytes, AES.block_size)
    
    return decrypted_bytes.decode('utf-16-le')