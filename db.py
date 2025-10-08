from pymongo import MongoClient, ASCENDING
from config import MONGO_URI, DB_NAME

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

users_col = db["users"]
tx_col = db["transactions"]
kyc_col = db["kyc"]
otp_col = db["otps"]
dispute_col = db["disputes"]
notifications_col = db["notifications"]
bank_col = db["bank"]

def ensure_indexes():
    users_col.create_index([("email", ASCENDING)], unique=True, sparse=True)
    users_col.create_index([("phone", ASCENDING)], unique=True, sparse=True)
    users_col.create_index([("cnic_hmac", ASCENDING)], unique=False, sparse=True)
    otp_col.create_index("expires_at", expireAfterSeconds=0)
    tx_col.create_index([("sender", ASCENDING)])
    tx_col.create_index([("reciever", ASCENDING)])
    kyc_col.create_index([("status", ASCENDING)])

ensure_indexes()
