import base64, os, hmac, hashlib, datetime
from passlib.context import CryptContext
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import jwt
from config import AES_KEY_B64, CNIC_HMAC_KEY, JWT_SECRET, JWT_EXPIRE_HOURS

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password):
    # Use base64 encoding of SHA256 to stay well under 72 bytes (44 chars)
    pw_digest = base64.b64encode(
        hashlib.sha256(password.encode()).digest()
    ).decode('utf-8')
    return pwd.hash(pw_digest)

def verify_password(password: str, hashed: str) -> bool:
    # Must use the SAME encoding as hash_password
    pw_digest = base64.b64encode(
        hashlib.sha256(password.encode()).digest()
    ).decode('utf-8')
    return pwd.verify(pw_digest, hashed)

# Initialize AES key properly
if not AES_KEY_B64 or AES_KEY_B64.strip() == "":
    AES_KEY = AESGCM.generate_key(bit_length=256)
    print("WARNING: Generated new AES key. Add this to your .env file:")
    print(f"AES_KEY_B64={base64.b64encode(AES_KEY).decode()}")
else:
    try:
        AES_KEY = base64.b64decode(AES_KEY_B64)
        if len(AES_KEY) not in [16, 24, 32]:  # 128, 192, or 256 bits
            raise ValueError("Invalid AES key length")
    except Exception as e:
        print(f"Error decoding AES_KEY_B64: {e}")
        AES_KEY = AESGCM.generate_key(bit_length=256)
        print("Generated new AES key. Add this to your .env file:")
        print(f"AES_KEY_B64={base64.b64encode(AES_KEY).decode()}")

def encrypt_cnic(cnic: str) -> str:
    aesgcm = AESGCM(AES_KEY)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, cnic.encode(), None)
    return base64.b64encode(nonce + ct).decode()

def decrypt_cnic(enc: str) -> str:
    raw = base64.b64decode(enc)
    nonce = raw[:12]
    ct = raw[12:]
    aesgcm = AESGCM(AES_KEY)
    return aesgcm.decrypt(nonce, ct, None).decode()

def cnic_hmac(cnic: str) -> str:
    digest = hmac.new(CNIC_HMAC_KEY.encode(), cnic.encode(), hashlib.sha256).digest()
    return base64.b64encode(digest).decode()

def create_token(user_id: str):
    payload = {
        "user_id": user_id, 
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=JWT_EXPIRE_HOURS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def decode_token(token: str):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except Exception:
        return None