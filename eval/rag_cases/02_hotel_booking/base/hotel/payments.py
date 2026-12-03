import requests

GATEWAY = "https://pay.example.com/charge"


def charge_card(card_token, amount):
    """Karttan TL cinsinden tutarı çeker. Banka reddederse istisna fırlatmaz, False döndürür."""
    response = requests.post(GATEWAY, json={"token": card_token, "amount": str(amount)}, timeout=10)
    return response.status_code == 200
