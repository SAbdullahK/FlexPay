# routes/transaction_routes.py
from flask import Blueprint, request, jsonify
from db import users_col, tx_col, notifications_col
from utils.security import decode_token, cnic_hmac
from services.fraud_service import check_fraud
from utils.sms import send_sms
from bson import ObjectId
from datetime import datetime

txn_bp = Blueprint("txn", __name__, url_prefix="/txn")


@txn_bp.route("/send", methods=["POST"])
def send_money():
    # --- Auth ---
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error": "unauthorized"}), 401

    sender = users_col.find_one({"_id": ObjectId(payload["user_id"])})
    if not sender:
        return jsonify({"error": "sender not found"}), 404

    # --- Parse request ---
    data = request.json or {}
    receiver_identifier = data.get("receiver")  # phone or CNIC
    amount = float(data.get("amount", 0))
    if amount <= 0:
        return jsonify({"error": "amount invalid"}), 400

    # --- Resolve receiver ---
    receiver = None
    if receiver_identifier and receiver_identifier.startswith("+"):
        receiver = users_col.find_one({"phone": receiver_identifier})
    if not receiver:
        rh = cnic_hmac(receiver_identifier)
        receiver = users_col.find_one({"cnic_hmac": rh})
    if not receiver:
        return jsonify({"error": "receiver not found"}), 404

    # --- Check balance ---
    if sender.get("balance", 0) < amount:
        return jsonify({"error": "insufficient funds"}), 400

    # --- Fraud check ---
    fraud = check_fraud({
        "sender": str(sender["_id"]),
        "receiver": str(receiver["_id"]),
        "amount": amount
    })
    if fraud["is_fraud"]:
        tx = {
            "sender": str(sender["_id"]),
            "receiver": str(receiver["_id"]),
            "amount": amount,
            "status": "flagged",
            "flags": fraud["flags"],
            "created_at": datetime.utcnow()
        }
        tx_col.insert_one(tx)
        notifications_col.insert_one({"type": "fraud_flag", "tx": tx, "timestamp": datetime.utcnow()})

        # --- SocketIO emit for future use ---
        # from flexpay_socket import socketio
        # socketio.emit("fraud_alert", {"tx": tx}, broadcast=True)

        return jsonify({"message": "transaction flagged for review"}), 202

    # --- Perform transaction ---
    client = users_col.database.client
    try:
        with client.start_session() as session:
            with session.start_transaction():
                users_col.update_one({"_id": sender["_id"]}, {"$inc": {"balance": -amount}}, session=session)
                users_col.update_one({"_id": receiver["_id"]}, {"$inc": {"balance": amount}}, session=session)
                tx = {
                    "sender": str(sender["_id"]),
                    "receiver": str(receiver["_id"]),
                    "amount": amount,
                    "status": "success",
                    "created_at": datetime.utcnow()
                }
                tx_col.insert_one(tx, session=session)
    except Exception:
        # fallback without transaction
        users_col.update_one({"_id": sender["_id"]}, {"$inc": {"balance": -amount}})
        users_col.update_one({"_id": receiver["_id"]}, {"$inc": {"balance": amount}})
        tx = {
            "sender": str(sender["_id"]),
            "receiver": str(receiver["_id"]),
            "amount": amount,
            "status": "success",
            "created_at": datetime.utcnow()
        }
        tx_col.insert_one(tx)

    # --- Send SMS notifications ---
    send_sms(sender["phone"], f"You sent PKR {amount} to {receiver['name']}. New balance: {users_col.find_one({'_id': sender['_id']})['balance']}")
    send_sms(receiver["phone"], f"You received PKR {amount} from {sender['name']}. New balance: {users_col.find_one({'_id': receiver['_id']})['balance']}")

    # --- SocketIO emit for future use ---
    # from flexpay_socket import socketio
    # socketio.emit("transaction_event", {"tx": tx}, room=f"user_{str(sender['_id'])}")
    # socketio.emit("transaction_event", {"tx": tx}, room=f"user_{str(receiver['_id'])}")

    # --- Convert ObjectIds to strings for JSON ---
    tx_json = tx.copy()
    if "_id" in tx_json and isinstance(tx_json["_id"], ObjectId):
        tx_json["_id"] = str(tx_json["_id"])

    return jsonify({"message": "transaction successful", "tx": tx_json})

@txn_bp.route("/topup", methods=["POST"])
def topup_balance():
    # --- Auth ---
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "")
    payload = decode_token(token)
    if not payload:
        return jsonify({"error": "unauthorized"}), 401

    user = users_col.find_one({"_id": ObjectId(payload["user_id"])})
    if not user:
        return jsonify({"error": "user not found"}), 404

    # --- Parse request ---
    data = request.json or {}
    identifier = data.get("identifier")  # phone or CNIC
    amount = float(data.get("amount", 0))
    if amount <= 0:
        return jsonify({"error": "amount invalid"}), 400

    # --- Resolve user by phone or CNIC ---
    target = None
    if identifier and identifier.startswith("+"):
        target = users_col.find_one({"phone": identifier})
    if not target:
        rh = cnic_hmac(identifier)
        target = users_col.find_one({"cnic_hmac": rh})
    if not target:
        return jsonify({"error": "user not found"}), 404

    # --- Update balance ---
    users_col.update_one({"_id": target["_id"]}, {"$inc": {"balance": amount}})
    
    # --- Create transaction record ---
    tx = {
        "sender": None,  # topup has no sender
        "receiver": str(target["_id"]),
        "amount": amount,
        "status": "success",
        "type": "topup",
        "created_at": datetime.utcnow()
    }
    tx_col.insert_one(tx)

    # --- Send SMS notification ---
    send_sms(target["phone"], f"Your account has been topped up with PKR {amount}. New balance: {users_col.find_one({'_id': target['_id']})['balance']}")

    # --- Convert ObjectIds for JSON ---
    tx_json = tx.copy()
    if "_id" in tx_json and isinstance(tx_json["_id"], ObjectId):
        tx_json["_id"] = str(tx_json["_id"])

    return jsonify({"message": "topup successful", "tx": tx_json})
