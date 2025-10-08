from datetime import datetime
from bson import ObjectId
from db import dispute_col, tx_col, users_col

# ---------------------------------------------------
# USER FUNCTIONS
# ---------------------------------------------------

def raise_dispute(user_id: str, txn_id: str, reason: str):
    """User raises a dispute for a transaction."""
    txn = tx_col.find_one({"_id": ObjectId(txn_id)})
    if not txn:
        return {"error": "Transaction not found"}

    # Check if already disputed
    existing = dispute_col.find_one({"txn_id": txn_id, "user_id": user_id})
    if existing:
        return {"error": "Dispute already raised for this transaction"}

    dispute_data = {
        "txn_id": txn_id,
        "user_id": user_id,
        "reason": reason,
        "status": "pending",  # pending | resolved | rejected
        "comments": [],
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    result = dispute_col.insert_one(dispute_data)

    # Mark transaction as disputed
    tx_col.update_one(
        {"_id": ObjectId(txn_id)}, {"$set": {"status": "disputed"}}
    )

    return {"message": "Dispute raised successfully", "dispute_id": str(result.inserted_id)}


def get_user_disputes(user_id: str):
    """Get all disputes raised by a specific user."""
    data = list(
        dispute_col.find({"user_id": user_id}, {"_id": 1, "txn_id": 1, "reason": 1, "status": 1, "updated_at": 1})
    )
    for d in data:
        d["_id"] = str(d["_id"])
    return data


# ---------------------------------------------------
# ADMIN FUNCTIONS
# ---------------------------------------------------

def get_all_disputes():
    """Admin view — get all disputes."""
    data = list(dispute_col.find({}))
    for d in data:
        d["_id"] = str(d["_id"])
    return data


def update_dispute_status(dispute_id: str, status: str, admin_comment: str):
    """Admin resolves or rejects a dispute."""
    if status not in ["resolved", "rejected"]:
        return {"error": "Invalid status"}

    dispute = dispute_col.find_one({"_id": ObjectId(dispute_id)})
    if not dispute:
        return {"error": "Dispute not found"}

    dispute_col.update_one(
        {"_id": ObjectId(dispute_id)},
        {
            "$set": {"status": status, "updated_at": datetime.utcnow()},
            "$push": {"comments": {"text": admin_comment, "time": datetime.utcnow()}},
        },
    )

    # Optionally, refund the transaction if resolved
    if status == "resolved":
        txn = tx_col.find_one({"_id": ObjectId(dispute["txn_id"])})
        if txn:
            sender_id = txn["sender_id"]
            receiver_id = txn["receiver_id"]
            amount = txn["amount"]

            # refund sender
            users_col.update_one({"_id": ObjectId(sender_id)}, {"$inc": {"balance": amount}})
            tx_col.update_one(
                {"_id": ObjectId(dispute["txn_id"])}, {"$set": {"status": "refunded"}}
            )

    return {"message": f"Dispute marked as {status}."}
