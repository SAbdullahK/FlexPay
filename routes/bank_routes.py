from flask import Blueprint, jsonify, request
from models.bank_model import verify_bank_status, get_bank_info, update_liquidity, reset_bank_data

bank_bp = Blueprint("bank_bp", __name__)

# 1️⃣ Verify bank status
@bank_bp.route("/bank/verify", methods=["GET"])
def verify_bank():
    data = verify_bank_status()
    return jsonify(data), 200

# 2️⃣ Get raw bank info (without recalculating liquidity)
@bank_bp.route("/bank/info", methods=["GET"])
def bank_info():
    data = get_bank_info()
    return jsonify(data), 200

# 3️⃣ Update liquidity and transaction count manually
@bank_bp.route("/bank/update_liquidity", methods=["POST"])
def update_bank_liquidity():
    total_liquidity, txn_count = update_liquidity()
    return jsonify({
        "message": "Bank liquidity updated successfully",
        "total_liquidity": total_liquidity,
        "transaction_count": txn_count
    }), 200

# 4️⃣ Reset bank data (Admin only)
@bank_bp.route("/bank/reset", methods=["POST"])
def reset_bank():
    # Optional: add admin authentication here
    result = reset_bank_data()
    return jsonify(result), 200
