import random, datetime
from db import otp_col
from config import OTP_EXPIRY_SECONDS

def generate_otp():
    return str(random.randint(100000, 999999))

def store_otp(phone: str, otp: str):
    expires_at = datetime.datetime.utcnow() + datetime.timedelta(seconds=OTP_EXPIRY_SECONDS)
    otp_col.insert_one({"phone": phone, "otp": otp, "expires_at": expires_at})

def verify_otp(phone: str, otp: str):
    rec = otp_col.find_one({"phone": phone, "otp": otp})
    if not rec : return False

    if rec.get("expires_at") and rec["expires_at"] < datetime.datetime.utcnow():
        otp_col.delete_one({"_id": rec["_id"]})
        return False
    otp_col.delete_one({"_id": rec["_id"]})
    return True