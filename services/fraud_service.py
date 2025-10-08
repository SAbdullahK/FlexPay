

def check_fraud(txn: dict) -> dict:
    
    amount = float(txn.get("amount", 0))
    flags = []
    score = 0
    if amount > 100000:
        flags.append("high_amount")
        score += 80
    if amount > 50000:
        score += 40
    
    return {"is_fraud": score >= 70, "score": score, "flags": flags}