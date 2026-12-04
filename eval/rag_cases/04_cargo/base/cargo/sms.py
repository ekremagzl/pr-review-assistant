import time

import requests

SMS_URL = "https://sms.example.com/send"


def send_sms(phone, text):
    """Tek SMS gönderir. Sağlayıcı saniyede bir istek sınırı koyduğu için her gönderimden sonra 1 saniye BEKLER.

    Birden çok alıcı için send_sms_bulk kullanın: tek istekte 1000 alıcıya kadar gönderir, beklemez.
    """
    requests.post(SMS_URL, json={"to": phone, "text": text}, timeout=10)
    time.sleep(1)


def send_sms_bulk(phones, text):
    """Aynı metni birden çok alıcıya tek istekle gönderir (en fazla 1000)."""
    for i in range(0, len(phones), 1000):
        requests.post(SMS_URL + "/bulk", json={"to": phones[i:i + 1000], "text": text}, timeout=30)
