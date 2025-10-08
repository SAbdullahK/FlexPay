from dotenv import load_dotenv
import os

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI","mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "flexpay")

JWT_SECRET = os.getenv("JWT_SECRET","dev_jwt_secret")
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", 12))

AES_KEY_B64 = os.getenv("AES_KEY_B64")
CNIC_HMAC_KEY = os.getenv("CNIC_HMAC_KEY", "dev_cnic_hmac_key")

SMS_ENABLED = os.getenv("SMS_ENABLED", "false").lower() in ("1","true","yes")
INFOBIP_API_KEY = os.getenv("INFOBIP_API_KEY")
INFOBIP_SENDER = os.getenv("INFOBIP_SENDER", "FlexPay")

TWILIO_SID = os.getenv("TWILIO_SID")
TWILIO_AUTH = os.getenv("TWILIO_AUTH")
TWILIO_PHONE = os.getenv("TWILIO_PHONE")

OTP_EXPIRY_SECONDS = int(os.getenv("OPT_EXPIRY_SECONDS", 300))

