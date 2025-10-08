# routes/admin_routes.py
from flask import Blueprint, request, jsonify
from db import kyc_col, users_col, notifications_col
from bson import ObjectId

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

@admin_bp.route("/kyc/pending", methods=["GET"])
def list_pending():
    docs = list(kyc_col.find({"status":"pending"}))
    out = [{"kyc_id": str(d["_id"]), "user_id": str(d["user_id"]), "cnic_front": d.get("cnic_front")} for d in docs]
    return jsonify(out)

@admin_bp.route("/kyc/verify", methods=["POST"])
def verify_kyc():
    data = request.json or {}
    kyc_id = data.get("kyc_id")
    approve = data.get("approve", False)
    comment = data.get("comment","")
    if not kyc_id: return jsonify({"error":"kyc_id required"}), 400
    doc = kyc_col.find_one({"_id": ObjectId(kyc_id)})
    if not doc: return jsonify({"error":"not found"}), 404
    uid = doc["user_id"]
    if approve:
        kyc_col.update_one({"_id": ObjectId(kyc_id)}, {"$set":{"status":"verified","admin_comment":comment}})
        users_col.update_one({"_id": uid}, {"$set":{"kyc_status":"verified"}})
        # make unique index for cnic_hmac (enforces uniqueness)
        users_col.create_index([("cnic_hmac",1)], unique=True, sparse=True)
        # notify user via notifications_col (or websocket)
        notifications_col.insert_one({"user_id": uid, "type":"kyc_verified", "timestamp": __import__("datetime").datetime.utcnow()})
        return jsonify({"message":"kyc approved"})
    else:
        kyc_col.update_one({"_id": ObjectId(kyc_id)}, {"$set":{"status":"rejected","admin_comment":comment}})
        users_col.update_one({"_id": uid}, {"$set":{"kyc_status":"rejected"}})
        notifications_col.insert_one({"user_id": uid, "type":"kyc_rejected", "timestamp": __import__("datetime").datetime.utcnow()})
        return jsonify({"message":"kyc rejected"})
