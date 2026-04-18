import os
import base64
import requests
from flask import Flask, request
from twilio.rest import Client
import google.generativeai as genai
from datetime import datetime

app = Flask(__name__)

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
TWILIO_ACCOUNT_SID = os.environ["TWILIO_ACCOUNT_SID"]
TWILIO_AUTH_TOKEN = os.environ["TWILIO_AUTH_TOKEN"]
TWILIO_FROM = os.environ.get("TWILIO_FROM", "whatsapp:+14155238886")

genai.configure(api_key=GEMINI_API_KEY)

conversations = {}
MAX_HISTORY = 30

SYSTEM_PROMPT = """You are Terry's personal AI assistant, reachable via WhatsApp.
Terry is a businessman in Montreal: bakery (Croisée des Petits Pains), apple orchard in Saint-Joseph-du-Lac QC, commercial real estate, crypto (BTC/ETH).
Help with anything: writing emails, analyzing photos, business questions, orchard advice, French copy for customers, contracts, scheduling, research.
Keep responses concise — this is WhatsApp on mobile. Be direct and practical.
For customer-facing content in Montreal, write in French by default.
Today: """ + datetime.now().strftime("%Y-%m-%d")


def get_model():
    return genai.GenerativeModel("gemini-2.0-flash-exp", system_instruction=SYSTEM_PROMPT)


@app.route("/webhook", methods=["POST"])
def webhook():
    from_number = request.form.get("From")
    body = request.form.get("Body", "").strip()
    num_media = int(request.form.get("NumMedia", 0))

    history = conversations.get(from_number, [])
    model = get_model()
    chat = model.start_chat(history=history)

    try:
        if num_media > 0:
            media_url = request.form.get("MediaUrl0")
            content_type = request.form.get("MediaContentType0", "image/jpeg")
            img_bytes = requests.get(media_url, auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)).content
            img_b64 = base64.b64encode(img_bytes).decode()
            parts = []
            if body:
                parts.append(body)
            parts.append({"mime_type": content_type, "data": img_b64})
            response = chat.send_message(parts)
        else:
            response = chat.send_message(body)

        reply = response.text
        conversations[from_number] = list(chat.history)[-MAX_HISTORY:]
    except Exception as e:
        reply = f"Error: {e}"

    Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN).messages.create(
        from_=TWILIO_FROM,
        to=from_number,
        body=reply
    )
    return "", 200


@app.route("/health")
def health():
    return "ok", 200


if __name__ == "__main__":
    app.run(debug=False)
