from datetime import datetime, timedelta
from bson import ObjectId
from flask_bcrypt import Bcrypt
import jwt, os, hmac
from db import users_col

bcrypt = Bcrypt()

# ========================
# Config
# ========================
JWT_SECRET = os.getenv("JWT_SECRET", "dev_secret")
CNIC_HMAC_KEY = os.getenv("CNIC_HMAC_KEY", "replace_with_hmac_secret")


# ========================
# Utility: CNIC hash
# ========================
def cnic_hmac(cnic_raw: str):
    """Generate HMAC hash of CNIC for storage & lookup"""
    return hmac.new(CNIC_HMAC_KEY.encode(), cnic_raw.encode(), "sha256").hexdigest()


# ========================
# Model: User
# ========================
class User:
    def __init__(self, data):
        self._id = str(data.get("_id")) if data.get("_id") else None
        self.name = data.get("name")
        self.email = data.get("email")
        self.phone = data.get("phone")
        self.password = data.get("password")
        self.cnic_hmac = data.get("cnic_hmac")
        self.balance = data.get("balance", 0)
        self.kyc_status = data.get("kyc_status", "pending")  # pending | verified | rejected
        self.two_fa_enabled = data.get("two_fa_enabled", False)
        self.created_at = data.get("created_at", datetime.utcnow())
        self.updated_at = data.get("updated_at", datetime.utcnow())

    # ---------- CREATE ----------
    @staticmethod
    def create_user(name, email, phone, password, cnic_raw):
        """Create a new user in DB with hashed password & CNIC HMAC"""
        existing = users_col.find_one({"$or": [{"email": email}, {"phone": phone}]})
        if existing:
            return {"error": "user already exists"}

        hashed_pw = bcrypt.generate_password_hash(password).decode("utf-8")
        cnic_hash = cnic_hmac(cnic_raw)
        user_doc = {
            "name": name,
            "email": email,
            "phone": phone,
            "password": hashed_pw,
            "cnic_hmac": cnic_hash,
            "balance": 0.0,
            "kyc_status": "pending",
            "two_fa_enabled": False,
            "created_at": datetime.utcnow(),
        }
        users_col.insert_one(user_doc)
        return {"message": "user created", "user": User(user_doc).to_dict()}

    # ---------- AUTH ----------
    @staticmethod
    def authenticate(email_or_phone, password):
        """Login check"""
        user = users_col.find_one(
            {"$or": [{"email": email_or_phone}, {"phone": email_or_phone}]}
        )
        if not user:
            return None
        if not bcrypt.check_password_hash(user["password"], password):
            return None
        return User(user)

    # ---------- TOKEN ----------
    def generate_jwt(self):
        """Issue JWT token for user"""
        exp_time = datetime.utcnow() + timedelta(hours=int(os.getenv("JWT_EXPIRE_HOURS", 12)))
        payload = {"user_id": self._id, "exp": exp_time}
        token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
        return token

    # ---------- KYC ----------
    def set_kyc_status(self, status):
        """Update KYC status"""
        users_col.update_one({"_id": ObjectId(self._id)}, {"$set": {"kyc_status": status}})

    # ---------- 2FA ----------
    def enable_2fa(self, flag=True):
        users_col.update_one({"_id": ObjectId(self._id)}, {"$set": {"two_fa_enabled": flag}})

    # ---------- Serialization ----------
    def to_dict(self):
        return {
            "_id": self._id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "balance": self.balance,
            "kyc_status": self.kyc_status,
            "two_fa_enabled": self.two_fa_enabled,
            "created_at": self.created_at,
        }
