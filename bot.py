import os
import random
import string
import time
from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import threading

app = Flask(__name__)
CORS(app)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# Memory mein OTP aur user_id store karne ke liye
otp_store = {}
offset = 0

def generate_otp():
    return ''.join(random.choices(string.digits, k=6))

# Background thread jo Telegram par /start <session_id> check karega
def poll_telegram():
    global offset
    while True:
        try:
            url = f"{TELEGRAM_API}/getUpdates?offset={offset}&timeout=30"
            res = requests.get(url, timeout=35).json()
            if res.get("ok"):
                for update in res.get("result", []):
                    offset = update["update_id"] + 1
                    msg = update.get("message", {})
                    text = msg.get("text", "")
                    chat_id = msg.get("chat", {}).get("id")
                    
                    if text.startswith("/start ") and chat_id:
                        session_id = text.split(" ")[1].strip()
                        otp = generate_otp()
                        otp_store[session_id] = {
                            "otp": otp,
                            "chat_id": chat_id,
                            "expires": time.time() + 300  # 5 minute valid
                        }
                        reply = f"🔐 *Winvolt Verification*\n\nAapka 6-digit OTP code hai:\n\n`{otp}`\n\n_Yeh code 5 minute tak valid hai. Ise kisi ke saath share na karein._"
                        requests.post(f"{TELEGRAM_API}/sendMessage", json={
                            "chat_id": chat_id,
                            "text": reply,
                            "parse_mode": "Markdown"
                        })
        except Exception:
            time.sleep(2)

@app.route("/verify-otp", methods=["POST"])
def verify_otp():
    data = request.json
    session_id = data.get("session_id")
    user_otp = str(data.get("otp", "")).strip()

    record = otp_store.get(session_id)
    if not record:
        return jsonify({"success": False, "message": "OTP expire ho gaya ya galat session hai."}), 400
    
    if time.time() > record["expires"]:
        del otp_store[session_id]
        return jsonify({"success": False, "message": "OTP expire ho gaya. Dobara try karein."}), 400

    if record["otp"] == user_otp:
        del otp_store[session_id]
        return jsonify({"success": True, "message": "Verified!"})
    
    return jsonify({"success": False, "message": "Galat OTP code."}), 400

@app.route("/", methods=["GET"])
def home():
    return "Winvolt OTP Bot is running!"

if __name__ == "__main__":
    threading.Thread(target=poll_telegram, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
