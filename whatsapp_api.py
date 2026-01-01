import requests
from config import ACCESS_TOKEN, PHONE_NUMBER_ID, API_VERSION

URL = f"https://graph.facebook.com/{API_VERSION}/{PHONE_NUMBER_ID}/messages"

HEADERS = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Content-Type": "application/json"
}

def send_message(payload: dict) -> dict:
    response = requests.post(URL, headers=HEADERS, json=payload)
    response.raise_for_status()
    return response.json()
