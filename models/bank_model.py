from datetime import datetime
from bson import ObjectId
from db import bank_col, tx_col, users_col

from bson import ObjectId
from datetime import datetime

def serialize_bank(bank):
    if not bank:
        return None
    bank['_id'] = str(bank['_id'])
    if 'verified_at' in bank and isinstance(bank['verified_at'], datetime):
        bank['verified_at'] = bank['verified_at'].isoformat()
    return bank

def get_bank_info():
    """Return simulated bank guarantor info (State Bank verified badge)."""
    bank = bank_col.find_one({})
    if not bank:
        # create default bank data
        bank_data = {
            "name": "STATE BANK OF PAKISTAN",
            "license_no": "SBFP-2025-01",
            "verified": True,
            "verified_at": datetime.utcnow(),
            "total_liquidity": 0.0,
            "transaction_count": 0,
        }
        bank_col.insert_one(bank_data)
        return serialize_bank(bank_data)
    return serialize_bank(bank)


def update_liquidity():
    """Recalculate total liquidity (sum of all user balances)."""
    total_balance = 0
    for u in users_col.find({}, {"balance": 1}):
        total_balance += float(u.get("balance", 0))
    txn_count = tx_col.count_documents({})
    bank_col.update_one(
        {},
        {
            "$set": {
                "total_liquidity": total_balance,
                "transaction_count": txn_count,
                "updated_at": datetime.utcnow(),
            }
        },
        upsert=True,
    )
    return total_balance, txn_count


def verify_bank_status():
    """Return the latest verification status and liquidity summary."""
    bank = get_bank_info()
    update_liquidity()
    refreshed = bank_col.find_one({})
    return {
        "verified": refreshed.get("verified", False),
        "license_no": refreshed.get("license_no"),
        "verified_at": refreshed.get("verified_at"),
        "total_liquidity": refreshed.get("total_liquidity", 0),
        "transaction_count": refreshed.get("transaction_count", 0),
        "status_message": "Verified by STATE BANK OF PAKISTAN ✅",
    }


def reset_bank_data():
    """(Admin Only) Reset bank data."""
    bank_col.delete_many({})
    return {"status": "Bank data reset complete"}
