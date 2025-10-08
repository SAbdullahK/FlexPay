from flask import Blueprint, request, jsonify
from models.dispute_model import raise_dispute, get_user_disputes, get_all_disputes, update_dispute_status

dispute_bp = Blueprint("dispute_bp", __name__)

# User raises a dispute
@dispute_bp.route("/dispute/raise", methods=["POST"])
def raise_dispute_route():
    data = request.json
    return jsonify(raise_dispute(data["user_id"], data["txn_id"], data["reason"]))

# User views their disputes
@dispute_bp.route("/dispute/user/<user_id>", methods=["GET"])
def user_disputes_route(user_id):
    return jsonify(get_user_disputes(user_id))

# Admin views all disputes
@dispute_bp.route("/dispute/all", methods=["GET"])
def all_disputes_route():
    return jsonify(get_all_disputes())

# Admin updates a dispute
@dispute_bp.route("/dispute/update/<dispute_id>", methods=["PUT"])
def update_dispute_route(dispute_id):
    data = request.json
    return jsonify(update_dispute_status(dispute_id, data["status"], data["comment"]))
