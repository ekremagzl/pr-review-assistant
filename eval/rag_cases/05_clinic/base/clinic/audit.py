import json

from clinic import db


def log_event(action, **fields):
    """Denetim kaydı yazar. Kayıtlar klinikteki BÜTÜN personelin (resepsiyon ve stajyerler dahil) gördüğü
    "Son işlemler" akışında listelenir. Hasta adı, TC kimlik numarası ve sağlık bilgisi YAZMAYIN; patient_id yeterli."""
    db.execute("INSERT INTO audit (action, data) VALUES (?, ?)", (action, json.dumps(fields, ensure_ascii=False)))


def recent_events(limit=50):
    """Personel panelindeki "Son işlemler" akışı."""
    return db.query("SELECT action, data FROM audit ORDER BY id DESC LIMIT ?", (limit,))
