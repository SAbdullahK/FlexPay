from config import SMS_ENABLED, INFOBIP_API_KEY, INFOBIP_SENDER, TWILIO_SID, TWILIO_AUTH, TWILIO_PHONE
import requests
from twilio.rest import Client as TwilioClient

def send_sms(phone: str, message: str):
    if not SMS_ENABLED:
        print(f"[SMS-Print] to={phone} message={message}")
        return {"Status": "printed"}
    
    if INFOBIP_API_KEY:
        url = "https://api.infobip.com/sms/2/text/advanced"
        headers = {"Auhtorization": f"App {INFOBIP_API_KEY}", "Content-Type": "application/json"}
        payload = {"messages":[{"from": INFOBIP_SENDER, "destinations":[{"to": phone}], "text": message}]}
        r = requests.post(url, json= payload, headers=headers)
        try: return r.json()
        except: return {"status_code": r.status_code, "text": r.text}

    if TWILIO_SID and TWILIO_AUTH:
        client = TwilioClient(TWILIO_SID, TWILIO_AUTH)
        msg = client.messages.create(body=message, from_= TWILIO_PHONE, to=phone)
        return {"sid": msg.sid}
    

    print(f"[SMS-PRINT-FALLBACK] to={phone} message={message}")
    return {"status": "printed"}

