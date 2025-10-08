# app.py
from flask import Flask
from flask_cors import CORS
from flask_socketio import SocketIO, join_room
from flask_pymongo import PyMongo

from config import MONGO_URI, DB_NAME
from db import users_col
import db  # ensure indexes run

app = Flask(__name__)
CORS(app)
app.config["MONGO_URI"] = MONGO_URI

# import routes after app created
from routes.auth_routes import auth_bp
from routes.kyc_routes import kyc_bp
from routes.admin_routes import admin_bp
from routes.transaction_routes import txn_bp
from routes.dispute_routes import dispute_bp
from routes.bank_routes import bank_bp

app.register_blueprint(auth_bp)
app.register_blueprint(kyc_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(txn_bp)
app.register_blueprint(dispute_bp)
app.register_blueprint(bank_bp)

socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

@socketio.on("connect")
def handle_connect():
    print("Socket connected")

@socketio.on("auth_join")
def handle_auth_join(data):
    token = data.get("token")
    from utils.security import decode_token
    payload = decode_token(token)
    if not payload:
        return False
    user_id = payload.get("user_id")
    if not user_id: return False
    room = f"user_{user_id}"
    join_room(room)
    print(f"user {user_id} joined room {room}")
    # emit initial balance
    u = users_col.find_one({"_id": __import__("bson").ObjectId(user_id)})
    if u:
        socketio.emit("init", {"balance": u.get("balance", 0)}, room=room)

if __name__ == "__main__":
    print("Starting FlexPay backend (Flask + SocketIO)")
    socketio.run(app, host="0.0.0.0", port=8000, debug=True)
