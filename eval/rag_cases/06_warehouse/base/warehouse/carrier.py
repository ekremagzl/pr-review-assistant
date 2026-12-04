import requests

API = "https://carrier.example.com/api"


def create_pickup(order_id, boxes):
    """Kargo firmasında YENİ bir alım kaydı açar ve takip numarasını döndürür. Her çağrı yeni kayıt açar (ücretli)."""
    response = requests.post(f"{API}/pickups", json={"reference": order_id, "boxes": boxes}, timeout=10)
    response.raise_for_status()
    return response.json()["tracking_no"]


def pickup_status(tracking_no):
    response = requests.get(f"{API}/pickups/{tracking_no}", timeout=10)
    response.raise_for_status()
    return response.json()["status"]
