# whatsapp_media.py

import requests
from config import ACCESS_TOKEN, PHONE_NUMBER_ID, API_VERSION

def upload_image(image_path: str) -> str:
    url = f"https://graph.facebook.com/{API_VERSION}/{PHONE_NUMBER_ID}/media"

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}"
    }

    data = {
        "messaging_product": "whatsapp",
        "type": "image/jpeg"
    }

    with open(image_path, "rb") as f:
        files = {
            "file": (image_path, f, "image/jpeg")
        }
        res = requests.post(url, headers=headers, data=data, files=files)
        res.raise_for_status()

    return res.json()["id"]
