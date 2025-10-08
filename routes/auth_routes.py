from flask import Blueprint, request, jsonify
from db import users_col
from utils.security import hash_password, cnic_hmac, encrypt_cnic, create_token, decode_token, verify_password
from utils.otp import generate_otp,store_otp,verify_otp
from utils.sms import send_sms
import datetime
from bson import ObjectId

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.json or {}
    required = ["name","email","phone","password","cnic"]
    for r in required:
        if r not in data:
            return jsonify({"error": f"{r} required"}), 400

    if users_col.find_one({"email": data["email"]}):
        return jsonify({"error": "email exists"}), 400
    if users_col.find_one({"phone": data["phone"]}):
        return jsonify({"error": "phone exists"}), 400

    hashed = hash_password(data["password"])
    enc = encrypt_cnic(data["cnic"])
    ch = cnic_hmac(data["cnic"])

    # Optional: initial deposit
    balance = float(data.get("initial_balance", 0))
    if balance < 0:
        return jsonify({"error": "invalid initial balance"}), 400

    user = {
        "name": data["name"],
        "email": data["email"],
        "phone": data["phone"],
        "password": hashed,
        "cnic_enc": enc,
        "cnic_hmac": ch,
        "kyc_status": "not_submitted",
        "two_fa_enabled": True,
        "balance": balance,
        "created_at": datetime.datetime.utcnow()
    }

    res = users_col.insert_one(user)
    uid = str(res.inserted_id)
    return jsonify({"message":"registered","user_id": uid, "balance": balance}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.json or {}
    if "email" not in data and "phone" not in data:
        return jsonify({"error":"email or phone required"}), 400
    cred = {"email": data.get("email")} if data.get("email") else {"phone": data.get("phone")}
    user = users_col.find_one(cred)
    if not user:
        return jsonify({"error":"user not found"}), 404
    if not verify_password(data["password"], user["password"]):
        return jsonify({"error":"invalid password"}), 401
    # generate OTP for 2FA
    otp = generate_otp()
    store_otp(user["phone"], otp)
    send_sms(user["phone"], f"Your FlexPay login OTP is {otp}")
    return jsonify({"message":"OTP sent", "phone": user["phone"]})

@auth_bp.route("/verify-otp", methods=["POST"])
def verify_login_otp():
    data = request.json or {}
    phone = data.get("phone"); otp = data.get("otp")
    if not phone or not otp:
        return jsonify({"error":"phone & otp required"}), 400
    ok = verify_otp(phone, otp)
    if not ok:
        return jsonify({"error":"invalid/expired otp"}), 400
    user = users_col.find_one({"phone": phone})
    token = create_token(str(user["_id"]))
    return jsonify({"access_token": token})

@auth_bp.route("/profile", methods=["GET"])
def profile():
    # token from Authorization: Bearer <token>
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error":"unauthorized"}), 401
    user = users_col.find_one({"_id": ObjectId(payload["user_id"])})
    if not user: return jsonify({"error":"not found"}), 404
    # mask cnic (decrypt then mask)
    from utils.security import decrypt_cnic
    try:
        cnic = decrypt_cnic(user.get("cnic_enc",""))
        masked = cnic[:2] + "*******" + cnic[-1:] if cnic else None
    except Exception:
        masked = None
    return jsonify({"name": user.get("name"), "email": user.get("email"), "phone": user.get("phone"), "cnic_masked": masked, "kyc_status": user.get("kyc_status")})

@auth_bp.route("/profile", methods=["PUT"])
def update_profile():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error": "unauthorized"}), 401

    user = users_col.find_one({"_id": ObjectId(payload["user_id"])})
    if not user:
        return jsonify({"error": "not found"}), 404

    data = request.json or {}
    update_fields = {}
    for field in ["name", "email", "phone"]:
        if field in data:
            update_fields[field] = data[field]

    if update_fields:
        users_col.update_one({"_id": user["_id"]}, {"$set": update_fields})

    return jsonify({"message": "profile updated"})

@auth_bp.route("/balance/deposit", methods=["POST"])
def deposit_balance():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error": "unauthorized"}), 401

    user = users_col.find_one({"_id": ObjectId(payload["user_id"])})
    if not user:
        return jsonify({"error": "not found"}), 404

    data = request.json or {}
    amount = float(data.get("amount", 0))
    if amount <= 0:
        return jsonify({"error": "invalid amount"}), 400

    # Update user balance
    users_col.update_one({"_id": user["_id"]}, {"$inc": {"balance": amount}})

    # Record transaction
    db.transactions.insert_one({
        "user_id": user["_id"],
        "type": "deposit",
        "amount": amount,
        "created_at": datetime.datetime.utcnow()
    })

    return jsonify({"message": f"{amount} deposited successfully", "balance": user["balance"] + amount})

@auth_bp.route("/transfer", methods=["POST"])
def transfer_money():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error": "unauthorized"}), 401

    sender = users_col.find_one({"_id": ObjectId(payload["user_id"])})
    if not sender:
        return jsonify({"error": "not found"}), 404

    data = request.json or {}
    recipient_phone = data.get("phone")
    amount = float(data.get("amount", 0))
    if amount <= 0:
        return jsonify({"error": "invalid amount"}), 400

    recipient = users_col.find_one({"phone": recipient_phone})
    if not recipient:
        return jsonify({"error": "recipient not found"}), 404

    if sender["balance"] < amount:
        return jsonify({"error": "insufficient balance"}), 400

    # Update balances
    users_col.update_one({"_id": sender["_id"]}, {"$inc": {"balance": -amount}})
    users_col.update_one({"_id": recipient["_id"]}, {"$inc": {"balance": amount}})

    # Record transactions
    db.transactions.insert_many([
        {"user_id": sender["_id"], "type": "transfer_sent", "amount": amount, "to": recipient["_id"], "created_at": datetime.datetime.utcnow()},
        {"user_id": recipient["_id"], "type": "transfer_received", "amount": amount, "from": sender["_id"], "created_at": datetime.datetime.utcnow()},
    ])

    return jsonify({"message": f"{amount} sent to {recipient['name']}", "balance": sender["balance"] - amount})

@auth_bp.route("/transactions", methods=["GET"])
def transaction_history():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error": "unauthorized"}), 401

    user_id = ObjectId(payload["user_id"])
    transactions = list(db.transactions.find({"user_id": user_id}, {"_id": 0}))
    return jsonify({"transactions": transactions})

@auth_bp.route("/kyc/submit", methods=["POST"])
def submit_kyc():
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error": "unauthorized"}), 401

    data = request.json or {}
    required = ["full_name", "cnic_front", "cnic_back"]
    for r in required:
        if r not in data:
            return jsonify({"error": f"{r} required"}), 400

    db.kyc.insert_one({
        "user_id": ObjectId(payload["user_id"]),
        "full_name": data["full_name"],
        "cnic_front": data["cnic_front"],  # base64 or link
        "cnic_back": data["cnic_back"],
        "status": "pending",
        "submitted_at": datetime.datetime.utcnow()
    })
    users_col.update_one({"_id": ObjectId(payload["user_id"])}, {"$set": {"kyc_status": "pending"}})

    return jsonify({"message": "KYC submitted, pending verification"})
