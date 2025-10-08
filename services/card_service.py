import random
from datetime import datetime, timedelta

def generate_virtual_card():
    card_number = "".join(str(random.randint(0,9)) for _ in range(16))
    expiry = (datetime.utcnow() + timedelta(days=365*3)).strftime("%m/%y")
    cvv = "".join(str(random.randint(0,9)) for _ in range(3))
    return {"card_number": card_number, "expiry": expiry, "cvv": cvv}
