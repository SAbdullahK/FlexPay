from datetime import datetime
from bson import ObjectId
from db import users_col, transactions_col
from models.fraud_service import detect_fraud  # optional (for next step)


# ---------------------------------------------------
# CREATE A TRANSACTION
# ---------------------------------------------------

def create_transaction(sender_id: str, receiver_id: str, amount: float, txn_type="transfer"):
    """Create a new transaction between two users."""
    if sender_id == receiver_id:
        return {"error": "Sender and receiver cannot be the same"}

    # Validate amount
    if amount <= 0:
        return {"error": "Invalid amount"}

    # Fetch sender and receiver
    sender = users_col.find_one({"_id": ObjectId(sender_id)})
    receiver = users_col.find_one({"_id": ObjectId(receiver_id)})

    if not sender or not receiver:
        return {"error": "Sender or receiver not found"}

    if sender["balance"] < amount:
        return {"error": "Insufficient balance"}

    # Fraud detection (optional)
    fraud_flag = detect_fraud(sender_id, amount, txn_type)
    status = "flagged" if fraud_flag else "completed"

    # Deduct and add balance
    if not fraud_flag:
        users_col.update_one({"_id": ObjectId(sender_id)}, {"$inc": {"balance": -amount}})
        users_col.update_one({"_id": ObjectId(receiver_id)}, {"$inc": {"balance": amount}})

    txn_data = {
        "sender_id": sender_id,
        "receiver_id": receiver_id,
        "amount": amount,
        "txn_type": txn_type,
        "status": status,
        "fraud_flag": fraud_flag,
        "timestamp": datetime.utcnow(),
    }

    result = transactions_col.insert_one(txn_data)
    txn_data["_id"] = str(result.inserted_id)

    return {
        "message": "Transaction completed" if not fraud_flag else "Transaction flagged for review",
        "transaction": txn_data,
    }


# ---------------------------------------------------
# TRANSACTION HISTORY
# ---------------------------------------------------

def get_user_transactions(user_id: str):
    """Get all transactions for a specific user."""
    transactions = list(
        transactions_col.find(
            {"$or": [{"sender_id": user_id}, {"receiver_id": user_id}]}
        ).sort("timestamp", -1)
    )
    for txn in transactions:
        txn["_id"] = str(txn["_id"])
    return transactions


# ---------------------------------------------------
# TRANSACTION DETAILS
# ---------------------------------------------------

def get_transaction_details(txn_id: str):
    """Get full details of a transaction."""
    txn = transactions_col.find_one({"_id": ObjectId(txn_id)})
    if not txn:
        return {"error": "Transaction not found"}

    txn["_id"] = str(txn["_id"])
    return txn


# ---------------------------------------------------
# ADMIN FUNCTIONS
# ---------------------------------------------------

def get_all_transactions():
    """Get all transactions in the system (admin view)."""
    txns = list(transactions_col.find({}).sort("timestamp", -1))
    for t in txns:
        t["_id"] = str(t["_id"])
    return txns


def mark_transaction_flagged(txn_id: str, reason: str):
    """Manually flag a suspicious transaction."""
    txn = transactions_col.find_one({"_id": ObjectId(txn_id)})
    if not txn:
        return {"error": "Transaction not found"}

    transactions_col.update_one(
        {"_id": ObjectId(txn_id)},
        {"$set": {"status": "flagged", "fraud_reason": reason}}
    )

    return {"message": "Transaction flagged", "txn_id": txn_id}
