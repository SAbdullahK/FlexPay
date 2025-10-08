# routes/kyc_routes.py
from flask import Blueprint, request, jsonify
from db import kyc_col, users_col
from bson import ObjectId
from services.ocr_service import extract_cnic_from_image

kyc_bp = Blueprint("kyc", __name__, url_prefix="/kyc")

@kyc_bp.route("/submit", methods=["POST"])
def submit_kyc():
    """
    Accept JSON: user_id, cnic_front (path or base64), cnic_back, selfie
    For console/demo we'll accept strings (paths or base64).
    """
    data = request.json or {}
    uid = data.get("user_id")
    if not uid: return jsonify({"error":"user_id required"}), 400
    user = users_col.find_one({"_id": ObjectId(uid)})
    if not user: return jsonify({"error":"user not found"}), 404

    doc = {"user_id": ObjectId(uid), "cnic_front": data.get("cnic_front"), "cnic_back": data.get("cnic_back"), "selfie": data.get("selfie"), "status":"pending"}
    res = kyc_col.insert_one(doc)
    users_col.update_one({"_id": ObjectId(uid)}, {"$set": {"kyc_status":"pending"}})

    # Try OCR on cnic_front if provided (best effort)
    if data.get("cnic_front"):
        ocr = extract_cnic_from_image(data.get("cnic_front"))
        return jsonify({"message":"kyc submitted", "kyc_id": str(res.inserted_id), "ocr": ocr})
    return jsonify({"message":"kyc submitted", "kyc_id": str(res.inserted_id)})
