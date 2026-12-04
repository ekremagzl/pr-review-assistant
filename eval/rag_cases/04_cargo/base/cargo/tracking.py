from cargo import db


def tracking_events(shipment_id):
    """Gönderinin hareketleri, EN YENİDEN EN ESKİYE sıralı (ekranda en üstte son durum görünsün diye)."""
    return db.query("SELECT at, kind, place FROM tracking_events WHERE shipment_id = ? ORDER BY at DESC", (shipment_id,))


def add_event(shipment_id, at, kind, place):
    db.execute("INSERT INTO tracking_events (shipment_id, at, kind, place) VALUES (?, ?, ?, ?)",
               (shipment_id, at, kind, place))
